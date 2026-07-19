# 第4章: Colabコード生成プロンプト

```text
次の仕様でGoogle Colab用のPythonコードを、1セルずつ作ってください。

目的:
- GCOM-C/SGLIのVN03、VN05、VN08、VN11を読み込む。
- VN08/VN05/VN03から自然色RGBを表示する。
- VN11とVN08からNDVIを算出する。
- RGB PNG、NDVI GeoTIFF、NDVI PNG、統計CSV、実行条件JSONを保存する。

固定条件:
- 入力は`sample/gcomc_tokyo_nakano_haneda/`の
  `gcomc_vn03_blue_toa_reflectance.tif`、`gcomc_vn05_green_toa_reflectance.tif`、
  `gcomc_vn08_red_toa_reflectance.tif`、`gcomc_vn11_nir_toa_reflectance.tif`とする。
- 4ファイルのCRS、transform、bounds、shape、解像度を比較し、不一致なら停止する。
- 元DNのscale、offset、NoData、品質条件は同じディレクトリの`gcomc_sample.json`から読み、推測しない。入力GeoTIFFは変換済みTOA反射率として扱う。
- RGBはR=VN08、G=VN05、B=VN03とする。
- 表示用コピーだけをパーセンタイル伸張し、その値を解析に使わない。
- NDVI=(ρVN11-ρVN08)/(ρVN11+ρVN08)とする。
- 共通有効マスクを作り、分母が0に近い画素を無効にする。
- 各処理前後にshape、dtype、値域、欠損数を表示する。
- データが0件、全欠損、範囲外なら明示的に例外を出す。
- 画像の見た目だけから平均値を推定しない。
- 依存パッケージのバージョンを表示する。
- NDVI GeoTIFFはVN08のCRS、transform、bounds、shapeを保持する。
- 入力ファイルを上書きしない。

出力:
- 各セルの前に目的をMarkdownで書く。
- `gcomc_rgb_preview.png`、`gcomc_ndvi.tif`、`gcomc_ndvi_preview.png`、
  `gcomc_ndvi_statistics.csv`、`gcomc_run_config.json`を作る。
- ZennへRGB・NDVI PNGを掲載するときは、画像直後のキャプションに出典と「© JAXA」を記載する。
- 最後に位置情報、NDVI値域、欠損処理の検証チェックリストと既知の限界を書く。
```
