# 第2章: 衛星・航空画像の物体検知プロンプト

具体例は次のファイルへ分けています。

- `aircraft_detection_geotiff.md`: 飛行機の矩形検知と検出枠マスク。
- `water_segmentation_geotiff.md`: 水域の画素単位セグメンテーション。
- `georeferenced_mask_export.md`: 参照GeoTIFFの位置情報を保持する共通出力。

## 1回目: 正解ラベルを見せずに検出する

```text
添付した高解像度の衛星・航空RGB画像で、指定した対象物の候補を探してください。
これは学習用の予備検出です。最終判定は教師ラベルとPythonで検証します。

入力情報:
- 画像サイズ: <width> × <height> px
- 地上画素寸法（GSD）: <実値> m/px
- 対象クラス: <船舶、貯蔵タンク、建物など1種類>
- 座標は、画像全体を左上(0, 0)、右下(1000, 1000)とする。

制約:
- 画像で直接確認できる対象だけを候補にする。
- 不鮮明、画像外、遮蔽で判断できない対象を推測で追加しない。
- 1対象につき1つの軸平行バウンディングボックスを付ける。
- 箱は対象全体を含め、余白をできるだけ小さくする。
- 数値の信頼度を作らず、画像上の根拠と不確実な点を書く。
- 対象を確認できない場合は空配列を返す。

次のJSONをコードブロックで出力してください。
{
  "image_size": [<width>, <height>],
  "coordinate_system": "normalized_0_1000_xyxy",
  "target_class": "<対象クラス>",
  "detections": [
    {
      "id": "D01",
      "bbox": [xmin, ymin, xmax, ymax],
      "visual_evidence": "画像から直接確認した特徴",
      "uncertainty": "不確実な点。なければなし"
    }
  ]
}

JSONの後に、候補IDと矩形を重ねた確認用画像を作成してください。
画像へ描画できない環境では、JSONだけを返し、その制約を明記してください。
```

## 2回目: 回答を自己監査する

```text
直前の検出結果を、まだ教師ラベルを見ずに監査してください。

- bboxが0〜1000の範囲内で、xmin < xmax、ymin < ymaxか。
- 同じ対象へ重複した枠を付けていないか。
- 対象全体が枠に入り、余白が過大でないか。
- 影、道路標示、背景模様を対象と誤認していないか。
- 小さすぎて判断できない候補を断定していないか。

修正が必要なら、理由を示してJSON全体を出し直してください。
```

## Pythonへ渡す評価指示

```text
`predictions.json`と`ground_truth.json`のバウンディングボックスを比較する
Pythonコードを作成してください。

条件:
- predictionsの座標は0〜1000の正規化xyxy、ground truthは元画像のpixel xyxy。
- 画像width/heightを使って予測座標をpixelへ変換する。
- 全bboxについてxmin < xmax、ymin < ymax、画像範囲内を検証する。
- 教師枠と予測枠は、全体のIoU合計が最大になる1対1対応へ割り当てる。
- `IoU >= 0.5`をtrue positiveの条件として固定し、生のIoUも保存する。
- 結果を見てIoUしきい値を変更しない。
- true positive、false positive、false negative、precision、recallを出力する。
- 対応した各ペアのIoUをCSVへ保存する。
- 元画像へ教師枠を緑、予測枠を紫で描き、IDとIoUを表示する。

出力:
- `object_detection_comparison.png`
- `object_detection_matches.csv`
- `object_detection_metrics.json`

検出数が一致しても、枠の重なりが不十分なら成功扱いにしないでください。
```
