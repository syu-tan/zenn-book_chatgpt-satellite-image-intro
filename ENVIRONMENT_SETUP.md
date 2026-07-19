# WindowsでのPython環境構築と動作試験

検証基準日: 2026-07-18

検証環境: Windows 11 x64、CPython 3.12.13

本書のPythonコードは、プロジェクト専用の`.venv`で実行します。通常利用向けの依存範囲は`requirements.txt`、テスト用の追加依存は`requirements-dev.txt`、検証時と同じ全パッケージは`requirements.lock.txt`に記録しています。

macOS（Apple Silicon / Intel）で構築する場合は`ENVIRONMENT_SETUP_MACOS.md`を参照してください。

## 1. Python 3.12を準備する

64 bit版CPython 3.12をインストールし、Windows Python Launcherの`py`も有効にしてください。確認します。

```powershell
py -3.12 --version
```

`Python 3.12.x`と表示されれば使用できます。Microsoft Storeの起動エイリアスだけが存在し、実体のあるPythonがない場合は、先にCPythonをインストールしてください。

## 2. 自動セットアップ

PowerShellでリポジトリのルートへ移動し、次を実行します。

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\scripts\setup_python.ps1
```

このスクリプトは次を順番に行います。

1. Python 3.12で`.venv`を作成する。
2. `requirements.lock.txt`の固定バージョンを導入する。
3. `pip check`で依存関係を検査する。
4. `data/dummy/`へ合成テストデータを生成する。
5. pytestを実行する。

GCOM-Cの公式サンプルは容量が約83 MBあり、通常の環境構築では自動取得しません。環境構築後、別途次を実行してください。

```powershell
.\.venv\Scripts\python.exe scripts\fetch_gcomc_tokyo_sample.py
```

取得済みNetCDFからネットワークなしでLevel-1B成果物だけを再生成する場合は`--offline`を付けます。取得元、成果物、章別の使い分けは`sample/README.md`を参照してください。

Python実行ファイルを明示する場合は、次の形式を使います。

```powershell
.\scripts\setup_python.ps1 -PythonExe "C:\path\to\python.exe"
```

環境構築だけを行い、テストを省略する場合は`-SkipTests`を付けます。

## 3. 手動セットアップ

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade "pip==26.1.2"
.\.venv\Scripts\python.exe -m pip install -r requirements.lock.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe scripts\create_dummy_test_data.py --output data\dummy
.\.venv\Scripts\python.exe -m pytest
```

仮想環境のactivateは必須ではありません。PowerShellの実行ポリシーでactivateが拒否される場合も、上記のように`.venv\Scripts\python.exe`を直接実行できます。

activateする場合は次を使います。

```powershell
.\.venv\Scripts\Activate.ps1
python -m pytest
deactivate
```

## 4. キャッシュと一時ファイル

PCの設定によっては、ユーザープロファイル下のMatplotlibキャッシュやWindowsの既定Tempディレクトリへ書き込めない場合があります。その場合は、リポジトリ内の書込み可能なディレクトリを指定します。

```powershell
$env:MPLCONFIGDIR = Join-Path $PWD ".cache\matplotlib"
$env:TEMP = Join-Path $PWD ".cache\temp"
$env:TMP = $env:TEMP
New-Item -ItemType Directory -Force $env:MPLCONFIGDIR | Out-Null
New-Item -ItemType Directory -Force $env:TEMP | Out-Null
```

自動セットアップスクリプトではこの設定を自動適用します。pytestは`pyproject.toml`の設定により`.cache/pytest`を使用します。`.cache/`はGit管理対象外です。

## 5. テスト内容

| テスト | 確認内容 |
| --- | --- |
| ダミーデータ生成 | CRS、transform、解像度、shape、NoData、再生成時の同一性 |
| GeoTIFFコピー | CRS、transform、bounds、画素値、dtype、タグ、単位、scale、offsetの保持 |
| 水域NPYマスク | 0/1/255、参照GeoTIFFと同一グリッド、NoData伝播、メタデータJSON |
| 飛行機bboxマスク | 正規化bboxのラスタライズ、検出数、同一グリッド |
| 異常入力 | shape不一致、未対応マスク値、NaN、逆転bbox、入力ファイル上書きの拒否 |
| CLI | Pythonスクリプトをコマンドラインから実行できること |
| GCOM-C教材 | 4バンド共通グリッド、指定bbox、CRS、NDVI再計算、マスク値、API Level-3出力、SHA-256 |

## 6. 個別実行

```powershell
# 全テスト
.\.venv\Scripts\python.exe -m pytest

# 詳細表示
.\.venv\Scripts\python.exe -m pytest -vv

# マスク出力だけ
.\.venv\Scripts\python.exe -m pytest tests\test_export_georeferenced_mask.py

# GeoTIFFコピーだけ
.\.venv\Scripts\python.exe -m pytest tests\test_preserve_geotiff.py
```

## 7. 実データへ切り替える前の注意

- `data/dummy/`は合成データであり、解析結果の妥当性やモデル精度の評価には使用しません。
- 実データではCRS、transform、NoData、scale、offset、品質フラグ、利用条件を別途確認します。
- Pythonまたは依存パッケージを更新した場合は、全テストを再実行してから`requirements.lock.txt`と検証日を更新します。
- 別OSではRasterioなどのビルドが異なるため、この固定ファイルと同じバージョンでも再検証が必要です。
