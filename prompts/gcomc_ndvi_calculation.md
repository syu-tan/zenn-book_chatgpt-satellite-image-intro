# GCOM-C NDVI算出プロンプト

```text
GCOM-C/SGLIのRGB画像を確認できました。これからNDVIを求めます。

使用する値:
- Red = VN08（673.5 nm）の未ストレッチ反射率 ρVN08
- NIR = VN11（868.5 nm）の未ストレッチ反射率 ρVN11

定義:
NDVI = (ρVN11 - ρVN08) / (ρVN11 + ρVN08)

保存値へ確認済みのscaleとoffsetを適用し、VN08とVN11に共通する有効画素だけを
計算してください。NoData、品質不良、非有限値、分母が0に近い画素を無効にします。
RGB表示用に伸張した値は使わないでください。

VN08のCRS、transform、bounds、shapeを保持したFloat32 GeoTIFF
`gcomc_ndvi.tif`を出力してください。加えて、固定値域[-1, 1]の凡例付きPNG、
有効画素の統計CSV、式・チャンネル・品質条件を記録したJSONを保存してください。
ZennへPNGを掲載するときは、画像直後のキャプションに出典と「© JAXA」を記載してください。
最後にNDVI値域と出力GeoTIFFの位置情報を再読込して検証してください。
```
