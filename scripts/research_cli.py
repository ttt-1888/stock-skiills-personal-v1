#!/usr/bin/env python3
"""Local CLI for cited public-market research records."""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.data.research.nisa import check_product, refresh_catalog
from src.data.research.store import ResearchStore


def _read_payload(path):
    if path == "-":
        return json.load(sys.stdin)
    with open(path, encoding="utf-8") as stream:
        return json.load(stream)


def _print(value):
    print(json.dumps(value, ensure_ascii=False, indent=2, default=str))


def main(argv=None):
    parser = argparse.ArgumentParser(description="ローカル調査データ管理")
    commands = parser.add_subparsers(dest="command", required=True)

    discovery = commands.add_parser("save-discovery", help="候補探索を保存")
    discovery.add_argument("--input", required=True, help="JSON file path or - for stdin")

    report = commands.add_parser("save-report", help="出典付きレポートを保存")
    report.add_argument("--input", required=True, help="JSON file path or - for stdin")

    history = commands.add_parser("history", help="保存した探索・レポート・比較を検索")
    history.add_argument("--query", default="")

    products = commands.add_parser("products", help="保存済みの商品IDを検索")
    products.add_argument("--query", default="")

    watch = commands.add_parser("watch", help="ウォッチ状態を表示・変更")
    watch.add_argument("action", choices=["list", "set"])
    watch.add_argument("--product-key")
    watch.add_argument("--status", choices=["watching", "paused", "removed"])
    watch.add_argument("--confirm", action="store_true")
    watch.add_argument("--include-removed", action="store_true")

    compare = commands.add_parser("compare", help="保存済みレポートを比較")
    compare.add_argument("--query", required=True)
    compare.add_argument("--product-keys", required=True, help="comma-separated keys")

    delete_preview = commands.add_parser("delete-preview", help="削除対象の内容を確認")
    delete_preview.add_argument("--record-id", required=True)

    delete = commands.add_parser("delete", help="プレビュー済み記録を削除")
    delete.add_argument("--record-id", required=True)
    delete.add_argument("--confirm", action="store_true")

    backup = commands.add_parser("backup", help="暗号化なしZIPバックアップを作成")
    backup.add_argument("--output", required=True)

    restore = commands.add_parser("restore", help="ZIPバックアップから復元")
    restore.add_argument("--input", required=True)
    restore.add_argument("--confirm", action="store_true")

    commands.add_parser("nisa-refresh", help="公式NISA対象商品一覧を一括更新")
    nisa = commands.add_parser("nisa-check", help="公式NISA対象商品一覧を照合")
    nisa.add_argument("--type", required=True, choices=["listed_stock", "etf", "reit", "investment_trust"])
    nisa.add_argument("--identifier", required=True)
    nisa.add_argument("--no-refresh", action="store_true")

    args = parser.parse_args(argv)
    store = ResearchStore()

    if args.command == "save-discovery":
        _print({"record_id": store.save_discovery(_read_payload(args.input))})
    elif args.command == "save-report":
        _print({"record_id": store.save_report(_read_payload(args.input))})
    elif args.command == "history":
        _print(store.search_history(args.query))
    elif args.command == "products":
        needle = args.query.casefold()
        with store._connect() as conn:
            rows = conn.execute(
                "SELECT product_key, product_type, market, symbol, official_id, name, "
                "identity_status, nisa_status FROM products ORDER BY updated_at DESC"
            )
            _print([
                dict(row) for row in rows
                if not needle or needle in " ".join(str(value) for value in row).casefold()
            ])
    elif args.command == "watch":
        if args.action == "list":
            _print(store.list_watchlist(args.include_removed))
        else:
            if not args.product_key or not args.status:
                parser.error("watch set requires --product-key and --status")
            store.set_watch_status(args.product_key, args.status, confirm=args.confirm)
            _print({"product_key": args.product_key, "status": args.status})
    elif args.command == "compare":
        keys = [key.strip() for key in args.product_keys.split(",") if key.strip()]
        _print({"record_id": store.save_comparison(args.query, keys)})
    elif args.command == "delete-preview":
        preview = store.preview_delete(args.record_id)
        if preview is None:
            parser.error(f"unknown research record: {args.record_id}")
        _print(preview)
    elif args.command == "delete":
        _print(store.delete_record(args.record_id, confirm=args.confirm))
    elif args.command == "backup":
        path = store.backup(Path(args.output))
        _print({
            "backup": str(path),
            "encrypted": False,
            "warning": "バックアップZIPは暗号化されません。",
        })
    elif args.command == "restore":
        _print({"restored_files": store.restore(args.input, confirm=args.confirm)})
    elif args.command == "nisa-refresh":
        _print(refresh_catalog(store))
    elif args.command == "nisa-check":
        _print(check_product(
            store, args.type, args.identifier, refresh=not args.no_refresh
        ))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (ValueError, OSError, json.JSONDecodeError) as exc:
        print(f"エラー: {exc}", file=sys.stderr)
        raise SystemExit(2)
