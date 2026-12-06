"""Tests for explicitly saving screen results to the private research store."""

import importlib.util
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / ".claude" / "skills" / "screen-stocks" / "scripts" / "run_screen.py"
SPEC = importlib.util.spec_from_file_location("run_screen_research_test", SCRIPT)
run_screen = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(run_screen)


def test_save_research_persists_top_ten_with_source_refs(monkeypatch):
    from src.data.research import store as research_store

    saved = {}

    class FakeStore:
        def save_discovery(self, payload):
            saved.update(payload)
            return "search-local"

    monkeypatch.setattr(research_store, "ResearchStore", FakeStore)
    results = [
        {"symbol": f"SYM{index}", "name": f"Company {index}", "sector": "Technology"}
        for index in range(12)
    ]

    run_screen._save_research("value", "japan", results, sector="Technology")

    assert len(saved["candidates"]) == 10
    assert len(saved["sources"]) == 10
    assert saved["candidates"][0]["source_ids"] == ["yahoo-1"]
    assert saved["sector"] == "Technology"


def test_save_research_records_zero_results(monkeypatch):
    from src.data.research import store as research_store

    saved = {}

    class FakeStore:
        def save_discovery(self, payload):
            saved.update(payload)
            return "search-empty"

    monkeypatch.setattr(research_store, "ResearchStore", FakeStore)

    run_screen._save_research("value", "japan", [])

    assert saved["candidates"] == []
    assert saved["result_summary"]
