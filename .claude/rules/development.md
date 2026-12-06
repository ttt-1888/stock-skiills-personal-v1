# 開発ルール

## 言語・依存

- Python 3.10+。依存関係は `pyproject.toml`、固定バージョンは `uv.lock` で管理する
- セットアップ: `uv sync`。依存追加は `uv add <package>`、開発依存は `uv add --dev <package>`
- 主要依存: yfinance, pyyaml, numpy, pandas, requests, openpyxl。テストに pytest を使用

## コーディング規約

- データ取得は必ず `src/data/yahoo_client.py` 経由（直接 yfinance を呼ばない）
- 新しい市場を追加する場合は `src/markets/base.py` の `Market` を継承
- スクリプト層ではオプションモジュールが利用できない場合も適切に処理する。共通の履歴保存可用性は `scripts/common.py` の `HAS_HISTORY_STORE` を参照。
- yahoo_client はモジュール関数（クラスではない）。`from src.data import yahoo_client` → `yahoo_client.get_stock_info(symbol)`
- 配当利回りの正規化: `_normalize_ratio()` が値 > 1 の場合 100 で割って比率に変換
- フィールド名のエイリアス: indicators.py は yfinance 生キー（`trailingPE`, `priceToBook`）と正規化済みキー（`per`, `pbr`）の両方を対応
- `src/core/` はサブフォルダ構成（screening/, portfolio/, risk/, health/）。新モジュールは適切なサブフォルダに配置。import は直接パス（`src.core.screening.screener` 等）を使用
- データモデル定義: `stock_info` / `stock_detail` dict のスキーマ（全フィールド名・型・yfinance マッピング）は `docs/data-models.md` を参照 (KIK-524)

## テスト

- `uv run python -m pytest tests/ -q` で全テスト実行（約2174テスト、~20秒）
- `tests/conftest.py` に共通フィクスチャ: `stock_info_data`, `stock_detail_data`, `price_history_df`, `mock_yahoo_client`
- `tests/fixtures/` に JSON/CSV テストデータ（Toyota 7203.T ベース）
- `mock_yahoo_client` は monkeypatch で yahoo_client モジュール関数をモック
- テストファイルは `tests/core/`, `tests/data/`, `tests/output/` に機能別に配置

## Git ワークフロー

開発フロー（Worktree作成→設計→実装→テスト→レビュー→結合試験→マージ）は [workflow.md](workflow.md) を参照。

- ブランチ名: `feature/kik-{NNN}-{short-desc}`
- ワークツリー: `~/stock-skills-kik{NNN}`

## ファイル構成ガイドライン (KIK-572)

### サイズ上限
- プロダクションコード: 400行以下推奨、500行で分割検討
- テスト: 600行以下推奨
- スクリプト: 300行以下推奨

### 新モジュール配置
- ドメインロジック → src/core/{screening,portfolio,risk,health}/
- データ取得/保存 → src/data/{yahoo_client,history,context,research}/
- 出力整形 → src/output/
- 汎用ユーティリティ → src/core/common.py
- テスト → tests/{core,data,output}/ （src/ と1:1対応）

### 分割基準
- 1ファイルに3つ以上の独立した責務 → 分割
- 500行超 → 分割を検討
- 2つ以上のスキルから参照される共通ロジック → src/core/ に昇格

### 後方互換パターン（shim）
- 分割時は旧パスに sys.modules リダイレクトの shim を残す
- shim には DeprecationWarning を追加（KIK-572）
- 新コードは直接パスを使用

## ドキュメント自動生成 (KIK-525)

`scripts/generate_docs.py` で以下のドキュメントをソースコードから自動生成:

| ターゲット | 対象ファイル | 内容 |
|:---|:---|:---|
| `api-reference` | `docs/api-reference.md` | AST 解析で public 関数・クラスのシグネチャ+docstring を抽出 |
| `architecture` | `CLAUDE.md` | マーカー間のレイヤー概要を src/ スキャンで再生成 |
| `test-count` | `.claude/rules/development.md` | `pytest --co -q` でテスト数を更新 |
| `skill-catalog` | `docs/skill-catalog.md` | SKILL.md frontmatter から概要テーブルを再生成 |
| `data-models-verify` | `docs/data-models.md` | fixture との整合性検証（手動維持、不一致で警告） |

```bash
uv run python scripts/generate_docs.py all           # 全ターゲット実行
uv run python scripts/generate_docs.py check --quiet  # 陳腐化チェック（hook 用）
```

**自動化レイヤー:**

1. **PostToolUse hook**: `.py` ファイル編集時に `check --quiet` で陳腐化を検出・報告
2. **pre-commit hooks**: `.pre-commit-config.yaml` — Gitleaks + detect-secrets でステージ内容の秘密情報を検査し、既存検出は `.secrets.baseline` で管理。Gitleaks 8.30.1 CLIをインストールし（Windows: `winget install --id Gitleaks.Gitleaks --version 8.30.1`）、`uv sync --dev` 後に `uv run pre-commit install` で有効化。既存検出を再スキャンする場合は `uv run detect-secrets scan --baseline .secrets.baseline`、baselineの監査は `uv run detect-secrets audit .secrets.baseline`。ローカルの `scripts/hooks/pre-commit-docs` は src/ 変更時に `generate_docs.py all` を実行し、`data-models-verify` 不一致をブロック

**手動更新が必要なドキュメント:** `intent-routing.md`、各 `SKILL.md`、`rules/portfolio.md`、`rules/screening.md`

**KIK アノテーション:** `config/module_annotations.yaml` にモジュール→KIK issue のマッピングを管理。CLAUDE.md Architecture に自動付与

## ドキュメント構成 (KIK-412)

- `docs/architecture.md` — システムアーキテクチャ（3層構成、Mermaid図、設計原則、モジュール一覧）
- `docs/skill-catalog.md` — 8スキルのカタログ（概要、コマンド例、Core依存、出力形式）
- `docs/data-models.md` — stock_info / stock_detail dict スキーマ定義（全フィールド名・型・yfinanceマッピング・正規化ルール）(KIK-524)
- `docs/api-reference.md` — src/ の public API リファレンス（生成後に廃止機能の記述を確認）
- `docs/patterns.md` — 頻出開発タスクのパターンガイド（新プリセット・PFサブコマンド・ヘルスチェック指標）(KIK-527)

新しいスキルを追加した場合は対応するドキュメントも更新すること。

## gitignore 対象

- `data/cache/` — 銘柄ごと JSON キャッシュ（TTL 24時間）
- `data/watchlists/` — 旧単純ウォッチリストのローカルデータ（未移行・未削除）
- `data/screening_results/` — スクリーニング結果
- `data/notes/` — 投資メモデータ
- ポートフォリオデータ: `.claude/skills/stock-portfolio/data/portfolio.csv`
