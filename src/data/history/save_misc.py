"""Save stress test and forecast results to history (KIK-578 split from save.py)."""

import json
from datetime import date, datetime

from src.data.history._helpers import (
    _safe_filename,
    _history_dir,
    _sanitize,
)


def save_stress_test(
    scenario: str,
    symbols: list[str],
    portfolio_impact: float,
    per_stock_impacts: list[dict] | None = None,
    var_result: dict | None = None,
    high_correlation_pairs: list | None = None,
    concentration: dict | None = None,
    recommendations: list | None = None,
    base_dir: str = "data/history",
    sync_external: bool = True,
) -> str:
    """Save stress test results to JSON (KIK-428).

    ``sync_external`` is retained for compatibility; False preserves same-day files.

    Returns the absolute path of the saved file.
    """
    today = date.today().isoformat()
    now = datetime.now().isoformat(timespec="seconds")
    identifier = _safe_filename(scenario)
    filename = f"{today}_{identifier}.json"

    payload = {
        "category": "stress_test",
        "date": today,
        "timestamp": now,
        "scenario": scenario,
        "symbols": symbols,
        "portfolio_impact": portfolio_impact,
        "per_stock_impacts": per_stock_impacts or [],
        "var_result": var_result or {},
        "high_correlation_pairs": high_correlation_pairs or [],
        "concentration": concentration or {},
        "recommendations": recommendations or [],
        "_saved_at": now,
    }

    d = _history_dir("stress_test", base_dir)
    path = d / filename
    if not sync_external and path.exists():
        suffix = datetime.now().strftime("%H%M%S%f")
        path = d / f"{today}_{identifier}_{suffix}.json"
    with open(path, "w", encoding="utf-8") as f:
        json.dump(_sanitize(payload), f, ensure_ascii=False, indent=2)

    return str(path.resolve())


def save_forecast(
    positions: list[dict],
    total_value_jpy: float = 0,
    base_dir: str = "data/history",
) -> str:
    """Save forecast results to JSON (KIK-428).

    Parameters
    ----------
    positions : list[dict]
        Per-position forecast data with optimistic/base/pessimistic returns.
    total_value_jpy : float
        Total portfolio value in JPY.
    base_dir : str
        Root history directory.

    Returns the absolute path of the saved file.
    """
    today = date.today().isoformat()
    now = datetime.now().isoformat(timespec="seconds")
    filename = f"{today}_forecast.json"

    # Extract portfolio-level 3-scenario returns from positions
    opt_returns = [p.get("optimistic", 0) for p in positions if p.get("symbol")]
    base_returns = [p.get("base", 0) for p in positions if p.get("symbol")]
    pess_returns = [p.get("pessimistic", 0) for p in positions if p.get("symbol")]
    avg_opt = sum(opt_returns) / len(opt_returns) if opt_returns else 0
    avg_base = sum(base_returns) / len(base_returns) if base_returns else 0
    avg_pess = sum(pess_returns) / len(pess_returns) if pess_returns else 0

    payload = {
        "category": "forecast",
        "date": today,
        "timestamp": now,
        "portfolio": {
            "optimistic": avg_opt,
            "base": avg_base,
            "pessimistic": avg_pess,
        },
        "positions": positions,
        "total_value_jpy": total_value_jpy,
        "_saved_at": now,
    }

    d = _history_dir("forecast", base_dir)
    path = d / filename
    with open(path, "w", encoding="utf-8") as f:
        json.dump(_sanitize(payload), f, ensure_ascii=False, indent=2)

    return str(path.resolve())
