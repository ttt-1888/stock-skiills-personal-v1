#!/usr/bin/env python3
"""Entry point for the screen-stocks skill (KIK-514: Registry pattern).

Supports two modes:
  --mode query  (default): Uses yfinance EquityQuery -- no symbol list needed.
  --mode legacy          : Uses the original ValueScreener
                           with predefined symbol lists per market.
"""

import argparse
import sys
import os
from datetime import date
from urllib.parse import quote

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "..", ".."))

from scripts.common import HAS_HISTORY_STORE
from src.data import yahoo_client
from src.core.screening.screener import ValueScreener
from src.core.screening.screener_registry import (
    build_default_registry, RegionConfig, run_screener_with_spec,
)
from src.output.formatter import format_markdown
from src.markets.japan import JapanMarket
from src.markets.us import USMarket
from src.markets.asean import ASEANMarket

# Module availability from common.py (KIK-448); import specific functions when available
HAS_HISTORY = HAS_HISTORY_STORE
if HAS_HISTORY:
    from src.data.history import save_screening

# --- Registry & RegionConfig (KIK-514) ---
_registry = build_default_registry()
_region_config = RegionConfig()

# Legacy market classes (only used by run_legacy_mode)
MARKETS = {
    "japan": JapanMarket,
    "us": USMarket,
    "asean": ASEANMarket,
}

VALID_SECTORS = [
    "Technology",
    "Financial Services",
    "Healthcare",
    "Consumer Cyclical",
    "Industrials",
    "Communication Services",
    "Consumer Defensive",
    "Energy",
    "Basic Materials",
    "Real Estate",
    "Utilities",
]


def _save_history(preset, region_code, results, sector=None, theme=None):
    """Save screening history (KIK-406)."""
    if HAS_HISTORY and results:
        try:
            save_screening(preset=preset, region=region_code, results=results, sector=sector, theme=theme)
        except Exception as e:
            print(f"Warning: 履歴保存失敗: {e}", file=sys.stderr)


def _save_research(preset, region_code, results, sector=None, theme=None):
    """Save up to ten cited screening candidates outside the repository."""
    from src.data.research.store import ResearchStore

    candidates = []
    sources = []
    for index, result in enumerate(results[:10], 1):
        symbol = result.get("symbol") or result.get("ticker")
        name = result.get("name")
        if not symbol or not name:
            continue
        source_id = f"yahoo-{index}"
        sources.append({
            "id": source_id,
            "title": f"Yahoo Finance: {symbol}",
            "url": f"https://finance.yahoo.com/quote/{quote(str(symbol), safe='')}/",
            "accessed_at": date.today().isoformat(),
            "source_type": "market_data",
        })
        candidates.append({
            "type": "listed_stock",
            "market": region_code,
            "symbol": str(symbol),
            "name": str(name),
            "identity_status": "confirmed",
            "nisa_status": "unverified",
            "industry": result.get("industry") or result.get("sector") or "未確認",
            "source_ids": [source_id],
        })
    payload = {
        "query": f"{region_code} {preset} screening",
        "searched_at": date.today().isoformat(),
        "region": region_code,
        "preset": preset,
        "sector": sector,
        "theme": theme,
        "candidates": candidates,
        "sources": sources,
    }
    if not candidates:
        payload["result_summary"] = "有効な銘柄コードと名称を持つ候補はありませんでした。"
    if len(results) > len(candidates):
        payload["result_summary"] = (
            f"有効な候補のうち上位{len(candidates)}件を保存しました（元の結果: {len(results)}件）。"
        )
    record_id = ResearchStore().save_discovery(payload)
    print(f"\nResearch record saved locally: {record_id}")


def _run_single_region(spec, region_code, args):
    """Run screening for a single region using ScreenerSpec (KIK-514).

    Handles header printing, screener execution, formatting, and history saving.
    """
    region_name = _region_config.display_name(region_code)
    sector_label = f" [{args.sector}]" if args.sector else ""
    theme_label = f" [{args.theme}]" if args.theme else ""

    # Momentum has special display name with submode
    if spec.preset == "momentum":
        submode = getattr(args, "submode", None) or "surge"
        submode_labels = {"stable": "安定上昇", "surge": "急騰ブレイクアウト"}
        label = submode_labels.get(submode, submode)
        display = f"モメンタム（{label}）"
    else:
        display = spec.display_name

    print(f"\n## {region_name} - {display}{sector_label}{theme_label} スクリーニング結果\n")

    # Step messages
    step1, step2_tmpl = spec.step_messages
    if step1:
        print(step1)

    # Execute screening via registry
    results = run_screener_with_spec(
        spec, yahoo_client, region_code, _region_config,
        top_n=args.top, sector=args.sector, theme=args.theme,
        args=args,
    )
    if step2_tmpl:
        print(f"{step2_tmpl.format(n=len(results))}\n")
    # Extra warnings (e.g. small-cap liquidity)
    for warning in spec.extra_warnings:
        print(f"{warning}\n")

    # Format and print results
    print(spec.formatter(results))
    if args.save_research:
        _save_research(spec.preset, region_code, results, sector=args.sector, theme=args.theme)
    else:
        _save_history(spec.preset, region_code, results, sector=args.sector, theme=args.theme)
    print()


def run_query_mode(args):
    """Run screening using EquityQuery (default mode)."""

    region_key = args.region.lower()
    regions = _region_config.expand(region_key)

    spec = _registry.get(args.preset)

    # with-pullback is a special mode for QueryScreener presets
    if args.with_pullback and spec.category == "query":
        from src.output.formatter import format_pullback_markdown
        from src.core.screening.screener import QueryScreener

        screener = QueryScreener(yahoo_client)
        for region_code in regions:
            region_name = _region_config.display_name(region_code)
            sector_label = f" [{args.sector}]" if args.sector else ""
            theme_label = f" [{args.theme}]" if args.theme else ""
            results = screener.screen(
                region=region_code,
                preset=args.preset,
                sector=args.sector,
                theme=args.theme,
                top_n=args.top,
                with_pullback=True,
            )
            pullback_label = " + 押し目フィルタ"
            print(f"\n## {region_name} - {args.preset}{sector_label}{theme_label}{pullback_label} スクリーニング結果 (EquityQuery)\n")
            print(format_pullback_markdown(results))
            if args.save_research:
                _save_research(args.preset, region_code, results, sector=args.sector, theme=args.theme)
            else:
                _save_history(args.preset, region_code, results, sector=args.sector, theme=args.theme)
            print()
        return

    # Standard flow: use ScreenerSpec for all presets (KIK-514)
    for region_code in regions:
        _run_single_region(spec, region_code, args)


def run_legacy_mode(args):
    """Run screening using the original ValueScreener."""
    print(
        "⚠️  [DEPRECATED] --mode legacy は非推奨です。"
        " QueryScreener (デフォルト) を使用してください。"
        " --mode legacy は将来削除予定です。"
    )
    # Map region to legacy market names
    region_to_market = {
        "japan": "japan",
        "jp": "japan",
        "us": "us",
        "asean": "asean",
        "all": "all",
    }
    market_key = region_to_market.get(args.region.lower())
    if market_key is None:
        print(f"Error: Legacy mode only supports japan/us/asean/all. Got: {args.region}")
        print("Use --mode query for other regions.")
        sys.exit(1)

    if market_key == "all":
        markets_to_run = list(MARKETS.items())
    else:
        if market_key not in MARKETS:
            print(f"Error: Unknown market '{market_key}'")
            sys.exit(1)
        markets_to_run = [(market_key, MARKETS[market_key])]

    client = yahoo_client

    for market_name, market_cls in markets_to_run:
        market = market_cls()

        screener = ValueScreener(client, market)
        results = screener.screen(preset=args.preset, top_n=args.top)
        print(f"\n## {market.name} - {args.preset} スクリーニング結果\n")
        print(format_markdown(results))
        if args.save_research:
            _save_research(args.preset, market_name, results)
        else:
            _save_history(args.preset, market_name, results)
        print()


def main():
    parser = argparse.ArgumentParser(description="割安株スクリーニング")

    # --region is the primary argument; --market is kept for backward compatibility
    parser.add_argument(
        "--region",
        default=None,
        help="Region/market to screen (e.g. japan, us, asean, sg, hk, kr, tw, cn)",
    )
    parser.add_argument(
        "--market",
        default=None,
        help="(Legacy) Alias for --region. Kept for backward compatibility.",
    )
    parser.add_argument(
        "--preset",
        default="value",
        choices=_registry.list_presets(),
    )
    parser.add_argument(
        "--submode",
        default=None,
        choices=["stable", "surge"],
        help="Sub-mode for momentum preset: 'stable' (steady uptrend) or 'surge' (breakout). Default: surge.",
    )
    parser.add_argument(
        "--sector",
        default=None,
        help=f"Sector filter. Options: {', '.join(VALID_SECTORS)}",
    )
    parser.add_argument(
        "--theme",
        default=None,
        help="Theme filter (e.g., ai, ev, defense, cloud-saas). Supported by all presets except pullback/alpha.",
    )
    parser.add_argument("--top", type=int, default=20)
    parser.add_argument(
        "--with-pullback",
        action="store_true",
        default=False,
        help="任意プリセットにテクニカル押し目フィルタを追加適用",
    )
    parser.add_argument(
        "--mode",
        default="query",
        choices=["query", "legacy"],
        help="Screening mode: 'query' (EquityQuery, default) or 'legacy' (symbol list based)",
    )
    parser.add_argument(
        "--save-research",
        action="store_true",
        help="Save the top 10 cited results to the user-local research database instead of repository history.",
    )

    args = parser.parse_args()

    # Resolve --region from --market if --region not given
    if args.region is None:
        args.region = args.market if args.market else "japan"

    # Normalize region
    args.region = args.region.lower()

    # Validate sector
    if args.sector is not None:
        # Allow case-insensitive matching
        matched = None
        for s in VALID_SECTORS:
            if s.lower() == args.sector.lower():
                matched = s
                break
        if matched is None:
            print(f"Warning: Unknown sector '{args.sector}'. Valid sectors:")
            for s in VALID_SECTORS:
                print(f"  - {s}")
            sys.exit(1)
        args.sector = matched

    # Validate theme (KIK-439) — use registry for theme support check
    if args.theme is not None:
        spec = _registry.get(args.preset)
        if not spec.supports_theme:
            print(f"Warning: --theme is not supported with --preset {args.preset}. Ignoring --theme.")
            args.theme = None
        else:
            try:
                from src.core.screening.query_builder import load_themes
                valid_themes = load_themes()
                if args.theme not in valid_themes:
                    print(f"Warning: Unknown theme '{args.theme}'. Valid themes:")
                    for key, td in sorted(valid_themes.items()):
                        print(f"  - {key}: {td.get('description', '')}")
                    sys.exit(1)
            except Exception:
                pass  # Graceful degradation if themes.yaml is unavailable

    # Legacy mode check — use registry (KIK-514)
    if args.mode == "legacy":
        spec = _registry.get(args.preset)
        if not spec.supports_legacy:
            print(f"Note: {args.preset} preset requires query mode. Switching to --mode query.")
            args.mode = "query"

    if args.mode == "query":
        run_query_mode(args)
    else:
        run_legacy_mode(args)

if __name__ == "__main__":
    main()
