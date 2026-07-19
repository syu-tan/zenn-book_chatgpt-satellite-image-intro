# macOSでのPython環境構築と動作試験

手順基準日: 2026-07-18

対象: Apple Silicon（`arm64`）またはIntel（`x86_64`）のMac、CPython 3.12

本書のPythonコードをプロジェクト専用の`.venv`で動かし、Windowsでの検証と同じ`requirements.lock.txt`から環境を再現する手順です。固定依存関係はWindows 11 x64で動作確認済みですが、macOS実機での完走試験は未実施です。公開前に後述のチェックリストをApple SiliconとIntelの各対象機で確認してください。

Windowsで構築する場合は`ENVIRONMENT_SETUP.md`を参照してください。

## 1. ターミナルとアーキテクチャを確認する

ターミナルを開き、CPUアーキテクチャを確認します。

```bash
uname -m
```

- `arm64`: Apple Silicon
- `x86_64`: Intel Mac、またはApple Silicon上のRosettaシェル

Apple Siliconでは、ネイティブ版とRosetta版のHomebrewやPythonを混在させないでください。後述の自動セットアップは、現在のシェルとPythonのアーキテクチャが違う場合に停止します。

Command Line ToolsとGitも確認します。

```bash
xcode-select --install
git --version
```

`xcode-select --install`で「すでにインストール済み」と表示された場合は、そのまま進みます。

## 2. リポジトリを取得する

作業用ディレクトリで次を実行します。すでに取得済みなら、書籍ディレクトリへ移動するだけで構いません。

```bash
git clone https://github.com/syu-tan/zenn-connect.git
cd zenn-connect/books/chatgpt-satellite-image-intro
```

公開前の作業ブランチを使う場合は、リポジトリのルートで対象ブランチへ切り替えてから書籍ディレクトリへ移動します。

## 3. Python 3.12を準備する

### 推奨: Homebrew

`brew --version`でHomebrewの有無を確認します。未導入の場合は、[Homebrew公式のInstallation](https://docs.brew.sh/Installation)に従って導入し、インストーラが最後に表示するPATH設定も反映してください。その後、Python 3.12をインストールします。

```bash
brew install python@3.12
"$(brew --prefix python@3.12)/bin/python3.12" --version
```

`Python 3.12.x`と表示されれば使用できます。HomebrewのPython 3.12 formulaはApple SiliconとIntel向けのボトルを提供しています。

### 代替: python.org公式インストーラ

python.orgのmacOS向け`universal2`インストーラもApple SiliconとIntelの両方に対応します。インストール後、次で実体とアーキテクチャを確認します。

```bash
python3.12 -c 'import platform, sys; print(sys.version); print(platform.machine()); print(sys.executable)'
```

参考資料:

- [Homebrew Formulae: python@3.12](https://formulae.brew.sh/formula/python@3.12)
- [Python 3.12: Using Python on a Mac](https://docs.python.org/3.12/using/mac.html)

## 4. 自動セットアップ

書籍ディレクトリで次を実行します。

```bash
chmod +x scripts/setup_python_macos.sh
./scripts/setup_python_macos.sh
```

このスクリプトは次を順番に行います。

1. Python 3.12とCPUアーキテクチャを確認する。
2. `.venv`を作成する。
3. `requirements.lock.txt`の固定バージョンを導入する。
4. `pip check`で依存関係を検証する。
5. `data/dummy/`へテスト用ダミーデータを生成する。
6. pytestを実行する。

Homebrewの実行ファイルを明示したい場合は次のように指定します。

```bash
PYTHON_BIN="$(brew --prefix python@3.12)/bin/python3.12" ./scripts/setup_python_macos.sh
```

依存導入とダミーデータ生成だけを行い、テストを一時的に省略する場合は次を使います。

```bash
SKIP_TESTS=1 ./scripts/setup_python_macos.sh
```

## 5. 手動セットアップ

自動スクリプトを使わない場合は、書籍ディレクトリで次を実行します。

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install --upgrade "pip==26.1.2"
.venv/bin/python -m pip install -r requirements.lock.txt
.venv/bin/python -m pip check
.venv/bin/python scripts/create_dummy_test_data.py --output data/dummy
.venv/bin/python -m pytest
```

仮想環境を有効化する場合は次を使います。有効化せず、上のように`.venv/bin/python`を直接実行しても構いません。

```bash
source .venv/bin/activate
python -m pytest
deactivate
```

## 6. 導入結果を確認する

Python、NumPy、Rasterioのバージョンとアーキテクチャを表示します。

```bash
.venv/bin/python - <<'PY'
import platform
import sys

import numpy
import rasterio

print("Python:", sys.version)
print("Architecture:", platform.machine())
print("NumPy:", numpy.__version__)
print("Rasterio:", rasterio.__version__)
print("GDAL:", rasterio.__gdal_version__)
PY
```

依存関係とテストを再確認します。

```bash
.venv/bin/python -m pip check
.venv/bin/python -m pytest -vv
```

現行テストスイートの期待値は`21 passed`です。テストが増えた場合は、収集された全テストが成功することを完了条件にします。

## 7. Rasterio / GDALで失敗した場合

通常はPyPIのRasterio wheelを使います。wheelにはGDALライブラリが含まれるため、最初からHomebrewのGDALを追加する必要はありません。

wheelだけに限定して再試行する場合は次を実行します。

```bash
.venv/bin/python -m pip install --only-binary=:all: "rasterio==1.5.0"
```

一致する配布物がない場合は、まず次を確認します。

1. `.venv/bin/python`がCPython 3.12である。
2. `uname -m`と`platform.machine()`が一致している。
3. pipが`requirements.lock.txt`指定の26.1.2である。
4. 古い`.venv`を別アーキテクチャからコピーしていない。

ソースビルドは発展的な復旧方法です。ビルドが本当に必要な場合だけ、GDALと`pkg-config`を導入してRasterioのビルドに使うGDALを明示します。

```bash
brew install gdal pkg-config
export GDAL_CONFIG="$(brew --prefix gdal)/bin/gdal-config"
.venv/bin/python -m pip install --no-binary rasterio "rasterio==1.5.0"
```

ソースビルドではRasterioとGDALの対応関係を追加検証する必要があります。手順の根拠は[Rasterio Installation](https://rasterio.readthedocs.io/en/stable/installation.html)を参照してください。

python.org版PythonでHTTPS証明書エラーが出る場合は、インストーラに含まれる証明書設定スクリプトが存在することを確認して実行します。

```bash
/Applications/Python\ 3.12/Install\ Certificates.command
```

## 8. GCOM-C教材を再生成する

通常実行ではJAXA/JASMESの公開Level-1BサンプルNetCDF（合計約83 MB）を`data/raw/`へ一時保存し、中野区〜羽田空港の小容量教材を`sample/`へ生成します。

```bash
.venv/bin/python scripts/fetch_gcomc_tokyo_sample.py
```

元NetCDFは大きいためGitへコミットしません。`data/raw/`はGit管理対象外です。すでに取得したNetCDFから再生成する場合は、ネットワークアクセスを無効にできます。

```bash
.venv/bin/python scripts/fetch_gcomc_tokyo_sample.py --offline
```

生成ファイルと章ごとの対応は`sample/README.md`、取得元とSHA-256は`sample/gcomc_tokyo_nakano_haneda/sample_manifest.json`で確認します。

## 9. Zennをプレビューする

Node.jsとnpmを準備したうえで、リポジトリのルートへ戻って実行します。

```bash
cd ../..
npm install
npx zenn preview
```

Node.jsをHomebrewで準備する場合は`brew install node`を利用できます。プレビュー後、書籍の章順、コードブロック、画像パスを確認します。

## 10. 環境を作り直す

書籍ディレクトリで`pwd`を実行し、対象ディレクトリが正しいことを確認してから再構築します。

```bash
rm -rf .venv .cache
./scripts/setup_python_macos.sh
```

`.venv`と`.cache`はPC固有の生成物であり、Gitへコミットしません。

## 完了チェック

- [ ] `uname -m`とPythonの`platform.machine()`が一致する。
- [ ] CPython 3.12を使用している。
- [ ] `pip check`が`No broken requirements found.`で完了する。
- [ ] pytestで収集された全テストが成功する。
- [ ] GeoTIFFのCRS、transform、bounds、NoData保持テストが成功する。
- [ ] GCOM-C教材をオンラインまたはキャッシュから再生成できる。
- [ ] 元NetCDFがGitの追跡対象に含まれていない。
- [ ] `npx zenn preview`で本文と画像が表示される。
- [ ] 実行日、Mac機種、macOS版、CPU、Python版、pytest結果を`TEST_RESULTS.md`へ追記する。

公開前の再現性確認では、Apple Siliconを必須対象とします。Intel Macも対応対象に含める場合は、Intel実機または同等のCIで同じチェックを完了してください。
