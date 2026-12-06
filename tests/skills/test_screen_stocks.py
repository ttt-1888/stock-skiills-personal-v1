"""Screening CLI behavior after retiring external research integrations."""

import importlib.util
import sys
from pathlib import Path
from unittest.mock import Mock

import pytest

from src.core.screening import query_screener


@pytest.fixture
def screen_script():
    path = (Path(__file__).resolve().parents[2] / ".claude" / "skills"
            / "screen-stocks" / "scripts" / "run_screen.py")
    spec = importlib.util.spec_from_file_location("screen_stocks_cli", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize("arguments", [
    ["--preset", "trending"],
    ["--auto-theme"],
])
def test_retired_options_are_rejected(screen_script, monkeypatch, arguments):
    monkeypatch.setattr(sys, "argv", ["run_screen.py", *arguments])
    with pytest.raises(SystemExit) as exc:
        screen_script.main()
    assert exc.value.code == 2


@pytest.mark.parametrize("theme", [None, "ai"])
def test_yahoo_screening_and_explicit_theme(screen_script, monkeypatch, capsys, theme):
    args = ["run_screen.py", "--region", "us", "--preset", "value", "--top", "1"]
    if theme:
        args += ["--theme", theme]
    monkeypatch.setattr(sys, "argv", args)
    build_query = Mock(wraps=query_screener.build_query)
    monkeypatch.setattr(query_screener, "build_query", build_query)
    screen = Mock(return_value=[{
        "symbol": "TEST", "shortName": "Test", "regularMarketPrice": 100,
        "trailingPE": 10, "priceToBook": 1, "dividendYield": 3,
        "returnOnEquity": 0.15,
    }])
    monkeypatch.setattr(screen_script.yahoo_client, "screen_stocks", screen)
    save = Mock()
    monkeypatch.setattr(screen_script, "_save_history", save)

    screen_script.main()

    screen.assert_called_once()
    assert build_query.call_args.kwargs["theme"] == theme
    assert save.call_args.kwargs["theme"] == theme
    assert save.call_args.args[2][0]["symbol"] == "TEST"
    assert "TEST" in capsys.readouterr().out
