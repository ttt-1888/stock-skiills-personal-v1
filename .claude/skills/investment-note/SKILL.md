---
name: investment-note
description: 投資メモの管理。投資テーゼ・懸念・学びなどをノートとして記録・参照・削除。
argument-hint: "[save|list|delete] [--symbol SYMBOL] [--category CATEGORY] [--type TYPE] [--content TEXT] [--id NOTE_ID]"
---

# 投資メモ管理スキル

実際の投資メモや個人的な記録はAIチャットに入力せず、このSkillから読み書きしないでください。実データを扱う場合はユーザー自身が直接ターミナルで `manage_note.py` を実行するよう案内し、結果をチャットへ貼らないよう伝えてください。保存先はWindowsでは `%LOCALAPPDATA%\stock-skills-personal\notes`、macOS/Linuxではユーザーのローカルデータ領域です。

## ユーザー自身が実行するコマンド

```bash
uv run python .claude/skills/investment-note/scripts/manage_note.py $ARGUMENTS
```

## コマンド一覧

### save -- メモ保存

```bash
# 銘柄メモ（従来通り）
uv run python .../manage_note.py save --symbol 7203.T --type thesis --content "EV普及で部品需要増"

# PF全体メモ（KIK-429: symbolオプション化）
uv run python .../manage_note.py save --category portfolio --type review --content "セクター偏重を改善"

# 市況メモ
uv run python .../manage_note.py save --category market --type observation --content "日銀利上げ観測"
```

`--symbol` と `--category` のいずれかは必須（`journal` タイプを除く）。`--symbol` 指定時はカテゴリは自動で `stock`。

```bash
# 投資日記 / フリーメモ（KIK-473: symbol/category 不要）
uv run python .../manage_note.py save --type journal --content "NVDAが急騰。AI需要の強さを感じた"
```

### list -- メモ一覧

```bash
uv run python .../manage_note.py list [--symbol 7203.T] [--type concern] [--category portfolio]
```

### delete -- メモ削除

```bash
uv run python .../manage_note.py delete --id note_2025-02-17_7203_T_abc12345
```

## ノートタイプ

| タイプ | 意味 | 使い方例 |
|:---|:---|:---|
| thesis | 投資テーゼ | 「EV普及で部品需要増」 |
| observation | 気づき | 「3回連続スクリーニング上位」 |
| concern | 懸念 | 「中国市場の減速リスク」 |
| review | 振り返り | 「3ヶ月保有、テーゼ通り推移」 |
| target | 目標・出口 | 「PER 15 で利確」 |
| lesson | 学び | 「バリュートラップだった」 |
| journal | 投資日記・フリーメモ | 「NVDAが急騰。AI需要を感じた」（KIK-473: symbol/category不要、ローカル保存） |

## カテゴリ (KIK-429)

| カテゴリ | 意味 | 使い方 |
|:---|:---|:---|
| stock | 個別銘柄メモ | `--symbol` 指定時に自動設定 |
| portfolio | PF全体メモ | `--category portfolio`（PF振り返り、リバランス理由等） |
| market | 市況メモ | `--category market`（マクロ動向、金利等） |
| general | 汎用メモ | `--category general`（未分類、デフォルト） |

## 自然言語ルーティング

自然言語→スキル判定は [.claude/rules/intent-routing.md](../../rules/intent-routing.md) を参照。
