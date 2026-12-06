"""SQLite and Markdown persistence for public research records."""

import json
import math
import os
import sqlite3
import tempfile
import uuid
import zipfile
import copy
from contextlib import contextmanager
from datetime import date, datetime, timezone
from pathlib import Path, PurePosixPath
from urllib.parse import quote

from src.data.private_storage import private_data_dir
from src.data.research.validation import validate_discovery, validate_report
from src.output.research_formatter import render_discovery, render_report


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


def _json_safe(value):
    if isinstance(value, dict):
        return {str(key): _json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(item) for item in value]
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if hasattr(value, "tolist"):
        return _json_safe(value.tolist())
    if hasattr(value, "item"):
        return _json_safe(value.item())
    raise TypeError(f"unsupported research data value: {type(value).__name__}")


def _json_dumps(value):
    return json.dumps(_json_safe(value), ensure_ascii=False, allow_nan=False)


class ResearchStore:
    """Persist public research without placing records in the repository."""

    def __init__(self, base_dir=None):
        self.root = Path(base_dir) if base_dir else private_data_dir() / "research"
        self.root.mkdir(parents=True, exist_ok=True)
        self.reports_dir = self.root / "reports"
        self.reports_dir.mkdir(parents=True, exist_ok=True)
        self.database = self.root / "research.sqlite3"
        self._initialize()

    @contextmanager
    def _connect(self):
        conn = sqlite3.connect(self.database)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        try:
            with conn:
                yield conn
        finally:
            conn.close()

    @staticmethod
    def now():
        return _now()

    def _initialize(self):
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS products (
                    product_key TEXT PRIMARY KEY,
                    product_type TEXT NOT NULL,
                    market TEXT,
                    symbol TEXT,
                    official_id TEXT,
                    name TEXT NOT NULL,
                    identity_status TEXT NOT NULL,
                    nisa_status TEXT NOT NULL DEFAULT 'unverified',
                    metadata_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS searches (
                    id TEXT PRIMARY KEY,
                    query TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    result_count INTEGER NOT NULL,
                    payload_json TEXT NOT NULL,
                    markdown_path TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS reports (
                    id TEXT PRIMARY KEY,
                    product_key TEXT NOT NULL REFERENCES products(product_key),
                    title TEXT NOT NULL,
                    analysis_date TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    markdown_path TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS watchlist_events (
                    id TEXT PRIMARY KEY,
                    product_key TEXT NOT NULL REFERENCES products(product_key),
                    status TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS comparisons (
                    id TEXT PRIMARY KEY,
                    created_at TEXT NOT NULL,
                    query TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    markdown_path TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS nisa_catalog (
                    product_type TEXT NOT NULL,
                    official_id TEXT NOT NULL,
                    name TEXT NOT NULL,
                    source_url TEXT NOT NULL,
                    checked_at TEXT NOT NULL,
                    PRIMARY KEY (product_type, official_id)
                );
                CREATE TABLE IF NOT EXISTS nisa_checks (
                    id TEXT PRIMARY KEY,
                    product_type TEXT NOT NULL,
                    identifier TEXT NOT NULL,
                    status TEXT NOT NULL,
                    checked_at TEXT NOT NULL,
                    payload_json TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_reports_product
                    ON reports(product_key, created_at DESC);
                CREATE INDEX IF NOT EXISTS idx_watchlist_product
                    ON watchlist_events(product_key, created_at DESC);
                """
            )

    def _write_markdown(self, record_id, text):
        path = self.reports_dir / f"{record_id}.md"
        fd, temporary = tempfile.mkstemp(prefix=f".{record_id}.", dir=self.reports_dir)
        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as stream:
                stream.write(text)
            os.replace(temporary, path)
        except Exception:
            if os.path.exists(temporary):
                os.unlink(temporary)
            raise
        return path.relative_to(self.root).as_posix()

    def _upsert_product(self, conn, product):
        product_type = product["type"]
        market = (product.get("market") or "").strip()
        symbol = (product.get("symbol") or "").strip()
        official_id = (product.get("official_id") or "").strip()
        identity = product.get("identity_status", "confirmed")
        identifier = official_id or symbol
        key = f"{product_type}:{market}:{identifier}" if identifier else f"provisional:{uuid.uuid4()}"
        if product.get("nisa_status", "unverified") == "eligible":
            normalized_type = "listed_fund" if product_type in {"etf", "reit"} else product_type
            catalog_id = identifier
            if normalized_type == "listed_fund" and catalog_id.upper().endswith(".T"):
                catalog_id = catalog_id[:-2]
            verified = conn.execute(
                "SELECT 1 FROM nisa_catalog WHERE product_type = ? AND official_id = ?",
                (normalized_type, catalog_id),
            ).fetchone()
            if verified is None:
                raise ValueError("NISA eligibility must match the locally verified official catalog")
        now = _now()
        metadata = {
            key: value for key, value in product.items()
            if key not in {"type", "market", "symbol", "official_id", "name", "identity_status", "nisa_status"}
        }
        conn.execute(
            """INSERT INTO products
               (product_key, product_type, market, symbol, official_id, name,
                identity_status, nisa_status, metadata_json, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
               ON CONFLICT(product_key) DO UPDATE SET
                 name=excluded.name, identity_status=excluded.identity_status,
                 nisa_status=excluded.nisa_status, metadata_json=excluded.metadata_json,
                 updated_at=excluded.updated_at""",
            (
                key, product_type, market or None, symbol or None, official_id or None,
                product["name"], identity, product.get("nisa_status", "unverified"),
                _json_dumps(metadata), now, now,
            ),
        )
        return key

    def _attach_nisa_citations(self, payload, report=False):
        """Attach official-list citations only when the local catalog confirms a match."""
        payload = copy.deepcopy(payload)
        sources = payload.setdefault("sources", [])
        if not isinstance(sources, list):
            return payload
        products = [payload.get("product", {})] if report else payload.get("candidates", [])
        with self._connect() as conn:
            for index, product in enumerate(products, 1):
                if product.get("nisa_status", "unverified") != "eligible":
                    continue
                product_type = product["type"]
                normalized_type = (
                    "listed_fund" if product_type in {"etf", "reit"} else product_type
                )
                identifier = product.get("official_id") or product.get("symbol") or ""
                if normalized_type == "listed_fund" and str(identifier).upper().endswith(".T"):
                    identifier = str(identifier)[:-2]
                row = conn.execute(
                    "SELECT name, source_url, checked_at FROM nisa_catalog "
                    "WHERE product_type = ? AND official_id = ?",
                    (normalized_type, str(identifier).strip()),
                ).fetchone()
                if row is None:
                    raise ValueError("NISA eligibility must match the locally verified official catalog")
                source_id = f"nisa-official-{index}"
                claim_ids = {
                    claim.get("id") for claim in payload.get("claims", [])
                    if isinstance(claim, dict)
                }
                while (
                    source_id in claim_ids
                    or any(source.get("id") == source_id for source in sources if isinstance(source, dict))
                ):
                    source_id += "-verified"
                sources.append({
                    "id": source_id,
                    "title": f"NISA成長投資枠対象商品一覧: {row['name']}",
                    "url": row["source_url"],
                    "accessed_at": row["checked_at"][:10],
                    "source_type": "official_eligibility",
                })
                if report:
                    claims = payload.get("claims")
                    if not isinstance(claims, list):
                        raise ValueError("claims must be a list when NISA eligibility is confirmed")
                    claims.append({
                        "id": source_id,
                        "text": "商品IDが公式NISA成長投資枠対象商品一覧に掲載されています。",
                        "type": "fact",
                        "source_ids": [source_id],
                    })
                else:
                    references = product.setdefault("source_ids", [])
                    if not isinstance(references, list):
                        raise ValueError("candidate.source_ids must be a list")
                    references.append(source_id)
        return payload

    def save_discovery(self, payload):
        """Store every discovery result, including zero-result searches."""
        validate_discovery(payload)
        payload = self._attach_nisa_citations(payload)
        validate_discovery(payload)
        record_id = f"search-{uuid.uuid4().hex}"
        content = render_discovery(payload, record_id)
        relative_path = self._write_markdown(record_id, content)
        try:
            with self._connect() as conn:
                for candidate in payload["candidates"]:
                    self._upsert_product(conn, candidate)
                conn.execute(
                    "INSERT INTO searches VALUES (?, ?, ?, ?, ?, ?)",
                    (
                        record_id, payload["query"], _now(), len(payload["candidates"]),
                        _json_dumps(payload), relative_path,
                    ),
                )
        except Exception:
            (self.root / relative_path).unlink(missing_ok=True)
            raise
        return record_id

    def save_report(self, payload):
        """Validate, render, and persist a cited product report."""
        validate_report(payload)
        payload = self._attach_nisa_citations(payload, report=True)
        validate_report(payload)
        record_id = f"report-{uuid.uuid4().hex}"
        content = render_report(payload, record_id)
        relative_path = self._write_markdown(record_id, content)
        try:
            with self._connect() as conn:
                product_key = self._upsert_product(conn, payload["product"])
                conn.execute(
                    "INSERT INTO reports VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (
                        record_id, product_key, payload["title"], payload["analysis_date"],
                        _now(), _json_dumps(payload), relative_path,
                    ),
                )
        except Exception:
            (self.root / relative_path).unlink(missing_ok=True)
            raise
        return record_id

    def save_numeric_report(self, symbol, data, score, verdict, product_type="listed_stock"):
        """Store the existing Yahoo Finance report data with an explicit source."""
        today = date.today().isoformat()
        retrieved_at = _now()
        source_id = "yahoo-finance"
        name = data.get("name") or symbol
        url = f"https://finance.yahoo.com/quote/{quote(str(symbol), safe='')}/"
        suffix_markets = {
            ".T": "JPX", ".SI": "SGX", ".HK": "HKEX", ".KS": "KRX",
            ".KQ": "KOSDAQ", ".TW": "TWSE", ".TWO": "TPEX", ".KL": "MYX",
            ".JK": "IDX", ".BK": "SET", ".AX": "ASX", ".L": "LSE",
            ".TO": "TSX", ".V": "TSXV",
        }
        market = data.get("exchange") or data.get("market")
        if not market:
            market = next(
                (exchange for suffix, exchange in suffix_markets.items()
                 if str(symbol).upper().endswith(suffix)),
                "US",
            )
        values = {key: value for key, value in data.items() if value is not None}
        claims = [
            {
                "id": f"metric-{index}",
                "text": f"{key}: {value}",
                "type": "fact",
                "source_ids": [source_id],
            }
            for index, (key, value) in enumerate(values.items(), 1)
        ]
        if not claims:
            claims = [{
                "id": "data-unavailable",
                "text": "取得可能な数値項目はありません。",
                "type": "unverified",
                "reason": "データ提供元から数値項目が返されませんでした。",
                "source_ids": [],
            }]
        payload = {
            "title": f"{name} ({symbol}) 数値レポート",
            "analysis_date": today,
            "product": {
                "type": product_type, "market": market,
                "symbol": symbol, "name": name, "identity_status": "confirmed",
                "nisa_status": "unverified",
            },
            "numeric_data": {
                "provider": "Yahoo Finance", "url": url, "retrieved_at": retrieved_at,
                "values": values,
                "calculated": {"value_score": score, "verdict": verdict},
            },
            "claims": claims,
            "sources": [{
                "id": source_id, "title": f"Yahoo Finance: {symbol}", "url": url,
                "accessed_at": today, "source_type": "market_data",
            }],
            "strengths": [],
            "risks": [],
            "competition": [],
            "unknowns": [],
        }
        return self.save_report(payload)

    def set_watch_status(self, product_key, status, confirm=False):
        """Append a user-confirmed watchlist state transition."""
        if not confirm:
            raise ValueError("watchlist changes require explicit confirmation")
        if status not in {"watching", "paused", "removed"}:
            raise ValueError("status must be watching, paused, or removed")
        with self._connect() as conn:
            product = conn.execute(
                "SELECT identity_status FROM products WHERE product_key = ?", (product_key,)
            ).fetchone()
            if product is None:
                raise ValueError(f"unknown product: {product_key}")
            if product["identity_status"] != "confirmed":
                raise ValueError("provisional product identities cannot enter the watchlist")
            conn.execute(
                "INSERT INTO watchlist_events VALUES (?, ?, ?, ?)",
                (f"watch-{uuid.uuid4().hex}", product_key, status, _now()),
            )

    def list_watchlist(self, include_removed=False):
        query = """
            SELECT p.product_key, p.product_type, p.market, p.symbol, p.official_id,
                   p.name, p.nisa_status, w.status, w.created_at AS changed_at
            FROM watchlist_events w
            JOIN products p ON p.product_key = w.product_key
            WHERE w.created_at = (
                SELECT MAX(w2.created_at) FROM watchlist_events w2
                WHERE w2.product_key = w.product_key
            )
        """
        if not include_removed:
            query += " AND w.status != 'removed'"
        query += " ORDER BY p.name COLLATE NOCASE"
        with self._connect() as conn:
            return [dict(row) for row in conn.execute(query)]

    def save_nisa_check(self, product_type, identifier, result):
        """Record every completed or failed product eligibility check."""
        check_id = f"nisa-check-{uuid.uuid4().hex}"
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO nisa_checks VALUES (?, ?, ?, ?, ?, ?)",
                (
                    check_id, product_type, str(identifier), result["status"], _now(),
                    _json_dumps(result),
                ),
            )
        return check_id

    def save_comparison(self, query, product_keys):
        """Compare latest structured reports and persist deterministic changes."""
        if not product_keys or len(set(product_keys)) != len(product_keys):
            raise ValueError("comparison requires unique product keys")
        with self._connect() as conn:
            entries = []
            for key in product_keys:
                row = conn.execute(
                    """SELECT r.id, r.payload_json FROM reports r
                       WHERE r.product_key = ? ORDER BY r.created_at DESC LIMIT 1""",
                    (key,),
                ).fetchone()
                if row is None:
                    raise ValueError(f"no saved report for product: {key}")
                entries.append((key, row["id"], json.loads(row["payload_json"])))
        changes = []
        if len(entries) >= 2:
            baseline = entries[0][2]
            baseline_values = (baseline.get("numeric_data") or {}).get("values", {})
            for key, report_id, payload in entries[1:]:
                values = (payload.get("numeric_data") or {}).get("values", {})
                for field in sorted(set(baseline_values) | set(values)):
                    if baseline_values.get(field) != values.get(field):
                        changes.append({
                            "product_key": key, "field": field,
                            "baseline": baseline_values.get(field), "current": values.get(field),
                        })
        record_id = f"comparison-{uuid.uuid4().hex}"
        payload = {
            "query": query,
            "products": [{"product_key": key, "report_id": report_id} for key, report_id, _ in entries],
            "changes": changes,
        }
        markdown = [
            f"# 比較履歴 {record_id}", "", f"- 比較条件: {query}", "",
            "## 参照レポート",
        ]
        markdown.extend(f"- `{key}`: [{report_id}](reports/{report_id}.md)" for key, report_id, _ in entries)
        markdown.extend(["", "## 構造化データの差分"])
        if changes:
            markdown.extend(
                f"- `{item['product_key']}` / {item['field']}: "
                f"{item['baseline']!r} → {item['current']!r}" for item in changes
            )
        else:
            markdown.append("- 比較できる数値差分はありません。")
        relative_path = self._write_markdown(record_id, "\n".join(markdown) + "\n")
        try:
            with self._connect() as conn:
                conn.execute(
                    "INSERT INTO comparisons VALUES (?, ?, ?, ?, ?)",
                    (record_id, _now(), query, _json_dumps(payload), relative_path),
                )
        except Exception:
            (self.root / relative_path).unlink(missing_ok=True)
            raise
        return record_id

    def search_history(self, query=""):
        """Search local research payloads and return matching records."""
        needle = query.casefold()
        tables = (
            ("searches", "query"), ("reports", "title"), ("comparisons", "query"),
            ("nisa_checks", "identifier"),
        )
        results = []
        with self._connect() as conn:
            for table, label_col in tables:
                timestamp_col = "checked_at" if table == "nisa_checks" else "created_at"
                rows = conn.execute(
                    f"SELECT id, {label_col} AS label, {timestamp_col} AS created_at, payload_json "
                    f"FROM {table}"
                )
                for row in rows:
                    searchable = (row["label"] + " " + row["payload_json"]).casefold()
                    if not needle or needle in searchable:
                        results.append({
                            "id": row["id"], "label": row["label"], "created_at": row["created_at"],
                            "markdown_path": None if table == "nisa_checks" else f"reports/{row['id']}.md",
                        })
        return sorted(results, key=lambda item: item["created_at"], reverse=True)

    def preview_delete(self, record_id):
        """Describe one research record before explicit deletion."""
        for table in ("searches", "reports", "comparisons", "nisa_checks"):
            with self._connect() as conn:
                if table == "nisa_checks":
                    row = conn.execute(
                        f"SELECT id, checked_at AS created_at, NULL AS markdown_path "
                        f"FROM {table} WHERE id = ?", (record_id,)
                    ).fetchone()
                else:
                    row = conn.execute(
                        f"SELECT id, created_at, markdown_path FROM {table} WHERE id = ?", (record_id,)
                    ).fetchone()
            if row:
                return {"id": row["id"], "table": table, "created_at": row["created_at"],
                        "markdown_path": row["markdown_path"]}
        return None

    def delete_record(self, record_id, confirm=False):
        """Delete a single previewed report, search, or comparison."""
        if not confirm:
            raise ValueError("deletion requires explicit confirmation")
        preview = self.preview_delete(record_id)
        if preview is None:
            raise ValueError(f"unknown research record: {record_id}")
        with self._connect() as conn:
            conn.execute(f"DELETE FROM {preview['table']} WHERE id = ?", (record_id,))
        if preview["markdown_path"]:
            path = (self.root / preview["markdown_path"]).resolve()
            if path.parent != self.reports_dir.resolve():
                raise ValueError("record path is outside the research reports directory")
            path.unlink(missing_ok=True)
        return preview

    def backup(self, destination):
        """Create an unencrypted ZIP backup of the database and Markdown reports."""
        destination = Path(destination).expanduser().resolve()
        if destination == self.database.resolve() or self.reports_dir.resolve() in destination.parents:
            raise ValueError("backup destination must not overwrite research data")
        destination.parent.mkdir(parents=True, exist_ok=True)
        fd, temporary = tempfile.mkstemp(prefix=".research-backup.", dir=destination.parent)
        os.close(fd)
        try:
            with zipfile.ZipFile(temporary, "w", zipfile.ZIP_DEFLATED) as archive:
                archive.write(self.database, "research.sqlite3")
                for path in self.reports_dir.rglob("*.md"):
                    archive.write(path, path.relative_to(self.root).as_posix())
            os.replace(temporary, destination)
        except Exception:
            if os.path.exists(temporary):
                os.unlink(temporary)
            raise
        return destination

    def restore(self, source, confirm=False):
        """Restore a ZIP after validating paths; existing research files are replaced."""
        if not confirm:
            raise ValueError("restore requires explicit confirmation")
        source = Path(source).expanduser()
        with zipfile.ZipFile(source) as archive:
            members = archive.infolist()
            names = [PurePosixPath(member.filename) for member in members]
            if any(path.is_absolute() or ".." in path.parts for path in names):
                raise ValueError("backup contains an unsafe path")
            allowed = {"research.sqlite3"}
            if any(not (path.as_posix() in allowed or (
                len(path.parts) >= 2 and path.parts[0] == "reports" and path.suffix == ".md"
            )) for path in names):
                raise ValueError("backup contains an unexpected file")
            if "research.sqlite3" not in {path.as_posix() for path in names}:
                raise ValueError("backup does not contain research.sqlite3")
            archive.extractall(self.root)
        self._initialize()
        return len(members)
