---
name: market-research
description: 公開情報を使った投資候補探索・企業や商品の深掘り・過去調査との比較を行い、出典付きでローカル保存する。
argument-hint: "自然言語で業界・企業・商品・前回調査の意図を伝える"
allowed-tools: WebSearch, WebFetch, Bash(uv run python *)
---

# 公開市場リサーチ

自然言語の依頼から、候補探索、個別調査、過去調査との比較を判断する。スラッシュコマンドや調査パラメータをユーザーに要求しない。対象は国内外上場株式、NISA成長投資枠対象ETF・REIT・投資信託に限る。

## 共通ルール

- 実際の保有・売買・損益・投資メモを取得・分析・保存しない。公開情報だけを使い、ユーザーの個人データを調査記録に含めない。
- 調査結果は `%LOCALAPPDATA%\stock-skills-personal\research\`（macOS/Linux: `$XDG_DATA_HOME/stock-skills-personal/research/`）のSQLiteとMarkdownに保存する。リポジトリには調査記録を書かない。旧 `data/history/` は移行・削除しない。
- 事実、分析・見解、未確認事項を分ける。事実は主張ごとに出典IDを付け、出典には資料名、URL、公開日（不明なら省略）、確認日を含める。一次情報（公式IR、決算資料、公的機関、取引所）を優先する。
- Claudeの解釈とPythonの構造検証を混同しない。Pythonは出典URL・必須項目・計算・保存を検査するが、引用文と出典本文の意味的一致までは保証しない。
- NISA制度上の適格性と証券会社での取扱いを区別する。公式一覧で確認できない場合は未確認とし、対象外と断定しない。監理・整理銘柄等の例外も公式情報で確認する。
- Web検索や資料取得ができない場合は失敗を明示し、推測で補完しない。

## 候補を探す

1. 数値条件のある株式探索は既存スクリーナーを使う。例:
   `uv run python .claude/skills/screen-stocks/scripts/run_screen.py --region japan --preset value --top 10 --save-research`
   このオプションは上位10件までを出典付きでローカル保存する。通常のスクリーニング依頼は `/screen-stocks` に任せる。
2. 業界・企業・ETF・REIT・投資信託の発見はWeb検索を使い、公式資料と独立した情報源で裏取りする。直近情報を求められた場合は主に直近3か月を対象にし、依頼されていないトレンド発見はしない。
3. 5〜10件を目安に候補をまとめる。条件に合う候補が少なければ件数を水増ししない。根拠不足・ID未確定は候補として明記するが、確定IDなしの商品をウォッチ登録や比較に進めない。条件が曖昧なら総合順位を作らない。
4. 各候補は取引所＋ティッカー、投信コード、ISIN等で識別し、商品名・業界/テーマ・選定根拠と出典IDを添える。投資信託は `official_id` を使う。NISA公式一覧をまとめて一度更新し、候補ごとにローカル照合する:
   `uv run python scripts/research_cli.py nisa-refresh`
   `uv run python scripts/research_cli.py nisa-check --type investment_trust --identifier <投信コード> --no-refresh`
   種別は `listed_stock` / `etf` / `reit` / `investment_trust`。一覧取得エラーはそのまま伝え、公式ページをWebで確認できてもPythonの照合結果とは区別する。
5. Pythonスクリーニングを使わない探索は、出典・候補を含むJSONをstdinで渡して記録する:
   `uv run python scripts/research_cli.py save-discovery --input -`
   ペイロードは `query`, `candidates`, `sources` を含む。各候補には `type`, `market`, `symbol`, `name`, `identity_status`, `nisa_status`, `source_ids` を含める。投資信託は `official_id` を使う。候補が0件なら `candidates: []` と具体的な `result_summary` を保存する。1回の探索に10件を超えて保存しない。

## 個別に深掘りする

1. 公開数値データは既存レポートを使う。実行すると数値レポートは自動的にユーザーのローカル研究DBへ保存される:
   `uv run python .claude/skills/stock-report/scripts/generate_report.py <ticker>`
2. 公式IR、決算資料、有価証券報告書、競合、業界構造、ビジネスモデル、資本配分、主要リスクをWebで調べる。情報不足は未確認とし、定量レポートを定性調査の代替と誤認させない。
3. `save-report --input -` に構造化JSONを渡してMarkdown化・検証・保存する。必須項目は `title`, `analysis_date` (YYYY-MM-DD), `product`, `claims`, `sources`。`product` は `type`, `name`, 識別情報を含む。各 `claim` は `id`, `text`, `type` (`fact` / `opinion` / `unverified`), `source_ids` を持つ。事実・見解には1つ以上の有効なsource ID、未確認事項には `reason` を付ける。`strengths`, `risks`, `competition`, `unknowns` は `claims` 内のID配列とし、出典のない主張を追加しない。数値があれば `numeric_data` に提供元・URL・取得日時・`values` を含める。
4. 重要項目が不足する場合も、未確認の理由を含む下書きレポートとして保存し、その制約をユーザーに伝える。

## ウォッチ・再調査・比較

- 「ウォッチに追加」など明示依頼があったときだけ変更する。候補IDが確定していることを確認し、`uv run python scripts/research_cli.py products --query <銘柄名>` で商品キーを得る。状態変更前に対象と状態を提示し、ユーザーが了承した後だけ `watch set --product-key <key> --status watching --confirm` を実行する。状態は `watching`, `paused`, `removed`。変更履歴は追記保存する。
- 再調査は明示依頼があったときだけ行う。対象指定のない全件再調査は、対象・件数を一覧で確認してから実施する。履歴は `uv run python scripts/research_cli.py history --query <検索語>` で探す。
- 複数商品の比較は保存済みレポートを確認し、`uv run python scripts/research_cli.py compare --query <比較条件> --product-keys <key1,key2>` を使う。Pythonは構造化数値の差分を保存し、事実内容の意味比較や説明は別途根拠を示す。
- 削除は必ず `delete-preview --record-id <id>` の結果を先に示す。ユーザーの明示確認後のみ `delete --record-id <id> --confirm` を実行する。
- バックアップ/復元はローカル操作に限る。ZIPは暗号化されないと警告する。復元は対象ファイルと上書きの可能性を説明し、明示確認後だけ `restore --input <zip> --confirm` を実行する。

このSkillは売買判断の結論、注文、実保有管理を行わない。NISA適格性が証券会社での取扱いを意味するとも断言しない。
