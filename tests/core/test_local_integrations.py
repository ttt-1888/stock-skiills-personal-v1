"""Regression tests for local-only health and action-item processing."""

import builtins
from unittest.mock import MagicMock

from src.core.action_item_bridge import process_action_items
from src.core.health.runner import run_health_check
from src.core.proactive_engine import get_suggestions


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


def test_action_items_are_local_and_deduplicated():
    suggestion = {"title": "AAPL EXIT", "reason": "", "urgency": "high"}
    health = {"positions": [{"symbol": "AAPL", "alert": {"level": "exit"}}]}

    items = process_action_items([suggestion, suggestion], health)

    assert len(items) == 1
    assert items[0]["symbol"] == "AAPL"
    assert "neo4j_saved" not in items[0]
    assert process_action_items([]) == []


def test_suggestions_do_not_query_graph(monkeypatch):
    imports = []
    original_import = builtins.__import__

    def guarded_import(name, *args, **kwargs):
        if name.startswith(("src.data.graph_query", "src.data.graph_store")):
            imports.append(name)
            raise ImportError(name)
        return original_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", guarded_import)
    assert get_suggestions(symbol="AAPL", sector="Technology") == []
    assert get_suggestions(context="決算")[0]["title"] == "決算関連銘柄のフォローアップ"
    assert imports == []
