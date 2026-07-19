# 第3章: JAXA Earth API MCPプロンプト

このプロンプトは、JAXA Earth APIの読み取り専用リモートMCPがChatGPTへ接続され、実機検証に合格した環境だけで使用します。

```text
JAXA Earth APIの読み取り専用ツールを使います。
目的は2021年8月の日本域NDVIを取得して可視化することです。

実行前に、候補Collection、Band、期間、bbox、出力解像度を表で示し、
私の確認を待ってください。存在しないIDを推測せず、最初に
search_collections_idで確認してください。

実行後は、使用条件、取得件数、欠損の有無、成果物、
ライセンス確認先をまとめてください。
```
