"""Regression tests for local-only health and action-item processing."""

import builtins
from unittest.mock import MagicMock

from src.core.health.runner import run_health_check


def test_health_check_uses_no_graph_and_preserves_local_results(monkeypatch):
    imports = []
    original_import = builtins.__import__

    def guarded_import(name, *args, **kwargs):
        if name.startswith(("src.data.graph_query", "src.data.graph_store")):
            imports.append(name)
            raise ImportError(name)
        return original_import(name, *args, **kwargs)

    monkeypatch.setattr(
        "src.core.portfolio.portfolio_manager.get_snapshot",
        lambda *_: {"positions": [{
            "symbol": "AAPL", "name": "Apple", "evaluation_jpy": 1000,
            "market_cap": 1_000_000_000_000, "pnl_pct": 5,
        }]},
    )
    monkeypatch.setattr("src.data.note_manager.check_exit_rule", lambda *_: None)
    client = MagicMock()
    client.get_price_history.return_value = None
    client.get_stock_detail.return_value = {"price": 100, "name": "Apple"}
    monkeypatch.setattr(builtins, "__import__", guarded_import)

    result = run_health_check("unused.csv", client)

    assert imports == []
    assert result["summary"]["total"] == 1
    assert result["positions"][0]["symbol"] == "AAPL"
    assert "small_cap_allocation" in result
    assert "community_concentration" not in result
    assert "theme_exposure" not in result
