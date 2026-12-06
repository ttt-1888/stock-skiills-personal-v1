# Skill Catalog

現在の Claude Code Skills の一覧。各スキルの手順は `.claude/skills/<name>/SKILL.md` を参照。

---

## Overview

<!-- BEGIN AUTO-GENERATED OVERVIEW -->
| Skill | Description |
|:---|:---|
| investment-note | 投資メモの管理。投資テーゼ・懸念・学びなどをノートとして記録・参照・削除。 |
| market-research | 公開情報を使った投資候補探索・企業や商品の深掘り・過去調査との比較を行い、出典付きでローカル保存する。 |
| plan-execute | プランモード — ワークフローを設計・実行・レビューする。「プランモードで」と言われたときに起動。 |
| screen-stocks | 割安株スクリーニング。EquityQuery で銘柄リスト不要のスクリーニング。PER/PBR/配当利回り/ROE等で日本株・米国株・ASEAN株・香港株... |
| stock-portfolio | ポートフォリオ管理。保有銘柄の一覧表示・売買記録・構造分析。ストレステストの入力データ基盤。 |
| stock-report | 個別銘柄・ETFの詳細レポート。ティッカーシンボルを指定して財務分析レポートを生成する。個別株はバリュエーション・割安度判定・株主還元率を表示。ETFは経... |
| stress-test | ポートフォリオのストレステスト。保有銘柄リストを受け取り、ショック感応度・シナリオ分析・因果連鎖を通じてPFの弱点を特定する。 |
| watchlist | ウォッチリストの管理。銘柄の追加・削除・一覧表示。 |
<!-- END AUTO-GENERATED OVERVIEW -->

---

## 1. screen-stocks

割安株スクリーニング。EquityQuery 方式で銘柄リスト不要のスクリーニングを実行。

**Script**: `.claude/skills/screen-stocks/scripts/run_screen.py`

**Options**:
- `--region`: 対象地域 (japan, us, asean, sg, hk, kr, tw, cn, etc.)
- `--preset`: 戦略プリセット (alpha, value, high-dividend, growth, growth-value, deep-value, quality, pullback, long-term, shareholder-return, high-growth, small-cap-growth, contrarian, momentum)
- `--sector`: セクター絞り込み (e.g. Technology)
- `--top N`: 上位N件表示
- `--with-pullback`: 押し目分析を付加
- `--theme`: 対応プリセットに固定テーマを指定
- `--save-research`: 上位10件までを出典付きでリポジトリ外の研究DBへ保存

**Examples**:
```bash
uv run python .claude/skills/screen-stocks/scripts/run_screen.py --region japan --preset alpha --top 10
uv run python .claude/skills/screen-stocks/scripts/run_screen.py --region us --preset value --theme ai --top 10
uv run python .claude/skills/screen-stocks/scripts/run_screen.py --region japan --preset growth --top 10
uv run python .claude/skills/screen-stocks/scripts/run_screen.py --region japan --preset long-term --top 10
uv run python .claude/skills/screen-stocks/scripts/run_screen.py --region japan --preset momentum --top 10
uv run python .claude/skills/screen-stocks/scripts/run_screen.py --region japan --preset contrarian --top 10
```

**Output**: Markdown テーブル (銘柄/名前/スコア/PER/PBR/配当利回り/ROE)。contrarian プリセット (KIK-504) は3軸スコア（テクニカル/バリュエーション/ファンダ乖離）付き、momentum プリセット (KIK-506) はモメンタム4軸スコア（RSI/MACD/ROC/出来高）付き。

**Core Dependencies**: `src/core/screening/screener.py`, `indicators.py`, `filters.py`, `query_builder.py`, `alpha.py`, `technicals.py`, `contrarian.py`, `contrarian_screener.py`, `momentum.py`, `momentum_screener.py`

---

## 2. stock-report

個別銘柄の詳細バリュエーションレポート。

**Script**: `.claude/skills/stock-report/scripts/generate_report.py`

**Input**: ティッカーシンボル (e.g. 7203.T, AAPL)

**Examples**:
```bash
uv run python .claude/skills/stock-report/scripts/generate_report.py 7203.T
uv run python .claude/skills/stock-report/scripts/generate_report.py AAPL
```

**Output**: Markdown レポート (基本情報/バリュエーション/割安度判定/逆張りシグナル/株主還元率/3年還元推移/バリュートラップ判定)

**保存**: Yahoo Finance の出典・取得日時と数値データを、ユーザーのローカル研究DBに自動保存。

**Core Dependencies**: `src/core/screening/indicators.py`, `src/core/value_trap.py`, `src/core/screening/contrarian.py`, `src/data/yahoo_client.py`

---

## 3. market-research

公開情報による候補探索・個別深掘り・過去レポートとの比較。事実・見解・未確認事項を分け、主張ごとに出典を付け、Pythonで構造・出典参照・数値差分を検証します。

**Skill**: `.claude/skills/market-research/SKILL.md`

**Python**: `src/data/research/`, `src/output/research_formatter.py`, `scripts/research_cli.py`

**NISA照合**: IMAJの成長投資枠対象商品一覧と、JPXの対象銘柄一覧を取得して照合します。個別株の一覧照合や証券会社での取扱いが確認できない場合は未確認とし、対象外とは断定しません。

**保存先**: `%LOCALAPPDATA%/stock-skills-personal/research/`（Windows）、XDGデータ領域（macOS/Linux）。SQLite、Markdown、NISA確認、ウォッチ状態、比較履歴を保存します。GitHub同期はありません。

---

## 4. watchlist

ウォッチリストの CRUD 管理。

調査レポートに紐づく商品ID・状態履歴は `/market-research` で管理します。このスキルは従来の単純な銘柄リスト用です。

**Script**: `.claude/skills/watchlist/scripts/manage_watchlist.py`

**Subcommands**:
- `list [--name NAME]`: 一覧表示
- `add --name NAME --symbols SYM1,SYM2`: 銘柄追加
- `remove --name NAME --symbols SYM1`: 銘柄削除

**Examples**:
```bash
uv run python .claude/skills/watchlist/scripts/manage_watchlist.py list
uv run python .claude/skills/watchlist/scripts/manage_watchlist.py add --name "注目" --symbols "7203.T,AAPL"
uv run python .claude/skills/watchlist/scripts/manage_watchlist.py remove --name "注目" --symbols "7203.T"
```

**Output**: Markdown リスト

**Core Dependencies**: なし (直接 JSON ファイルを読み書き)

---

## 5. stress-test

実際の保有銘柄・比率はユーザー自身が `scripts/local_portfolio.py stress-test` で扱い、結果をチャットに貼らない。以下は公開・テストデータ用。

ポートフォリオのストレステスト。8つの定義済みシナリオ + カスタムシナリオ。

**Script**: `.claude/skills/stress-test/scripts/run_stress_test.py`

**Options**:
- `--portfolio`: 銘柄リスト (カンマ区切り、必須)
- `--scenario`: シナリオ指定 (トリプル安, ドル高円安, etc.)

**Examples**:
```bash
uv run python .claude/skills/stress-test/scripts/run_stress_test.py --portfolio 7203.T,AAPL,D05.SI
uv run python .claude/skills/stress-test/scripts/run_stress_test.py --portfolio 7203.T,AAPL --scenario テック暴落
```

**Output**: Markdown レポート (相関行列/ショック感応度/シナリオ分析/因果連鎖/推奨アクション)。実行結果は `data/history/stress_test/` に自動保存 (KIK-428)。

**Scenarios**: トリプル安、ドル高円安、米国リセッション、日銀利上げ、米中対立、インフレ再燃、テック暴落、円高ドル安

**Auto-Save** (KIK-428): 実行完了時に `data/history/stress_test/{date}_{scenario}.json` へ自動保存。

**Core Dependencies**: `src/core/risk/correlation.py`, `shock_sensitivity.py`, `scenario_analysis.py`, `scenario_definitions.py`, `recommender.py`, `src/data/history_store.py`

---

## 6. stock-portfolio

**個人データ保護**: 実際の保有・売買・損益・投資メモはAI/Skillで扱わず、ユーザー自身が `scripts/local_portfolio.py` を実行し、結果をチャットに貼らない。価格取得時は公開銘柄コードがYahoo Financeに送られる。以下のSkill例は隔離したテスト環境とテスト専用CSV・履歴でのみ実行する。デフォルトのCSVや履歴に実データがある環境では実行しない。

ポートフォリオ管理。13のサブコマンドで保有管理・分析・シミュレーションを実行。

**Script**: `.claude/skills/stock-portfolio/scripts/run_portfolio.py`

**Subcommands**:

| Command | Description |
|:---|:---|
| `list` | 保有銘柄一覧 (CSV 表示) |
| `snapshot` | 現在価格・損益・通貨換算のスナップショット |
| `buy` | 購入記録追加 |
| `sell` | 売却記録 |
| `analyze` | 構造分析 (セクター/地域/通貨 HHI) |
| `health` | ヘルスチェック (3段階アラート+クロス検出+バリュートラップ+還元安定度) |
| `forecast` | 推定利回り (3シナリオ)。結果は自動保存 (KIK-428) |
| `rebalance` | リバランス提案 |
| `simulate` | 複利シミュレーション |
| `what-if` | What-If シミュレーション (銘柄追加の影響) |
| `backtest` | 過去のスクリーニング結果からリターン検証 |
| `adjust` | ポートフォリオ調整アドバイザー (17ルール診断→アクション提案, KIK-496) |

**Examples**:
```bash
uv run python .claude/skills/stock-portfolio/scripts/run_portfolio.py --csv TEST_PORTFOLIO.csv snapshot
uv run python .claude/skills/stock-portfolio/scripts/run_portfolio.py --csv TEST_PORTFOLIO.csv buy --symbol 7203.T --shares 100 --price 2850 --currency JPY
uv run python .claude/skills/stock-portfolio/scripts/run_portfolio.py --csv TEST_PORTFOLIO.csv sell --symbol AAPL --shares 5
uv run python .claude/skills/stock-portfolio/scripts/run_portfolio.py --csv TEST_PORTFOLIO.csv health
uv run python .claude/skills/stock-portfolio/scripts/run_portfolio.py --csv TEST_PORTFOLIO.csv simulate --years 5 --monthly-add 50000 --target 15000000
uv run python .claude/skills/stock-portfolio/scripts/run_portfolio.py --csv TEST_PORTFOLIO.csv what-if --add "7203.T:100:2850,AAPL:10:250"
uv run python .claude/skills/stock-portfolio/scripts/run_portfolio.py --csv TEST_PORTFOLIO.csv backtest --preset alpha --region jp --days 90
uv run python .claude/skills/stock-portfolio/scripts/run_portfolio.py --csv TEST_PORTFOLIO.csv adjust
uv run python .claude/skills/stock-portfolio/scripts/run_portfolio.py --csv TEST_PORTFOLIO.csv adjust --full
```

**Auto-Save** (KIK-428): forecast サブコマンド実行完了時に `data/history/forecast/{date}_forecast.json` へ自動保存。

**Core Dependencies**: `src/core/portfolio/portfolio_manager.py`, `concentration.py`, `rebalancer.py`, `simulator.py`, `backtest.py`, `portfolio_simulation.py`, `adjustment_advisor.py`, `market_regime.py`, `src/core/health_check.py`, `return_estimate.py`, `value_trap.py`, `src/data/history_store.py`

---

## 7. investment-note

投資メモの管理。ローカル JSON に保存。実際の投資メモはAI/Skillで操作せずユーザー自身がローカル操作する。

**Script**: `.claude/skills/investment-note/scripts/manage_note.py`

**Subcommands**:
- `save --symbol SYM --type TYPE --content TEXT [--source SRC]`
- `list [--symbol SYM] [--type TYPE]`
- `delete --id NOTE_ID`

**Note Types**: thesis, observation, concern, review, target, lesson

**Examples**:
```bash
uv run python .claude/skills/investment-note/scripts/manage_note.py save --symbol 7203.T --type thesis --content "EV普及で部品需要増"
uv run python .claude/skills/investment-note/scripts/manage_note.py list --symbol 7203.T
uv run python .claude/skills/investment-note/scripts/manage_note.py list --type lesson
uv run python .claude/skills/investment-note/scripts/manage_note.py delete --id abc123
```

**Output**: Markdown テーブル (日付/銘柄/タイプ/内容)

**Core Dependencies**: `src/data/note_manager.py`

---

## 終了した機能

旧Grok連携、Xセンチメント、トレンド銘柄やテーマの自動発見、知識グラフ検索・自動コンテキスト注入は終了しました。公開市場リサーチとローカル履歴検索は `/market-research` で再構成されています。
