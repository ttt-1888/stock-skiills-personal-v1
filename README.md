# stock-skills

割安株スクリーニングシステム。Yahoo Finance API（yfinance）を使って60+地域から割安銘柄をスクリーニングする。[Claude Code](https://claude.ai/code) Skills として動作し、自然言語で話しかけるだけで適切な機能が実行される。

## セットアップ

```bash
uv sync
```

Python 3.10+ と uv が必要です。依存関係は `pyproject.toml` で管理し、`uv.lock` で固定します。

## 個人ポートフォリオをローカルで操作する

実際の保有銘柄・売買・損益を扱うときは、AIチャットやSkill経由でコマンドを実行せず、自分のターミナルで実行してください。結果や個人情報をチャットに貼らないでください。

```powershell
uv run python scripts/local_portfolio.py list
uv run python scripts/local_portfolio.py snapshot
uv run python scripts/local_portfolio.py buy --symbol 7203.T --shares 100 --price 2850
uv run python scripts/local_portfolio.py sell --symbol AAPL --shares 5 --price 180
uv run python scripts/local_portfolio.py stress-test --symbols 7203.T,AAPL --weights 0.6,0.4
```

購入・売却は既定でプレビューのみです。内容を確認して記録する場合だけ `--confirm` を付けて再実行してください。履歴はローカル保存されます。`snapshot` と `stress-test` は価格・財務情報取得のため公開銘柄コードをYahoo Financeへ送ります。CLIの出力には保有株数・損益などの個人情報が含まれます。

保存先はWindowsでは `%LOCALAPPDATA%\stock-skills-personal\`、macOS/Linuxでは `$XDG_DATA_HOME/stock-skills-personal/`（未設定時は `~/.local/share/stock-skills-personal/`）です。旧リポジトリ内データは自動移行しません。PF・履歴・メモのバックアップと復元:

```powershell
uv run python scripts/local_portfolio.py backup
uv run python scripts/local_portfolio.py restore --backup <バックアップZIP> --confirm
```

バックアップZIPは暗号化されません。同じOSユーザーで実行する他アプリから技術的に隔離されるわけではないため、実データや出力をAIチャットに貼らないでください。

### 証明書ストアのセキュリティ更新

Python の `requests` などが使う CA 証明書バンドルは `certifi` です。更新をロックファイルで管理できるよう、`certifi` は直接依存として登録しています。証明書関連の緊急更新時は次を実行してください。

```bash
uv lock --upgrade-package certifi
uv sync
```

`pip` を使う環境では、pip 自体と certifi も更新します。uv で作成した Windows 環境の場合:

```powershell
uv pip install --python .venv\Scripts\python.exe --upgrade pip certifi
```

macOS/Linux の場合は `--python .venv/bin/python` を指定します。pip で直接管理している環境では `python -m pip install --upgrade pip certifi` を使ってください。uv 管理の環境では、プロジェクト依存の更新と同期を優先してください。

### 終了した機能

Grok を使った深掘りリサーチ・Xセンチメント、トレンド銘柄・テーマの自動検出、Neo4j/TEI の知識グラフ検索と自動コンテキスト注入は終了しました。これらのサービスの設定は不要です。Yahoo Finance を使うスクリーニングとレポートは引き続き利用できます。

スクリーニング・レポート等の実行履歴は `data/history/` にローカル JSON として保存されます。ローカルファイルの保存は、自然言語による履歴横断検索や自動注入を意味しません。取引履歴・メモなどの個人データはユーザー自身が直接ローカルで扱い、チャットに貼らないでください。

## スキル一覧

### `/screen-stocks` — 割安株スクリーニング

EquityQuery で日本株・米国株・ASEAN株等から銘柄を検索。複数のプリセットと60+地域に対応。

```bash
# 基本
/screen-stocks japan value        # 日本株バリュー
/screen-stocks us high-dividend   # 米国高配当
/screen-stocks asean growth-value # ASEAN成長割安

# 主なプリセット
# value / high-dividend / growth / growth-value / deep-value / quality / pullback / alpha
# long-term / shareholder-return / high-growth / small-cap-growth / contrarian / momentum

# テーマ指定
/screen-stocks us value --theme ai                    # AI関連の割安株
/screen-stocks japan growth-value --theme ev          # EV関連の成長割安株

# 逆張り・モメンタム
/screen-stocks japan contrarian    # 売られすぎ銘柄（3軸スコア）
/screen-stocks us momentum         # 急騰銘柄（モメンタム4軸）

# オプション
/screen-stocks japan value --sector Technology  # セクター指定
/screen-stocks japan value --with-pullback      # 押し目フィルタ追加
```

### `/stock-report` — 個別銘柄レポート

ティッカーシンボルを指定して財務分析レポートを生成。バリュエーション・割安度判定・**株主還元率**（配当+自社株買い）・バリュートラップ判定を表示。

```bash
/stock-report 7203.T    # トヨタ
/stock-report AAPL      # Apple
```

**出力項目:**
- セクター・業種
- バリュエーション（PER/PBR/配当利回り/ROE/利益成長率）
- 割安度判定（0-100点スコア）
- **株主還元**（配当利回り + 自社株買い利回り = 総株主還元率）

### `/watchlist` — ウォッチリスト管理

銘柄の追加・削除・一覧表示。

```bash
/watchlist list
/watchlist add my-list 7203.T AAPL
/watchlist list --name my-list
```

### `/stress-test` — ストレステスト（公開情報・テストデータのみ）

公開銘柄やテストデータのショック感応度・シナリオ分析・相関分析・VaR・推奨アクション。8つの事前定義シナリオ（トリプル安、テック暴落、円高ドル安等）。

```bash
/stress-test 7203.T,AAPL,D05.SI
/stress-test 7203.T,9984.T --scenario トリプル安
```

### ポートフォリオ管理

実際の保有・売買・損益については冒頭の `scripts/local_portfolio.py` をユーザー自身のターミナルで実行してください。AI/Skill には実データを渡さず、結果をチャットに貼らないでください。

### 投資メモ

投資メモはローカル JSON に保存されます。実際の投資メモは個人情報として扱い、AI/Skill で操作せず、ユーザー自身のターミナルで操作してください。

```powershell
uv run python .claude/skills/investment-note/scripts/manage_note.py --help
```

## アーキテクチャ

Skills → Core（screening / portfolio / risk / health）→ Data（Yahoo Finance・ローカル履歴/メモ）→ Output（フォーマッター）。Yahoo Finance へのアクセスは `src/data/yahoo_client.py` を経由します。詳細は [docs/architecture.md](docs/architecture.md) と [docs/skill-catalog.md](docs/skill-catalog.md) を参照。

## テスト

```bash
uv run python -m pytest tests/ -q       # 全テスト
uv run python -m pytest tests/core/ -v  # コアモジュール
```

## 免責事項

本ソフトウェアは投資判断の参考情報を提供するものであり、**投資成果を保証するものではありません**。本ソフトウェアの出力に基づく投資判断はすべて利用者自身の責任で行ってください。開発者は、本ソフトウェアの利用により生じたいかなる損害についても責任を負いません。

## ライセンス

本ソフトウェアはライセンスフリーです。誰でも自由に利用・改変・再配布できます。
