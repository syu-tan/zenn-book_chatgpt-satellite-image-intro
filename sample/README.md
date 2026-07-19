# GCOM-C東京・中野区〜羽田空港 教材データ

このディレクトリには、書籍4章で共通利用する小容量サンプルを格納します。対象範囲は`[139.60, 35.52, 139.82, 35.78]`（EPSG:4326）で、中野区、東京都心、羽田空港、東京湾を含みます。

データはJAXA/JASMESが公開するGCOM-C/SGLI Level-1B地図投影済みサンプルのArea 11から切り出しました。元ファイルは`data/raw/`へキャッシュし、Gitでは管理しません。生成手順、元URL、SHA-256、変換式は`gcomc_tokyo_nakano_haneda/gcomc_sample.json`に記録しています。

## 一括生成

```powershell
.\.venv\Scripts\python.exe scripts\fetch_gcomc_tokyo_sample.py
```

別の場所から実行する場合はリポジトリのルートへ移動してください。初回は公式サンプルNetCDFを合計約83 MBダウンロードします。以後は`data/raw/gcomc_jasmes_source/`のキャッシュを再利用します。

ネットワークを使わず、キャッシュ済みLevel-1Bだけを再生成する場合は次のとおりです。

```powershell
.\.venv\Scripts\python.exe scripts\fetch_gcomc_tokyo_sample.py --offline
```

`--offline`では第3章用のJAXA Earth API Level-3 NDVIは更新しません。通常実行では、同じ日付と範囲の公式日次NDVIもAPIから取得します。

## 章ごとの使用ファイル

| 章 | 主なファイル | 用途 |
| --- | --- | --- |
| 第1章 | `gcomc_rgb.png`、`gcomc_sample.json`、`study_area.geojson` | ChatGPTへ画像を添付し、観察と検証項目を整理する |
| 第2章 | 4バンドGeoTIFF、`gcomc_rgb.*`、`gcomc_ndvi.*`、水域マスク | RGB表示、NDVI算出、水域検知結果と参照マスクの比較 |
| 第3章 | `gcomc_stac_search_result.json`、`jaxa_earth_api_l3_ndvi.*` | STAC検索結果の読み方、JAXA Earth API取得と可視化 |
| 第4章 | 解析用GeoTIFF、品質マスク、統計JSON | Colab/Python実装、位置情報保持、pytestによる再現性確認 |

完全な対応表と各ファイルのSHA-256は`gcomc_tokyo_nakano_haneda/sample_manifest.json`を参照してください。

## Zenn掲載画像の配置と参照パス

解析時に生成したPNGのうち、本文へ掲載する4枚はZenn公開用の`images/book/chatgpt-satellite-image-intro/`にも複製しています。Markdownでは、リポジトリルートの`images/`を省いた`/images/...`から始まる絶対パスで参照します。

| 元の生成PNG | Zennリポジトリ内の配置 | 本文に記載するパス | 掲載箇所 |
| --- | --- | --- | --- |
| `gcomc_rgb.png` | `images/book/chatgpt-satellite-image-intro/001_gcomc_rgb_tokyo.png` | `/images/book/chatgpt-satellite-image-intro/001_gcomc_rgb_tokyo.png` | 第1・2・4章 |
| `gcomc_ndvi_legend.png` | `images/book/chatgpt-satellite-image-intro/002_gcomc_ndvi_tokyo.png` | `/images/book/chatgpt-satellite-image-intro/002_gcomc_ndvi_tokyo.png` | 第2・4章 |
| `gcomc_water_mask_reference.png` | `images/book/chatgpt-satellite-image-intro/003_gcomc_water_mask_reference_tokyo.png` | `/images/book/chatgpt-satellite-image-intro/003_gcomc_water_mask_reference_tokyo.png` | 第2章 |
| `jaxa_earth_api_l3_ndvi.png` | `images/book/chatgpt-satellite-image-intro/004_jaxa_earth_api_l3_ndvi_tokyo.png` | `/images/book/chatgpt-satellite-image-intro/004_jaxa_earth_api_l3_ndvi_tokyo.png` | 第3章 |

本文では各画像の説明を先に記載し、その直後に画像Markdownと図キャプションを置きます。たとえばRGB画像は次の形式です。

```markdown
画像の内容、バンド割り当て、注意点を先に説明します。

![GCOM-C自然色RGB画像](/images/book/chatgpt-satellite-image-intro/001_gcomc_rgb_tokyo.png =480x)

*図　画像の出典と処理条件。クレジット：© JAXA。*
```

## 物理量と注意点

- 公式サンプルのVN03、VN05、VN08、VN11はTOA放射輝度です。スクリプトが太陽天頂角、太陽放射照度、地球・太陽間距離を用いてTOA反射率へ変換します。
- 自然色は`R=VN08`、`G=VN05`、`B=VN03`です。PNGと3バンドGeoTIFFは表示用に2–98パーセンタイル伸張しているため、NDVI計算へ再利用しません。
- NDVIは未伸張のTOA反射率から`(VN11 - VN08) / (VN11 + VN08)`で算出します。大気補正済み地表面反射率からのNDVIではありません。
- `gcomc_quality_mask.tif`は放射量・太陽幾何・QA bit 0の整合性マスクであり、雲マスクではありません。
- `gcomc_water_mask_reference.tif`はJAXA Level-1Bの陸域率が50%以下の画素を水域とした参照データで、AIの推論結果ではありません。
- 約250 mの画素では個々の飛行機を識別できません。飛行機検知ページでは、`AUTHOR_DATA_REQUIREMENTS.md`に従って著者が用意する高解像度画像を使います。

## 公式資料

- [JASMES GCOM-C/SGLI準リアルタイムデータ仕様と公式サンプル](https://www.eorc.jaxa.jp/JASMES/docs/about_sglinrt_j.html)
- [JASMES利用ガイド](https://www.eorc.jaxa.jp/JASMES/userguide/guide_sglinrt_j.html)
- [JAXA Earth API Python API Reference](https://data.earth.jaxa.jp/api/python/v0.1.6/api-reference/)
- [JAXA Earth data policy](https://earth.jaxa.jp/en/data/policy/)
