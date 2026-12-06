"""Tests for local public-research records."""

import json
from datetime import date

import pytest

from src.data.research.store import ResearchStore


def _source():
    return {
        "id": "src-1",
        "title": "Company filing",
        "url": "https://example.com/filing",
        "published_at": "2026-01-02",
        "accessed_at": date.today().isoformat(),
    }


def _product(identity_status="confirmed", name="Example Corp", symbol="EXM"):
    return {
        "type": "listed_stock",
        "market": "TSE",
        "symbol": symbol,
        "name": name,
        "identity_status": identity_status,
        "nisa_status": "unverified",
    }


def _report(product, revenue):
    return {
        "title": f"{product['name']} research",
        "analysis_date": date.today().isoformat(),
        "product": product,
        "claims": [{
            "id": "claim-1",
            "text": "Revenue grew.",
            "type": "fact",
            "source_ids": ["src-1"],
        }],
        "sources": [_source()],
        "numeric_data": {
            "provider": "Example",
            "url": "https://example.com/data",
            "retrieved_at": "2026-01-02T03:04:05+00:00",
            "values": {"revenue": revenue},
        },
        "strengths": [],
        "risks": [],
        "competition": [],
        "unknowns": [],
    }


def test_saves_discovery_including_zero_result(tmp_path):
    store = ResearchStore(tmp_path)
    record_id = store.save_discovery({
        "query": "battery materials",
        "candidates": [],
        "result_summary": "No verified candidates found.",
        "sources": [],
    })

    record = store.search_history("battery")
    assert record[0]["id"] == record_id
    assert (tmp_path / record[0]["markdown_path"]).exists()
    with store._connect() as conn:
        saved = conn.execute("SELECT result_count FROM searches WHERE id = ?", (record_id,)).fetchone()
    assert saved["result_count"] == 0


def test_rejects_factual_claim_without_citations(tmp_path):
    store = ResearchStore(tmp_path)
    payload = _report(_product(), 100)
    payload["claims"][0]["source_ids"] = []

    with pytest.raises(ValueError, match="requires at least one source"):
        store.save_report(payload)


def test_rejects_claim_with_unknown_source(tmp_path):
    store = ResearchStore(tmp_path)
    payload = _report(_product(), 100)
    payload["claims"][0]["source_ids"] = ["missing"]

    with pytest.raises(ValueError, match="unknown source"):
        store.save_report(payload)


def test_eligible_status_requires_catalog_match_and_adds_citation(tmp_path):
    store = ResearchStore(tmp_path)
    product = {
        "type": "etf", "market": "TSE", "symbol": "1306",
        "name": "Example ETF", "nisa_status": "eligible",
    }
    with pytest.raises(ValueError, match="official catalog"):
        store.save_report(_report(product, 100))

    with store._connect() as conn:
        conn.execute(
            "INSERT INTO nisa_catalog VALUES (?, ?, ?, ?, ?)",
            ("listed_fund", "1306", "Example ETF", "https://example.com/nisa.xlsx",
             "2026-01-02T03:04:05+00:00"),
        )
    payload = _report(product, 100)
    record_id = store.save_report(payload)
    with store._connect() as conn:
        saved = json.loads(conn.execute(
            "SELECT payload_json FROM reports WHERE id = ?", (record_id,)
        ).fetchone()["payload_json"])
    assert saved["claims"][-1]["source_ids"] == ["nisa-official-1"]
    assert "NISA成長投資枠対象商品一覧" in saved["claims"][-1]["text"]


def test_eligible_discovery_adds_catalog_citation_to_candidate(tmp_path):
    store = ResearchStore(tmp_path)
    with store._connect() as conn:
        conn.execute(
            "INSERT INTO nisa_catalog VALUES (?, ?, ?, ?, ?)",
            ("listed_fund", "1306", "Example ETF", "https://example.com/nisa.xlsx",
             "2026-01-02T03:04:05+00:00"),
        )
    record_id = store.save_discovery({
        "query": "domestic ETF",
        "candidates": [{
            "type": "etf", "market": "TSE", "symbol": "1306",
            "name": "Example ETF", "nisa_status": "eligible",
            "source_ids": ["src-1"],
        }],
        "sources": [_source()],
    })

    with store._connect() as conn:
        saved = json.loads(conn.execute(
            "SELECT payload_json FROM searches WHERE id = ?", (record_id,)
        ).fetchone()["payload_json"])
    assert saved["candidates"][0]["source_ids"] == ["src-1", "nisa-official-1"]
    assert saved["sources"][-1]["source_type"] == "official_eligibility"


def test_saves_cited_report_and_returns_product_key(tmp_path):
    store = ResearchStore(tmp_path)
    record_id = store.save_report(_report(_product(), 100))
    result = store.search_history("Example Corp")

    assert result[0]["id"] == record_id
    markdown = (tmp_path / result[0]["markdown_path"]).read_text(encoding="utf-8")
    assert "[src-1]" in markdown
    assert "確認できた事実" in markdown


def test_watchlist_requires_confirmed_identity_and_explicit_confirmation(tmp_path):
    store = ResearchStore(tmp_path)
    provisional = _product(identity_status="provisional", symbol="TEMP")
    store.save_report(_report(provisional, 1))
    with store._connect() as conn:
        key = conn.execute("SELECT product_key FROM products").fetchone()["product_key"]

    with pytest.raises(ValueError, match="explicit confirmation"):
        store.set_watch_status(key, "watching")
    with pytest.raises(ValueError, match="provisional"):
        store.set_watch_status(key, "watching", confirm=True)


def test_watchlist_state_is_event_sourced(tmp_path):
    store = ResearchStore(tmp_path)
    store.save_report(_report(_product(), 100))
    with store._connect() as conn:
        key = conn.execute("SELECT product_key FROM products").fetchone()["product_key"]

    store.set_watch_status(key, "watching", confirm=True)
    assert store.list_watchlist()[0]["status"] == "watching"
    store.set_watch_status(key, "paused", confirm=True)
    assert store.list_watchlist()[0]["status"] == "paused"
    store.set_watch_status(key, "removed", confirm=True)
    assert store.list_watchlist() == []
    assert store.list_watchlist(include_removed=True)[0]["status"] == "removed"


def test_comparison_saves_structured_numeric_differences(tmp_path):
    store = ResearchStore(tmp_path)
    first = _report(_product(name="First", symbol="ONE"), 100)
    second = _report(_product(name="Second", symbol="TWO"), 125)
    store.save_report(first)
    store.save_report(second)
    with store._connect() as conn:
        keys = [row["product_key"] for row in conn.execute(
            "SELECT product_key FROM products ORDER BY name"
        )]

    record_id = store.save_comparison("revenue comparison", keys)
    result = store.search_history("revenue comparison")
    assert result[0]["id"] == record_id
    with store._connect() as conn:
        stored_json = conn.execute(
            "SELECT payload_json FROM comparisons WHERE id = ?", (record_id,)
        ).fetchone()["payload_json"]
    stored = json.loads(stored_json)
    assert stored["changes"][0]["baseline"] == 100
    assert stored["changes"][0]["current"] == 125


def test_delete_requires_preview_and_confirmation(tmp_path):
    store = ResearchStore(tmp_path)
    record_id = store.save_discovery({
        "query": "test",
        "candidates": [],
        "result_summary": "No results.",
        "sources": [],
    })
    preview = store.preview_delete(record_id)
    assert preview["table"] == "searches"
    with pytest.raises(ValueError, match="explicit confirmation"):
        store.delete_record(record_id)
    store.delete_record(record_id, confirm=True)
    assert store.preview_delete(record_id) is None


def test_backup_restore_checks_confirmation_and_rejects_unsafe_paths(tmp_path):
    source = ResearchStore(tmp_path / "source")
    record_id = source.save_discovery({
        "query": "backup test",
        "candidates": [],
        "result_summary": "No results.",
        "sources": [],
    })
    backup_path = source.backup(tmp_path / "research.zip")
    restored = ResearchStore(tmp_path / "restored")
    with pytest.raises(ValueError, match="explicit confirmation"):
        restored.restore(backup_path)
    restored.restore(backup_path, confirm=True)
    assert restored.search_history("backup test")[0]["id"] == record_id

    bad_zip = tmp_path / "unsafe.zip"
    with __import__("zipfile").ZipFile(bad_zip, "w") as archive:
        archive.writestr("../outside.txt", "bad")
    with pytest.raises(ValueError, match="unsafe path"):
        restored.restore(bad_zip, confirm=True)


def test_numeric_report_saves_yahoo_finance_source(tmp_path):
    store = ResearchStore(tmp_path)
    record_id = store.save_numeric_report(
        "7203.T", {"name": "Example Corp", "per": 10.5}, 70, "割安"
    )
    report = store.search_history("Example Corp")[0]
    with store._connect() as conn:
        saved_json = conn.execute(
            "SELECT payload_json FROM reports WHERE id = ?", (record_id,)
        ).fetchone()["payload_json"]
    saved = json.loads(saved_json)
    assert report["id"] == record_id
    assert saved["sources"][0]["url"].startswith("https://finance.yahoo.com/quote/")
    assert saved["numeric_data"]["values"]["per"] == 10.5
