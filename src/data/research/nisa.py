"""Refresh and query official NISA growth-quota product lists."""

from html.parser import HTMLParser
from io import BytesIO
import unicodedata
from urllib.parse import urljoin

import requests
from openpyxl import load_workbook


IMAJ_PAGE = "https://www.imaj.or.jp/find/nisa_growth_productslist/"
JPX_PAGE = "https://www.jpx.co.jp/equities/products/etfs/issues/01.html"


class _Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []
        self._href = None
        self._text = []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self._href = dict(attrs).get("href")
            self._text = []

    def handle_data(self, data):
        if self._href is not None:
            self._text.append(data)

    def handle_endtag(self, tag):
        if tag == "a" and self._href is not None:
            self.links.append((self._href, " ".join(self._text).strip()))
            self._href = None
            self._text = []


def _get(url, session):
    response = session.get(url, timeout=30)
    response.raise_for_status()
    return response.content


def _excel_rows(content):
    workbook = load_workbook(BytesIO(content), read_only=True, data_only=True)
    sheet = workbook.worksheets[0]
    return list(sheet.iter_rows(min_row=3, values_only=True))


def _clean_code(value):
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value).strip()


def refresh_catalog(store, session=None):
    """Download IMAJ and JPX lists and atomically replace the local catalog."""
    session = session or requests.Session()
    imaj_html = _get(IMAJ_PAGE, session).decode("utf-8", errors="replace")
    imaj_links = _Links()
    imaj_links.feed(imaj_html)
    catalog = []
    expected = {
        "unlisted_fund_for_investor.xlsx": "investment_trust",
        "listed_fund_for_investor.xlsx": "listed_fund",
    }
    found = set()
    for href, _ in imaj_links.links:
        filename = href.rsplit("/", 1)[-1]
        if filename not in expected:
            continue
        found.add(filename)
        source_url = urljoin(IMAJ_PAGE, href)
        rows = _excel_rows(_get(source_url, session))
        for row in rows:
            if filename.startswith("unlisted"):
                code, name = _clean_code(row[2]), row[3]
                product_type = "investment_trust"
            else:
                code, name = _clean_code(row[3]), row[4]
                product_type = "listed_fund"
            if code and name and str(name).strip():
                catalog.append((product_type, code, str(name).strip(), source_url))
    if found != set(expected):
        raise ValueError(f"official IMAJ workbook links missing: {sorted(set(expected) - found)}")

    jpx_html = _get(JPX_PAGE, session).decode("utf-8", errors="replace")
    jpx_links = _Links()
    jpx_links.feed(jpx_html)
    xlsx_link = next(
        (href for href, label in jpx_links.links
         if href.lower().endswith(".xlsx")
         and "nisa" in unicodedata.normalize("NFKC", label).casefold()),
        None,
    )
    if not xlsx_link:
        raise ValueError("official JPX NISA workbook link was not found")
    source_url = urljoin(JPX_PAGE, xlsx_link)
    content = _get(source_url, session)
    catalog.extend(_parse_jpx_catalog(content, source_url))

    checked_at = store.now()
    with store._connect() as conn:
        conn.execute("DELETE FROM nisa_catalog")
        conn.executemany(
            """INSERT OR REPLACE INTO nisa_catalog
               (product_type, official_id, name, source_url, checked_at)
               VALUES (?, ?, ?, ?, ?)""",
            [(*entry, checked_at) for entry in catalog],
        )
        count = conn.execute("SELECT COUNT(*) FROM nisa_catalog").fetchone()[0]
    return {"count": count, "checked_at": checked_at, "sources": [IMAJ_PAGE, JPX_PAGE]}


def _parse_jpx_catalog(content, source_url):
    """Extract code/name columns from the NISA-specific JPX workbook."""
    workbook = load_workbook(BytesIO(content), read_only=True, data_only=True)
    sheet = workbook.worksheets[0]
    header_row = None
    code_column = name_column = None
    for row_index, row in enumerate(sheet.iter_rows(values_only=True), 1):
        cells = [str(value).strip() if value is not None else "" for value in row]
        code_headers = [
            i for i, cell in enumerate(cells)
            if "コード" in cell or "code" in cell.casefold()
        ]
        name_headers = [
            i for i, cell in enumerate(cells)
            if "名称" in cell or "銘柄名" in cell or "name" in cell.casefold()
        ]
        if code_headers and name_headers:
            header_row = row_index
            code_column = code_headers[0]
            name_column = name_headers[0]
            break
    if header_row is None:
        raise ValueError("could not identify code/name columns in the official JPX workbook")
    results = []
    for row in sheet.iter_rows(min_row=header_row + 1, values_only=True):
        if len(row) <= max(code_column, name_column):
            continue
        code = _clean_code(row[code_column])
        name = row[name_column]
        if code and name:
            results.append(("listed_fund", code, str(name).strip(), source_url))
    return results


def check_product(store, product_type, identifier, refresh=True, session=None):
    """Check official list membership; unknown categories remain unverified."""
    if product_type == "listed_stock":
        result = {
            "status": "unverified",
            "reason": "個別株の制度適格性と証券会社での取扱いを公式一覧で一括照合できません。",
            "source": "https://www.fsa.go.jp/policy/nisa2/",
        }
        store.save_nisa_check(product_type, identifier, result)
        return result
    normalized_type = "listed_fund" if product_type in {"etf", "reit"} else product_type
    if refresh:
        try:
            refresh_catalog(store, session=session)
        except (requests.RequestException, ValueError) as exc:
            store.save_nisa_check(
                product_type, identifier,
                {"status": "error", "reason": f"公式一覧を確認できませんでした: {exc}"},
            )
            raise
    catalog_id = str(identifier).strip()
    if normalized_type == "listed_fund" and catalog_id.upper().endswith(".T"):
        catalog_id = catalog_id[:-2]
    with store._connect() as conn:
        row = conn.execute(
            "SELECT name, source_url, checked_at FROM nisa_catalog "
            "WHERE product_type = ? AND official_id = ?",
            (normalized_type, catalog_id),
        ).fetchone()
    if row:
        result = {
            "status": "eligible", "name": row["name"], "source": row["source_url"],
            "checked_at": row["checked_at"],
        }
    else:
        result = {
            "status": "unverified",
            "reason": "取得した公式対象商品一覧に一致する商品IDがありません。非対象とは断定できません。",
            "source": IMAJ_PAGE,
        }
    store.save_nisa_check(product_type, identifier, result)
    return result
