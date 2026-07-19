# 位置情報を保持するGeoTIFF出力プロンプト

```text
添付したラスターデータを処理し、位置情報を保持したGeoTIFF形式で
`output_georeferenced.tif`として出力してください。

保持する情報:
- CRS（座標参照系）
- affine transform（原点、ピクセルサイズ、回転）
- bounds（地理的範囲）
- width / height、バンド数
- dtype、NoData値、scale、offset
- バンド名と単位（入力に存在する場合）
- 元の画素値

禁止事項:
- 指示なしに再投影、リサンプリング、解像度変更、正規化をしない。
- NoDataを0に置き換えない。
- 整数を8bit画像へ変換しない。

出力条件:
- 可逆圧縮（DEFLATE）を使用する。
- GeoTIFFはタイル化する。
- 同じ内容を`output_metadata.json`にも保存する。
- 処理前後のCRS、transform、bounds、shape、dtype、NoDataを表で比較する。
- rasterioで再度開き、位置情報と画素値のサンプルが一致することを検証する。

ファイルを直接生成できない環境の場合は、同じ条件を満たすPythonコードと
検証コードを、Google Colabのセル単位で出力してください。
```
