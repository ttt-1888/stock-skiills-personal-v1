# Intent Routing: 自然言語インターフェース

ユーザーの意図を優先し、利用可能な機能を選択する。対象が曖昧なら確認し、使用できない機能は利用できるように装わない。

## 個人データ保護（最優先）

実際の保有銘柄・売買・損益・投資メモを扱う操作を AI/Skill から実行しない。ユーザー自身のターミナルで `uv run python scripts/local_portfolio.py ...` を実行するよう案内し、結果をチャットに貼らないよう伝える。`snapshot` と `stress-test` は価格・財務情報取得のため公開銘柄コードを Yahoo Finance に送る。購入・売却は `--confirm` がなければプレビューのみ。投資メモもユーザーがローカルで操作する。

## 機能選択

| 意図・例 | 動作 |
|:---|:---|
| 「この業界で有望な会社は」「候補を深掘り」「前回の調査から変わった点は」 | `/market-research`。Web検索と公式資料で調査し、出典付きでローカル保存 |
| 「いい日本株」「米国高配当株」「押し目」「成長株」 | `/screen-stocks`、地域と value / high-dividend / pullback / growth 等を選択 |
| 「AI関連で割安株」「防衛関連株」 | 対応プリセットに固定テーマ `--theme ai` / `--theme defense` を指定。alpha / pullback はテーマ非対応 |
| 「トヨタってどう？」「AAPLのPER」「ETFの経費率」 | `/stock-report`（Yahoo Finance の定量レポート。公開研究DBへ自動保存） |
| 調査候補をウォッチに追加・状態変更 | `/market-research`。商品IDを確認し、ユーザーの明示確認後に操作 |
| 従来の単純な銘柄リストを操作 | `/watchlist` |
| 「暴落したら？」 | 公開・テストデータなら `/stress-test`、実際の保有・比率ならローカル CLI を案内 |
| 「PF見せて」「買った」「損益は？」 | ローカル CLI を案内。AIは実データを取得しない |
| 「投資メモ」「テーゼを記録」 | 実際のメモはユーザーによるローカル操作を案内 |
| 「プランモードで」 | `/plan-execute`。個人データ保護は常に優先 |

## スクリーニングの意図

地域の指定がなければ日本を基準とし、日本/米国/ASEAN/シンガポール/香港/韓国/台湾は `japan`/`us`/`asean`/`sg`/`hk`/`kr`/`tw` に対応する。指定が曖昧なら確認する。

| 表現 | プリセット |
|:---|:---|
| 割安・バリュー | value |
| 高配当 | high-dividend |
| 成長、成長＋割安 | growth、growth-value |
| 超割安、高品質 | deep-value、quality |
| 押し目、有望株 | pullback、alpha |
| 長期、株主還元 | long-term、shareholder-return |
| 赤字成長株、小型成長株 | high-growth、small-cap-growth |
| 逆張り、急騰 | contrarian、momentum |

固定テーマは `ai`, `ev`, `cloud-saas`, `cybersecurity`, `biotech`, `renewable-energy`, `defense`, `fintech`, `healthcare` から選ぶ。自動トレンド発見ではない。

## 終了した機能

旧Grok連携、Xセンチメント、話題銘柄・トレンドテーマ自動発見、知識グラフ検索、自動コンテキスト注入は終了した。公開情報を使う出典付き調査は `/market-research` で再構成され、SQLite/Markdownにローカル保存される。履歴の自動注入やクラウド同期はしない。公開銘柄について財務数値が必要なら `/stock-report` を案内できるが、ニュース・定性リサーチの代替と誤認させない。

## 連携

直前の公開銘柄やスクリーニング結果を文脈として使うことはできる。たとえば公開スクリーニング結果の1位の詳細には `/stock-report` を使用する。個人データは会話や複合ワークフローに引き継がない。
