# SAM2.1 Hiera Tiny を評価コマンドで使う

SAM2 を使う人だけが次の準備をします。classic は従来の `requirements.txt` で動きます。

## CPU 版の準備

動作確認した環境は Linux、Python 3.12.16、PyTorch 2.7.1+cpu、TorchVision 0.22.1+cpu です。
`requirements-dl.txt` で [Meta 公式 SDK の版](https://github.com/facebookresearch/sam2/tree/2b90b9f5ceec907a1c18123530e92e794ad901a4) を固定しています。
Git と Python 3.12 を使い、リポジトリ直下で作業します。
SDK のビルドにも先に入れた CPU 版 PyTorch を使うため、最後に `--no-build-isolation` を付けます。

Windows のコマンドプロンプト用の例です。Windows での動作は未確認です。
[Meta は Windows で WSL と Ubuntu を推奨しています](https://github.com/facebookresearch/sam2/blob/2b90b9f5ceec907a1c18123530e92e794ad901a4/INSTALL.md)。

```bat
py -3.12 -m venv ..\.venv-team3-sam2
..\.venv-team3-sam2\Scripts\activate
python -m pip install setuptools wheel
python -m pip install torch==2.7.1 torchvision==0.22.1 --index-url https://download.pytorch.org/whl/cpu
set SAM2_BUILD_CUDA=0
python -m pip install --no-build-isolation -r requirements-dl.txt
```

Linux・WSL では、先頭2行を `python3.12 -m venv ../.venv-team3-sam2` と `source ../.venv-team3-sam2/bin/activate` に、
`set SAM2_BUILD_CUDA=0` を `export SAM2_BUILD_CUDA=0` に読み替えます。仮想環境は Git に追加しません。

## 重みを置いて実行する

[Meta 配布の重み](https://dl.fbaipublicfiles.com/segment_anything_2/092824/sam2.1_hiera_tiny.pt) を
`models/sam2.1_hiera_tiny.pt` に保存します。初回の読み込み時に SHA-256 を照合します。

```text
7402e0d864fa82708a20fbd15bc84245c2f26dff0eb43a4b5b93452deb34be69
```

```bat
python -m segment.run sam2 shape_01.png shape_02.png shape_03.png
```

`eval/points.json` の点を1個ずつ使い、点ごとに予測スコアが最大の候補（同点なら先頭）を採用して重ねます。
穴埋めや最大の塊を残す処理は行いません。結果は `output/masks/sam2/` の白黒 PNG です。
点が未登録なら「未評価」と表示してスキップし、正常な空マスクは全黒で保存します。
不正な座標や推論エラーではコマンドが停止します。以前の出力がある場合は別に保管してから実行してください。
重みと出力は Git に追加しません。
