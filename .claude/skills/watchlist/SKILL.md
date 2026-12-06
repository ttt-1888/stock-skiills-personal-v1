---
name: watchlist
description: ウォッチリストの管理。銘柄の追加・削除・一覧表示。
argument-hint: "[show|add|remove|list] [name] [symbols...]  例: show my-list, add my-list 7203.T AAPL"
allowed-tools: Bash(uv run python *)
---

# ウォッチリスト管理スキル

$ARGUMENTS を解析し、以下のコマンドを実行してください。

候補探索・深掘りレポートに紐づく商品IDの確定、状態変更、過去調査との比較を依頼された場合は `/market-research` を使用してください。このスキルは従来の単純な銘柄リスト操作用です。

```bash
uv run python .claude/skills/watchlist/scripts/manage_watchlist.py $ARGUMENTS
```

結果をそのまま表示してください。
