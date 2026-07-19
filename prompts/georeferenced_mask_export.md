# 位置情報付きマスクGeoTIFF出力プロンプト

```text
`mask.npy`を、`reference.tif`の位置情報と画素グリッドを保持した
GeoTIFFマスクとして出力するGoogle Colab用Pythonコードを作成してください。

入力:
- `reference.tif`: 位置情報の基準となるGeoTIFF
- `mask.npy`: reference.tifと同じheight/widthの2次元配列

マスク値:
- 0: 背景または非対象
- 1: 対象
- 255: NoData

必須の入力検査:
- reference.tifにCRSとtransformが存在すること。
- maskが2次元で、shapeがreference.tifのshapeと完全一致すること。
- maskの値が0、1、255だけであること。
- reference.tifの無効領域をdataset_maskで取得し、出力では255にすること。

GeoTIFF出力条件:
- CRS、transform、bounds、width、height、resolutionをreference.tifから引き継ぐ。
- 再投影、リサンプリング、リサイズを行わない。
- 1バンド、UInt8、NoData=255とする。
- DEFLATE可逆圧縮、タイル化を使用する。
- band descriptionとタグへクラス名、値の意味、作成方法、参照ファイル名を記録する。
- reference.tifを上書きしない。

出力:
- `output_mask.tif`
- `output_mask.metadata.json`

検証:
- 出力をrasterioで再度開く。
- CRS、transform、bounds、shape、resolutionがreference.tifと一致することをassertする。
- 出力値が0、1、255だけであることをassertする。
- 対象画素数とNoData画素数をJSONへ保存する。

処理をセル単位で説明し、最後に検証結果を表で表示してください。
```
