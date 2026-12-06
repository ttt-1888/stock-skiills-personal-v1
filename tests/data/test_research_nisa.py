"""Offline tests for official NISA workbook parsing."""

from io import BytesIO

from openpyxl import Workbook

from src.data.research.nisa import _parse_jpx_catalog, check_product, refresh_catalog
from src.data.research.store import ResearchStore


def _workbook(rows):
    workbook = Workbook()
    sheet = workbook.active
    for row in rows:
        sheet.append(row)
    output = BytesIO()
    workbook.save(output)
    return output.getvalue()


class _Response:
    def __init__(self, content):
        self.content = content

    def raise_for_status(self):
        return None


class _Session:
    def __init__(self, responses):
        self.responses = responses

    def get(self, url, timeout):
        return _Response(self.responses[url])


def test_parse_jpx_nisa_workbook_by_headers():
    workbook = Workbook()
    sheet = workbook.active
    sheet.append(["NISA対象銘柄"])
    sheet.append(["コード", "銘柄名", "区分"])
    sheet.append(["1234", "Example ETF", "ETF"])
    output = BytesIO()
    workbook.save(output)

    parsed = _parse_jpx_catalog(output.getvalue(), "https://example.com/list.xlsx")

    assert parsed == [("listed_fund", "1234", "Example ETF", "https://example.com/list.xlsx")]


def test_refreshes_official_lists_and_checks_exact_product_id(tmp_path):
    base = "https://www.imaj.or.jp/find/nisa_growth_productslist/"
    jpx = "https://www.jpx.co.jp/equities/products/etfs/issues/01.html"
    urls = {
        base: (
            '<a href="/find/nisa_growth_productslist/xlsx-cms/unlisted_fund_for_investor.xlsx">Unlisted fund</a>'
            '<a href="/find/nisa_growth_productslist/xlsx-cms/listed_fund_for_investor.xlsx">Listed fund</a>'
        ).encode(),
        base + "xlsx-cms/unlisted_fund_for_investor.xlsx": _workbook([
            ["title"], ["date", "change", "code", "name"],
            ["20261201", "add", "FUND01", "Example Trust"],
        ]),
        base + "xlsx-cms/listed_fund_for_investor.xlsx": _workbook([
            ["title"], ["date", "change", "kind", "code", "name"],
            ["20261201", "add", "ETF", "1306", "Example ETF"],
        ]),
        jpx: '<a href="/equities/products/etfs/issues/nisa.xlsx">NISA eligible list</a>'.encode(),
        "https://www.jpx.co.jp/equities/products/etfs/issues/nisa.xlsx": _workbook([
            ["title"], ["Code", "Name"], ["1557", "Foreign ETF"],
        ]),
    }
    store = ResearchStore(tmp_path)

    result = refresh_catalog(store, session=_Session(urls))

    assert result["count"] == 3
    assert check_product(store, "investment_trust", "FUND01", refresh=False)["status"] == "eligible"
    assert check_product(store, "etf", "1557.T", refresh=False)["status"] == "eligible"
    unknown = check_product(store, "reit", "9999", refresh=False)
    assert unknown["status"] == "unverified"
    assert "非対象とは断定できません" in unknown["reason"]


def test_listed_stock_is_not_misrepresented_as_verified(tmp_path):
    store = ResearchStore(tmp_path)

    result = check_product(store, "listed_stock", "7203.T")

    assert result["status"] == "unverified"
    history = store.search_history("7203.T")
    assert history[0]["id"].startswith("nisa-check-")
    preview = store.preview_delete(history[0]["id"])
    assert preview["table"] == "nisa_checks"
    store.delete_record(history[0]["id"], confirm=True)
    assert store.search_history("7203.T") == []
