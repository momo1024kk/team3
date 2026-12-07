# 画像生成 AI で作った評価画像の記録

画像生成 AI で作った画像は、名前に `ai` を付ける（例：`object_ai01.jpg`）。
どの AI に、どんなプロンプトで作ってもらったかをここに残す。正解のマスクは labelme で付ける。

## 共通の注意（プロンプトに入れてある）
- 物の全体が画面に入り、画像の端に接しない
- 文字・ロゴ・ブランド名・すかし（ウォーターマーク）を入れない
- スマホで撮ったような、自然な本物の写真に見えるようにする

生成された画像に文字やロゴが入っていたら、作り直してもらうか使わない。

## 白背景の物（object_ai）

| 名前 | 作った AI | プロンプト |
|---|---|---|
| object_ai01 | Canva | 白い机の上の青いマグカップ（持ち手の穴）。本物の写真のような見た目、人・顔・ロゴ・文字なし |
| object_ai02 | Canva | 白い紙の上の赤い持ち手のはさみ。本物の写真のような見た目、人・顔・ロゴ・文字なし |
| object_ai03 | Canva | 白い机の上の白い陶器のお椀（背景と色が近い）。本物の写真のような見た目、人・顔・ロゴ・文字なし |
| object_ai04 | Canva | 白い紙の上の鍵とコイン（2つの物）。本物の写真のような見た目、人・顔・ロゴ・文字なし |
| object_ai05 | Canva | 白い机の上のしま模様の布の筆箱（影あり）。本物の写真のような見た目、人・顔・ロゴ・文字なし |
| object_ai06（調整用） | ChatGPT か Gemini（記入） | 下のプロンプト 1 |

## 背景ありの写真（photo_ai）

| 名前 | 作った AI | プロンプト |
|---|---|---|
| photo_ai01 | （記入） | 下のプロンプト 2 |
| photo_ai02 | （記入） | 下のプロンプト 3 |
| photo_ai03 | （記入） | 下のプロンプト 4 |
| photo_ai04 | （記入） | 下のプロンプト 5 |
| photo_ai05 | （記入） | 下のプロンプト 6 |
| photo_ai06（調整用） | （記入） | 下のプロンプト 7 |
| photo_ai07（人） | （記入） | 下のプロンプト 8 |
| photo_ai08（人） | （記入） | 下のプロンプト 9 |

## プロンプト（ChatGPT・Gemini などにそのまま貼る）

### 1. object_ai06：緑のガラスびん（縦長 3:4）
```
A realistic smartphone photo of a single empty green glass bottle standing upright on a plain white tabletop against a white wall. Soft natural window light from the left, a faint soft shadow, slight reflections on the glass. The whole bottle is fully in frame with some white space around it and does not touch the image edges. No label, no text, no logo, no watermark. Portrait orientation, 3:4 aspect ratio.
```

### 2. photo_ai01：本棚の前のくまのぬいぐるみ（横長 4:3）
```
A realistic smartphone photo of a fluffy brown teddy bear sitting on a wooden shelf in front of a cluttered bookshelf full of colorful books. The bear is in sharp focus and the background books are slightly blurred. Indoor warm lighting. The whole bear is fully in frame and does not touch the image edges. The book spines are plain with no readable text, no logos, no watermark. Landscape orientation, 4:3 aspect ratio.
```

### 3. photo_ai02：木の机の上の水のボトル（縦長 3:4）
```
A realistic smartphone photo of a clear plastic water bottle with a blue cap, standing on a wooden desk with visible wood grain. Natural daylight from a window, a soft shadow on the desk, light reflections on the plastic. The whole bottle is fully in frame and does not touch the image edges. No label, no text, no logo, no watermark. Portrait orientation, 3:4 aspect ratio.
```

### 4. photo_ai03：タイルの床の植木鉢（縦長 3:4）
```
A realistic smartphone photo of a leafy green houseplant in a terracotta pot, placed on a light gray tiled floor in a room, seen from slightly above. Many thin overlapping leaves. Natural indoor light with a soft shadow. The whole plant and pot are fully in frame and do not touch the image edges. No text, no logo, no watermark. Portrait orientation, 3:4 aspect ratio.
```

### 5. photo_ai04：カーペットの上の本とマグカップ（横長 4:3）
```
A realistic smartphone photo taken from above of a closed hardcover book with a plain dark red cover and a red ceramic mug placed next to it, lying on a beige textured carpet. Two separate objects with a little space between them. Soft indoor light with gentle shadows. Both objects are fully in frame and do not touch the image edges. No text on the book, no logo, no watermark. Landscape orientation, 4:3 aspect ratio.
```

### 6. photo_ai05：木の机の上の段ボール箱（横長 4:3）
```
A realistic smartphone photo of a closed brown cardboard box sitting on a light brown wooden desk, so the box and the desk have similar colors. Seen from a slight angle so the top and one side are visible, a strip of plain brown tape on top. Natural light with a soft shadow. The whole box is fully in frame and does not touch the image edges. No printed text, no labels, no logo, no watermark. Landscape orientation, 4:3 aspect ratio.
```

### 7. photo_ai06：ソファの上のリュック（縦長 3:4）
```
A realistic smartphone photo of a navy blue backpack with a top carry handle, leaning upright on a gray fabric sofa. The backpack and the sofa have fairly similar dark colors. Soft indoor light. The whole backpack, including the handle loop, is fully in frame and does not touch the image edges. No brand, no text, no logo, no watermark. Portrait orientation, 3:4 aspect ratio.
```

### 8. photo_ai07：公園の並木道を歩く人（縦長 3:4）
```
A realistic smartphone photo of one person walking away from the camera along a tree-lined park path, seen from behind, full body visible from head to feet. Casual plain clothes, a small backpack. The background trees and path are slightly blurred. Daytime natural light. The whole person is fully in frame and does not touch the image edges. The face is not visible. No other people, no text, no logo, no watermark. Portrait orientation, 3:4 aspect ratio.
```

### 9. photo_ai08：カフェで座っている人（横長 4:3）
```
A realistic smartphone photo of one person sitting on a chair at a wooden table inside a cozy cafe, seen from the side and slightly behind, upper body and the chair visible, holding a cup. The cafe background is slightly blurred. Warm indoor light. The person is fully in frame and does not touch the image edges. The face is turned away and not recognizable. No other people, no text, no signs, no logo, no watermark. Landscape orientation, 4:3 aspect ratio.
```

## 保存のしかた
1. 生成された画像をダウンロードし、上の表の名前（例：`photo_ai01.png`）を付けて `eval\raw\` に置く。
   調整用の2枚（`object_ai06`・`photo_ai06`）だけは `eval\raw\tune\` に置く
2. この表の「作った AI」の欄に、使ったサービスの名前を書く
3. 次のコマンドで下ごしらえする
```
python -m segment.prepare eval\raw eval\images
python -m segment.prepare eval\raw\tune eval\tune
```
