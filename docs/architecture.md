# アーキテクチャ

Yahoo Finance の市場データを利用する株式スクリーニング・個別レポートと、ローカルな履歴・ポートフォリオ分析を提供します。

```mermaid
flowchart TD
  U[ユーザー] --> S[Skills / ローカル CLI]
  S --> C[Core: screening / portfolio / risk / health]
  C --> Y[Data: yahoo_client]
  C --> H[Data: ローカル JSON 履歴]
  C --> O[Output: フォーマッター]
  Y --> F[Yahoo Finance]
```

## レイヤー

- **Skills / CLI**: `.claude/skills/` の各スクリプトが入力・出力を担当します。実際の保有・取引・損益には `scripts/local_portfolio.py` をユーザー自身のターミナルで使用します。
- **Core**: スクリーニング、財務指標、ポートフォリオ分析、ヘルスチェック、リスク計算を担当します。
- **Data**: `src/data/yahoo_client/` が Yahoo Finance アクセスを集約し、`src/data/history/` は実行履歴をローカル JSON に保存します。ウォッチリストと投資メモもローカルに保存します。
- **Output / Config**: フォーマッターが結果を整形し、プリセット・地域などは `config/` に定義します。

## 廃止機能と履歴

Grok を使った深掘りリサーチ・Xセンチメント、トレンド銘柄・テーマの自動発見、Neo4j/TEI の知識グラフ検索・自動コンテキスト注入は終了しました。スクリーニングやレポートの履歴保存は継続しますが、履歴のグラフ連携・横断自然言語検索は利用できません。過去のローカル履歴は別途保存されたままです。

## 個人データ保護

実際の保有銘柄・取引・損益・投資メモは AI/Skill で操作せず、ユーザー自身が直接ローカルで扱い、出力をチャットに貼らないでください。`snapshot` と `stress-test` は価格・財務情報取得のため公開銘柄コードを Yahoo Finance に送信します。
