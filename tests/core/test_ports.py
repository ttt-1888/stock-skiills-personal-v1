"""Tests for src/core/ports — Protocol-based port interfaces (KIK-513).

Verifies that remaining port definitions are importable.
"""

from __future__ import annotations

# ---------------------------------------------------------------------------
# 1. Protocol definitions are importable
# ---------------------------------------------------------------------------

class TestPortImports:
    def test_stock_info_provider_importable(self):
        from src.core.ports.market_data import StockInfoProvider
        assert StockInfoProvider is not None

    def test_price_history_provider_importable(self):
        from src.core.ports.market_data import PriceHistoryProvider
        assert PriceHistoryProvider is not None

    def test_screening_provider_importable(self):
        from src.core.ports.market_data import ScreeningProvider
        assert ScreeningProvider is not None

    def test_history_store_importable(self):
        from src.core.ports.storage import HistoryStore
        assert HistoryStore is not None

    def test_note_store_importable(self):
        from src.core.ports.storage import NoteStore
        assert NoteStore is not None

    def test_package_re_exports_all_ports(self):
        from src.core.ports import (
            StockInfoProvider, ScreeningProvider, PriceHistoryProvider,
            HistoryStore, NoteStore,
        )
        assert all(p is not None for p in [
            StockInfoProvider, ScreeningProvider, PriceHistoryProvider,
            HistoryStore, NoteStore,
        ])
