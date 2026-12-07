# 切り抜き（マスク）の受け渡しの約束

写真やイラストにも対応するために、「物の切り抜き（マスク）は DL などで作り、特徴点の検出は今のまま使う」形にします。
A（今のやり方）・B（rembg）・C（SAM）を同じ条件で比べられるように、マスクの渡し方をここで決めます。
**この約束を変えるときは、班で相談してからこのファイルを直してください。**

## 1. マスクの形

| 項目 | 約束 |
|---|---|
| 型 | NumPy の配列。`dtype=uint8`、白黒1チャンネル（`shape = (高さ, 幅)`） |
| 値 | **物 = 255、背景 = 0 の2つだけ**。中間の値（rembg の半透明など）は 128 以上を 255、それ未満を 0 にする |
| 大きさ | **元の画像と同じ大きさ**。方法の中で縮めた場合は、返す前に元の大きさに戻す |
| 物が複数あるとき | 写っている物を**全部まとめて1枚**のマスクにする（物ごとに分けない） |
| 穴 | 穴（ドーナツの真ん中など）は背景と同じ 0 にする |
| 物が見つからないとき | **全部 0 のマスク**を返す（`None` は返さない） |
| 画像が読めないとき | `FileNotFoundError` を出す |

形がそろっているかは `segment.postprocess.check_mask(mask, image)` で確かめられます。
中間の値が混ざったマスクは `segment.postprocess.to_binary(mask)` で 0/255 にできます。

## 2. 関数の形

方法ごとに、`segment/` フォルダにファイルを1つ作り、次の形の関数を置きます。

```python
def mask_〇〇(path) -> np.ndarray:
    """画像ファイルのパスを受け取り、1. の形のマスクを返す"""
```

| 方法 | ファイル | 関数 | 担当 |
|---|---|---|---|
| A：今のやり方（大津の二値化＋反転） | `segment/classic.py` | `mask_classic(path)` | momo1024kk |
| B：rembg | `segment/rembg_mask.py` | `mask_rembg(path)` | ②の担当 |
| C1：SAM2 | `segment/sam_mask.py` | `mask_sam2(path, points)` | ③の担当 |
| C2：SAM3（余裕があれば） | Colab で作ったマスクを `output/masks/sam3/` に置く | ― | ③の担当 |
| 共通の後片付け | `segment/postprocess.py` | `to_binary`・`keep_largest` など | 全員（変えるときは相談） |

- **SAM だけは、物の位置（クリックした点）を受け取ります。** `points` は `[(x, y), ...]` のリストで、物1つにつき1点です。
  点は `eval/points.json` から読みます（4. を参照）。
  点ごとに切り抜き、候補が複数返ってきたら**一番点数（score）が高いもの**を使い、全部を重ねて1枚にします。
- 方法の中で `keep_largest` などの後片付けは**しない**でください。後片付けは比べるときに A・B・C すべてに同じようにかけます（1つの方法だけにかけると、その方法が有利になるため）。
- 作った関数は `segment/run.py` の `METHODS` に1行足してください。足すと、次のコマンドで全部の画像のマスクを保存できます。

```
python -m segment.run classic          # A で eval/images/ の全画像
python -m segment.run classic star.png # 1枚だけ
```

## 3. 保存のしかた

- 保存先：`output/masks/<方法名>/<元の画像の名前（拡張子なし）>.png`
  - 例：`eval/images/photo_cup_01.jpg` を rembg で切り抜く → `output/masks/rembg/photo_cup_01.png`
- 方法名は `classic`・`rembg`・`sam2`・`sam3` の4つ
- PNG で保存する（JPEG はふちがにじんで 0/255 でなくなるので使わない）
- `output/` は Git に上げません（各自で作り直せるため）

## 4. 評価用の画像と正解

```
eval/
├── images/      評価用の画像（20枚）
├── tune/        調整用の画像（名前が _tune で終わる）。⑤の調整にはこちらだけを使う
├── labels/      labelme の保存ファイル（.json）
├── gt/          正解のマスク（1. と同じ形の PNG）
└── points.json  SAM でクリックする位置
```

### プログラムで作る画像
- `shape_`（単純図形）と `illust_`（イラスト・ロゴ）の12枚は、`eval/make_synthetic.py` が作る。
  画像と一緒に、正解のマスク（`eval/gt/`）とクリック位置（`eval/points.json`）も出すので、labelme はいらない
- わざと A が失敗しやすい条件（明るさのむら・影・ノイズ・背景と近い色・中が白いイラストなど）を1枚ずつ入れている。どの画像に何を入れたかは、関数の説明に書いてある

```
python eval\make_synthetic.py
```

- 写真を撮って集めるのは `object_`（白背景の物）と `photo_`（背景ありの写真）の12枚だけ（1人4枚ずつ）
- 写真がそろうまでの**仮のデータ**として、`object_gen_01`〜`05`・`photo_gen_01`〜`05`（と調整用の `_tune`）もプログラムで作ってある。
  名前に `gen` が付いているものは生成した画像。本物の写真を入れたあと、生成した分を比較表から外すか、別の行で残すかは班で決める
  （生成した写真は本物より切り抜きやすいことが多いので、本物の写真と混ぜて平均しない）
- 画像生成 AI で作った写真（名前に `ai`）もある。プログラムで作った `gen`・画像生成 AI の `ai`・撮った写真の3つは、比較表で別の行にする
- `ai` の画像は正解が自動では出ないので、撮った写真と同じように labelme で正解を付ける

### 写真の入れ方
- 集めた写真は、全部いったん `eval/raw/`（Git に上げない）に置き、次のコマンドで入れます。名前が `_tune` で終わるものは `eval/tune/` に、それ以外は `eval/images/` に入ります。
  長い辺を 1000px に縮め、スマホの写真の向きを直してから保存します。**縮めるのはここで1回だけ**です（方法ごとに縮めると「元の画像と同じ大きさ」の約束が崩れるため）。

```
python -m segment.prepare
```

- ファイル名は**半角英数字と `_` だけ**にする（Windows の OpenCV は日本語のファイル名を読めないことがあるため）
- 名前は **`種類_中身_番号`** の形にする。番号は2けた（`01`〜）、調整用は番号の代わりに `tune`
  - 種類：`object`（白背景の物）・`photo`（背景ありの写真）
  - 中身：撮った写真は写っている物（`mug`・`cup` など）、プログラムで作ったものは `gen`、画像生成 AI は `ai`
  - 例：`object_mug_01.jpg`、`photo_cup_01.jpg`、`photo_ai_01.jpg`、調整用は `photo_cup_tune.jpg`
  - 番号の前にも `_` を入れると、エクスプローラーで `tune` が番号のあとに並ぶ
- 評価用は1種類（`shape`・`illust`・`object_gen` など）につき5枚、調整用は1種類につき1枚

### Git に上げてよい画像（公開リポジトリのため）
- 自分で撮った写真・自分たちのプログラムで描いた絵・画像生成 AI で作った画像だけ。ネットから拾った画像は使わない
- 画像生成 AI の画像は、名前に `ai` を付け（例：`photo_ai_01.jpg`）、どの AI にどんなプロンプトで作ってもらったかを `eval/ai_prompts.md` に書く
- **人の顔、名前・住所・学籍番号などが読める物、車のナンバーは写さない**（画像生成 AI の人は実在しないが、念のため顔が分からない構図にする）
- 企業や商品のロゴは写さない

### 写真の正解のつけ方（labelme）
labelme は大きい（1.2GB ほど）ので、プロジェクトの `.venv` とは別の環境に入れる（`.venv-labelme` は `.gitignore` 済み）。

```
python -m venv .venv-labelme
.venv-labelme\Scripts\activate
pip install labelme
```

起動するときは、次のように使うラベルを決めておく（一覧から選ぶだけになり、打ち間違いを防げる）。

```
.venv-labelme\Scripts\activate
labelme eval\images --output eval\labels --labels object,hole,click --validatelabel exact
```

- `object`：物のふちを囲む（物が複数あるときは、1つずつ囲む）
- `hole`：穴のふちを囲む
- `click`：SAM でクリックする位置。物1つにつき1点、物の真ん中あたりに打つ
- labelme の保存ファイルは `eval/labels/<画像の名前>.json`
- `make_gt_masks.py`（②の担当が作る）で、`gt/` の正解マスクと `points.json` に変換する
- `points.json` の形：

```json
{
  "photo_cup_01.jpg": [[412, 380]],
  "photo_apples_01.jpg": [[210, 300], [640, 310]]
}
```

## 5. ライブラリとモデル

- DL のライブラリは `requirements.txt` には入れず、`requirements-dl.txt` に書く（今のアプリは DL なしでも動くようにするため）
- 学習済みモデルのファイル（`.pt`・`.pth`・`.onnx`・`.safetensors`）は Git に上げない（`.gitignore` 済み）。置き場所は `models/`
- どのモデル（rembg なら `u2net` など、SAM2 なら `tiny` など）を使ったかは、そのファイルの先頭のコメントに書く

## 6. 変えないもの

- `features/preprocess.py`・`main.py`・`app/server.py` は、アプリに組み込む段階（12/15〜）まで変えない
- マスクから輪郭を取るのは、今ある `find_shapes(mask)` をそのまま使う。特徴点の検出（各自の `detect(contour)`）も今のまま

## 7. 班で決めること（まだ決まっていない）

| 決めること | 案 |
|---|---|
| 使う Python のバージョン | 3.11 か 3.12 にそろえる（torch・onnxruntime が Windows で入るかを先に確かめる） |
| 物が複数ある画像の採点 | 案1：全部の物を合わせたマスクで IoU を出す（このファイルの 1. はこちらで書いている）／案2：物ごとに IoU を出して平均する |
| 「同じ点」とみなす距離（比較2-1） | 例：図形の対角線の長さの 3% 以内で、同じラベルの点 |
| 後片付け（一番大きい塊だけ残す、など） | 全部の方法に同じようにかけ、「なし」と「あり」の両方を表に出す |
