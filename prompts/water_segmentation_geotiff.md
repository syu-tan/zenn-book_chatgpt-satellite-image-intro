# 水域検知と位置情報付きマスク出力プロンプト

## 物体検知・水域マスクの例

- `prompts/water_segmentation_geotiff.md`: 水域の画素単位マスク。
- `prompts/georeferenced_mask_export.md`: 位置情報付きマスクGeoTIFFの共通指示。
- `scripts/export_georeferenced_mask.py`: 参照GeoTIFFのグリッドを保持してマスクを出力するコード例。

## 水域候補をセグメンテーションする

水域は点や矩形ではなく面として広がるため、物体検知ではなくセグメンテーションとして扱います。

```text
添付した衛星画像から、水域候補を画素単位で抽出する処理を設計してください。

入力:
- 参照GeoTIFF: <reference.tif>
- 使用可能なバンド: <RGBのみ、またはGreen/NIR/SWIRなどを列挙>
- 各バンドの名前、波長、scale、offset、NoData: <メタデータの実値>
- 対象: 海、湖、河川、貯水池の開水面

最初に確認すること:
- CRS、transform、bounds、width、height、resolution、dtype、NoData。
- バンド名と物理量。バンド番号や波長を推測しない。
- 入力が表示用8bit RGBか、反射率などの解析値か。

判定方針:
- RGBしかない場合は、見た目による水域候補であり、確定分類ではないと明記する。
- GreenとNIRがある場合は、センサー仕様を確認したうえでNDWIなどを候補にする。
- NIRやSWIRがある場合も、式、しきい値、採用理由を先に表示する。
- 雲影、山影、暗い屋根、アスファルト、湿地、濁水、海氷を水域と混同しない。
- 判断できない画素を無理に0または1へ分類しない。
- 表示用にストレッチしたRGB値を、分光指数の計算へ使わない。

マスク値:
- 0: 非水域
- 1: 水域
- 255: NoDataまたは判定対象外

処理条件:
- マスクは参照GeoTIFFと同じheight/widthで作成する。
- 小領域除去や穴埋めを行う場合は、画素数と地上面積の条件を明記する。
- 海岸線を平滑化するためのリサンプリングを行わない。
- 元データと中間マスクを上書きしない。

出力:
- 同じshapeのUInt8配列`water_mask.npy`
- 位置情報付き`water_mask.tif`
- 元画像へ半透明で重ねた`water_mask_preview.png`
- 使用バンド、式、しきい値、後処理、画素数を記録した`water_mask.metadata.json`

GeoTIFF出力では、参照GeoTIFFからCRS、transform、bounds、width、height、
resolutionを引き継ぎ、1バンド、UInt8、NoData=255、DEFLATE圧縮、タイル化としてください。
出力を再度開き、位置情報とshapeが参照GeoTIFFに一致し、値が0・1・255だけで
あることを検証してください。
```

## GCOM-CのGreenとNIRを使う場合の追記例

```text
この教材では、GreenとしてVN05、NIRとしてVN11を使用できるか、
GCOM-Cプロダクト仕様とメタデータで最初に確認してください。

確認できた場合だけ、scale/offset適用後の未ストレッチ反射率から
NDWI = (Green - NIR) / (Green + NIR)
を水域候補の一つとして計算してください。

分母が0に近い画素、NoData、品質不良画素を除外してください。
しきい値を固定値として推測せず、ヒストグラム、RGB画像、既知の水域サンプルを
確認して決定し、決定方法をJSONへ記録してください。
```

:::message alert
RGBの青や暗さだけで水域を確定すると、影や暗い人工物を誤検出する場合があります。解析用バンドがある場合は、表示用RGBではなく物理反射率と品質情報を使います。
:::
