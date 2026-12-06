# アーキテクチャ

Yahoo Finance の市場データを利用する株式スクリーニング・個別レポート、出典付きの公開市場リサーチ、ローカルなポートフォリオ分析を提供します。

```mermaid
flowchart TD
  U[ユーザー] --> S[Skills / ローカル CLI]
  S --> C[Core: screening / portfolio / risk / health]
  C --> Y[Data: yahoo_client]
  C --> H[Data: ローカル JSON 履歴]
  S --> R[Data: research SQLite / Markdown]
  S --> W[Web: 公式資料・公開情報]
  W --> R
  C --> O[Output: フォーマッター]
  Y --> F[Yahoo Finance]
```

## レイヤー

- **Skills / CLI**: `.claude/skills/` の各スクリプトが入力・出力を担当します。実際の保有・取引・損益には `scripts/local_portfolio.py` をユーザー自身のターミナルで使用します。
- **Core**: スクリーニング、財務指標、ポートフォリオ分析、ヘルスチェック、リスク計算を担当します。
- **Data**: `src/data/yahoo_client/` が Yahoo Finance アクセスを集約し、従来の `src/data/history/` は既存履歴をローカル JSON に保存します。新しい公開調査・出典・ウォッチ状態・比較履歴は `%LOCALAPPDATA%/stock-skills-personal/research/`（macOS/LinuxはXDGデータ領域）にSQLiteとMarkdownで保存します。投資メモは別管理です。
- **Output / Config**: フォーマッターが結果を整形し、プリセット・地域などは `config/` に定義します。

## 廃止機能と履歴

旧Grok連携、Xセンチメント、トレンド銘柄・テーマの自動発見、Neo4j/TEI の知識グラフ検索・自動コンテキスト注入は終了しました。出典付き公開調査は `/market-research` で実行し、履歴はローカル検索します。旧 `data/history/` は移行・削除しません。

## 個人データ保護

実際の保有銘柄・取引・損益・投資メモは AI/Skill で操作せず、ユーザー自身が直接ローカルで扱い、出力をチャットに貼らないでください。`snapshot` と `stress-test` は価格・財務情報取得のため公開銘柄コードを Yahoo Finance に送信します。
