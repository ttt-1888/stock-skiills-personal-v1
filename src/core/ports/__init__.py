"""Port interfaces for SOLID compliance (KIK-513 DIP, KIK-516 ISP).

Protocol-based interfaces that decouple Core from Data layer.
Existing modules satisfy these protocols structurally — no modification needed.

Market data (yahoo_client) — ISP-split (KIK-516):
  StockInfoProvider     — get_stock_info, get_stock_detail, get_multiple_stocks
  ScreeningProvider     — screen_stocks
  PriceHistoryProvider  — get_price_history, get_stock_news
  MacroDataProvider     — get_macro_indicators

Storage — DIP (KIK-513):
  HistoryStore          — screening/report/research history
  NoteStore             — investment notes
"""

from src.core.ports.market_data import (
    MacroDataProvider,
    PriceHistoryProvider,
    ScreeningProvider,
    StockInfoProvider,
)
from src.core.ports.storage import HistoryStore, NoteStore

__all__ = [
    # Yahoo-client protocols — ISP (KIK-516)
    "StockInfoProvider",
    "ScreeningProvider",
    "PriceHistoryProvider",
    "MacroDataProvider",
    # Storage protocols (KIK-513)
    "HistoryStore",
    "NoteStore",
]
