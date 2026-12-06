"""Tests for ISP-compliant Protocol interfaces (KIK-516).

Verifies that:
1. Each Protocol is well-formed (importable, usable as type hint).
2. The existing yahoo_client module structurally satisfies the Protocols.
3. A minimal mock satisfying only ScreeningProvider works in QueryScreener.
"""

from __future__ import annotations

from typing import Optional
from unittest.mock import MagicMock

import pandas as pd
import pytest


# ---------------------------------------------------------------------------
# Import the Protocols under test
# ---------------------------------------------------------------------------

from src.core.ports.market_data import (
    MacroDataProvider,
    PriceHistoryProvider,
    ScreeningProvider,
    StockInfoProvider,
)


# ---------------------------------------------------------------------------
# Helper: minimal concrete implementations for structural checks
# ---------------------------------------------------------------------------

class _MinimalScreeningProvider:
    """Minimal object that satisfies only ScreeningProvider."""

    def screen_stocks(
        self,
        query,
        size: int = 250,
        sort_field: str = "intradaymarketcap",
        sort_asc: bool = False,
        max_results: int = 0,
    ) -> list[dict]:
        return []


class _MinimalStockInfoProvider:
    """Minimal object that satisfies StockInfoProvider."""

    def get_stock_info(self, symbol: str) -> Optional[dict]:
        return None

    def get_stock_detail(self, symbol: str) -> Optional[dict]:
        return None

    def get_multiple_stocks(self, symbols: list[str]) -> dict[str, Optional[dict]]:
        return {}


class _MinimalPriceHistoryProvider:
    """Minimal object that satisfies PriceHistoryProvider."""

    def get_price_history(
        self, symbol: str, period: str = "1y"
    ) -> Optional[pd.DataFrame]:
        return None

    def get_stock_news(self, symbol: str, count: int = 10) -> list[dict]:
        return []


class _MinimalMacroDataProvider:
    """Minimal object that satisfies MacroDataProvider."""

    def get_macro_indicators(self) -> list[dict]:
        return []


# ---------------------------------------------------------------------------
# Protocol well-formedness tests
# ---------------------------------------------------------------------------

class TestProtocolsAreImportable:
    """Verify that all Protocols can be imported and used as type hints."""

    def test_stock_info_provider_importable(self):
        assert StockInfoProvider is not None

    def test_screening_provider_importable(self):
        assert ScreeningProvider is not None

    def test_price_history_provider_importable(self):
        assert PriceHistoryProvider is not None

    def test_macro_data_provider_importable(self):
        assert MacroDataProvider is not None


# ---------------------------------------------------------------------------
# Structural compatibility: minimal implementations satisfy Protocols
# ---------------------------------------------------------------------------

class TestMinimalImplementationsSatisfyProtocols:
    """Verify that minimal concrete classes satisfy each Protocol."""

    def test_minimal_screening_provider_satisfies_protocol(self):
        obj = _MinimalScreeningProvider()
        assert isinstance(obj, ScreeningProvider)

    def test_minimal_stock_info_provider_satisfies_protocol(self):
        obj = _MinimalStockInfoProvider()
        assert isinstance(obj, StockInfoProvider)

    def test_minimal_price_history_provider_satisfies_protocol(self):
        obj = _MinimalPriceHistoryProvider()
        assert isinstance(obj, PriceHistoryProvider)

    def test_minimal_macro_data_provider_satisfies_protocol(self):
        obj = _MinimalMacroDataProvider()
        assert isinstance(obj, MacroDataProvider)


# ---------------------------------------------------------------------------
# Protocol violation: missing method does NOT satisfy Protocol
# ---------------------------------------------------------------------------

class TestProtocolViolations:
    """Verify that incomplete implementations do NOT satisfy Protocols."""

    def test_object_missing_screen_stocks_does_not_satisfy_screening_provider(self):
        class _NoScreenStocks:
            pass

        obj = _NoScreenStocks()
        assert not isinstance(obj, ScreeningProvider)

    def test_object_missing_get_stock_info_does_not_satisfy_stock_info_provider(self):
        class _PartialStockInfo:
            def get_stock_detail(self, symbol: str):
                return None
            # Missing: get_stock_info, get_multiple_stocks

        obj = _PartialStockInfo()
        assert not isinstance(obj, StockInfoProvider)


# ---------------------------------------------------------------------------
# Structural compatibility: yahoo_client module satisfies Protocols
# ---------------------------------------------------------------------------

class TestYahooClientSatisfiesProtocols:
    """Verify that the real yahoo_client module satisfies all four Protocols."""

    def setup_method(self):
        from src.data import yahoo_client
        self.yahoo_client = yahoo_client

    def test_yahoo_client_satisfies_stock_info_provider(self):
        """yahoo_client has get_stock_info, get_stock_detail, get_multiple_stocks."""
        assert hasattr(self.yahoo_client, "get_stock_info")
        assert hasattr(self.yahoo_client, "get_stock_detail")
        assert hasattr(self.yahoo_client, "get_multiple_stocks")

    def test_yahoo_client_satisfies_screening_provider(self):
        """yahoo_client has screen_stocks."""
        assert hasattr(self.yahoo_client, "screen_stocks")

    def test_yahoo_client_satisfies_price_history_provider(self):
        """yahoo_client has get_price_history and get_stock_news."""
        assert hasattr(self.yahoo_client, "get_price_history")
        assert hasattr(self.yahoo_client, "get_stock_news")

    def test_yahoo_client_satisfies_macro_data_provider(self):
        """yahoo_client has get_macro_indicators."""
        assert hasattr(self.yahoo_client, "get_macro_indicators")

    def test_yahoo_client_functions_are_callable(self):
        """All Protocol methods are callable on yahoo_client."""
        assert callable(self.yahoo_client.get_stock_info)
        assert callable(self.yahoo_client.get_stock_detail)
        assert callable(self.yahoo_client.get_multiple_stocks)
        assert callable(self.yahoo_client.screen_stocks)
        assert callable(self.yahoo_client.get_price_history)
        assert callable(self.yahoo_client.get_stock_news)
        assert callable(self.yahoo_client.get_macro_indicators)


# ---------------------------------------------------------------------------
# Integration: QueryScreener accepts any ScreeningProvider
# ---------------------------------------------------------------------------

class TestQueryScreenerAcceptsScreeningProvider:
    """Verify that QueryScreener works with any ScreeningProvider implementation."""

    def test_query_screener_accepts_minimal_screening_provider(self):
        """A minimal ScreeningProvider (not the real yahoo_client) works in QueryScreener."""
        from src.core.screening.query_screener import QueryScreener

        provider = _MinimalScreeningProvider()
        # QueryScreener should accept any ScreeningProvider without error
        screener = QueryScreener(yahoo_client=provider)
        assert screener.yahoo_client is provider

    def test_query_screener_accepts_mock_screening_provider(self):
        """A MagicMock satisfying ScreeningProvider interface works in QueryScreener."""
        from src.core.screening.query_screener import QueryScreener

        mock_provider = MagicMock()
        mock_provider.screen_stocks.return_value = []

        screener = QueryScreener(yahoo_client=mock_provider)
        assert screener.yahoo_client is mock_provider

    def test_query_screener_calls_screen_stocks_on_provider(self, monkeypatch):
        """QueryScreener delegates screen_stocks to the injected provider."""
        from src.core.screening.query_screener import QueryScreener

        mock_provider = MagicMock(spec=_MinimalScreeningProvider)
        mock_provider.screen_stocks.return_value = []

        screener = QueryScreener(yahoo_client=mock_provider)

        # screen() takes region + optional preset; it calls yahoo_client.screen_stocks internally
        screener.screen(region="japan", preset="value", top_n=5)
        mock_provider.screen_stocks.assert_called_once()


# ---------------------------------------------------------------------------
# Ports package exports
# ---------------------------------------------------------------------------

class TestPortsPackageExports:
    """Verify that src.core.ports exports all expected names."""

    def test_all_protocols_exported_from_ports(self):
        from src.core import ports

        expected = [
            "StockInfoProvider",
            "ScreeningProvider",
            "PriceHistoryProvider",
            "MacroDataProvider",
        ]
        for name in expected:
            assert hasattr(ports, name), f"src.core.ports missing: {name}"
