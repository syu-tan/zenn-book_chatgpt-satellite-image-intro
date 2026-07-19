# 飛行機検知と位置情報付きマスク出力プロンプト

## ChatGPTへ画像を添付して飛行機を検知する

このプロンプトには、確認用RGB画像と、同じ範囲・同じ画素サイズの参照GeoTIFFまたはメタデータJSONを添付します。
RGB画像は参照GeoTIFFからピクセル単位で対応するように書き出し、切り抜き、余白追加、回転、縦横比変更を行わないでください。

```text
添付した高解像度の衛星・航空RGB画像から、飛行機の候補を検知してください。
検出結果は学習用の候補であり、最終結果は教師ラベルまたは人の確認で検証します。

入力情報:
- 画像サイズ: <width> × <height> px
- 地上画素寸法（GSD）: <実値> m/px
- 参照GeoTIFF: <reference.tif>
- 画像全体を左上(0, 0)、右下(1000, 1000)とする正規化座標を使う。

飛行機として扱うもの:
- 胴体と主翼を画像上で確認できる固定翼機。
- 機体全体または大部分が画像内に写っているもの。

除外するもの:
- 飛行機の影だけが見えているもの。
- 空港の車両、建物、ボーディングブリッジ、滑走路標示。
- 雲、屋根、道路模様など、飛行機か判断できないもの。
- 画像外へ大きく切れていて範囲を決められないもの。

出力条件:
- 1機につき1つの軸平行バウンディングボックスを付ける。
- bboxは対象全体を含み、余白をできるだけ小さくする。
- 数値の信頼度を推測で作らない。
- 不鮮明な候補は無理に追加せず、uncertaintyへ理由を書く。
- 対象がなければdetectionsを空配列にする。

次のJSONを出力してください。
{
  "image_size": [<width>, <height>],
  "coordinate_system": "normalized_0_1000_xyxy",
  "target_class": "aircraft",
  "detections": [
    {
      "id": "A01",
      "bbox": [xmin, ymin, xmax, ymax],
      "visual_evidence": "胴体と主翼など、画像から確認した特徴",
      "uncertainty": "影や遮蔽などの不確実性。なければなし"
    }
  ]
}

JSONの後に、候補IDと矩形を重ねた確認用PNGも作ってください。
画像へ描画できない場合はJSONだけを返し、その制約を明記してください。
```

## 検出枠をGeoTIFFマスクへ変換する

次のプロンプトは、上のJSONをPythonへ渡すときに使います。矩形全体を1にするため、出力は飛行機の正確な輪郭ではなく、**検出枠マスク**です。

```text
`aircraft_detections.json`のbboxを、`reference.tif`と同じグリッドの
位置情報付きGeoTIFFマスクへ変換するPythonコードを作成してください。

入力:
- `reference.tif`: CRSとtransformを持つ元のGeoTIFF
- `aircraft_detections.json`: 0〜1000の正規化xyxy座標

マスク値:
- 0: 背景
- 1: 飛行機の検出枠内
- 255: 参照GeoTIFFのNoData領域

必須条件:
- JSONのimage_sizeと参照GeoTIFFのwidth/heightを比較する。
- xmin < xmax、ymin < ymax、座標が0〜1000内であることを検証する。
- 正規化座標を参照GeoTIFFのpixel座標へ変換する。
- 元画像をリサイズ、再投影、リサンプリングしない。
- CRS、transform、bounds、width、height、resolutionを参照GeoTIFFから引き継ぐ。
- 1バンド、UInt8、NoData=255、DEFLATE圧縮、タイル化GeoTIFFとする。
- 入力ファイルを上書きしない。

出力:
- `aircraft_bbox_mask.tif`
- `aircraft_bbox_mask.metadata.json`
- マスクを半透明で元画像へ重ねた`aircraft_bbox_mask_preview.png`

出力をrasterioで再度開き、CRS、transform、bounds、shapeが参照GeoTIFFと
一致すること、画素値が0・1・255だけであることをassertしてください。
```

:::message alert
RGB画像だけでは位置情報を復元できません。位置情報付きマスクを作るには、同じ画素グリッドの参照GeoTIFF、または確認済みのCRS・transform・width・heightが必要です。
:::
