# 画像生成 AI で作った評価画像の記録

画像生成 AI で作った画像は、名前に `ai` を付ける（例：`object_ai_01.jpg`）。
どの AI に、どんなプロンプトで作ってもらったかをここに残す。正解のマスクは labelme で付ける。

## 共通の注意（プロンプトに入れてある）
- 物の全体が画面に入り、画像の端に接しない
- 文字・ロゴ・ブランド名・すかし（ウォーターマーク）を入れない
- スマホで撮ったような、自然な本物の写真に見えるようにする

生成された画像に文字やロゴが入っていたら、作り直してもらうか使わない。

## 白背景の物（object_ai）

| 名前 | 作った AI | プロンプト |
|---|---|---|
| object_ai_01 | Canva | 白い机の上の青いマグカップ（持ち手の穴）。本物の写真のような見た目、人・顔・ロゴ・文字なし |
| object_ai_02 | Canva | 白い紙の上の赤い持ち手のはさみ。本物の写真のような見た目、人・顔・ロゴ・文字なし |
| object_ai_03 | Canva | 白い机の上の白い陶器のお椀（背景と色が近い）。本物の写真のような見た目、人・顔・ロゴ・文字なし |
| object_ai_04 | Canva | 白い紙の上の鍵とコイン（2つの物）。本物の写真のような見た目、人・顔・ロゴ・文字なし |
| object_ai_05 | Canva | 白い机の上のしま模様の布の筆箱（影あり）。本物の写真のような見た目、人・顔・ロゴ・文字なし |
| object_ai_tune（調整用） | Gemini | 下のプロンプト 1 |

## 背景ありの写真（photo_ai）

| 名前 | 作った AI | プロンプト |
|---|---|---|
| photo_ai_01 | Gemini | 下のプロンプト 2 |
| photo_ai_02 | Gemini | 下のプロンプト 3 |
| photo_ai_03 | Gemini | 下のプロンプト 4 |
| photo_ai_04 | Gemini | 下のプロンプト 5 |
| photo_ai_05 | Gemini | 下のプロンプト 6 |
| photo_ai_tune（調整用） | Gemini | 下のプロンプト 7 |
| photo_ai_06（人） | Gemini | 下のプロンプト 8 |
| photo_ai_07（人） | Gemini | 下のプロンプト 9 |
| photo_ai_08（人） | RealVisXL V5.0 Lightning | 下のプロンプト 10 |
| photo_ai_09（人） | RealVisXL V5.0 Lightning | 下のプロンプト 11 |
| photo_ai_10（人） | RealVisXL V5.0 Lightning | 下のプロンプト 12 |

## ロゴ・図形・イラスト（logo_ai・shape_ai・illust_ai）

| 名前 | 作った AI | プロンプト |
|---|---|---|
| logo_ai_01 | ChatGPT | 研究内容を参考に大まかに指示（プロンプトの記録なし）。内容：赤・黄・青・紫・緑の帯が重なり合うロゴ |
| logo_ai_02 | ChatGPT | 研究内容を参考に大まかに指示（プロンプトの記録なし）。内容：青・オレンジ・黄・赤・水色の帯が組み合わさったロゴ |
| logo_ai_03 | ChatGPT | 研究内容を参考に大まかに指示（プロンプトの記録なし）。内容：歯車の中に円と葉のような形があるロゴ |
| shape_ai_01 | ChatGPT | 研究内容を参考に大まかに指示（プロンプトの記録なし）。内容：黒いふちの黄色い星 |
| shape_ai_02 | ChatGPT | 研究内容を参考に大まかに指示（プロンプトの記録なし）。内容：黒いふちのピンクのハート |
| illust_ai_01 | ChatGPT | 研究内容を参考に大まかに指示（プロンプトの記録なし）。内容：ピースをする茶色い髪の女の子 |
| illust_ai_02 | ChatGPT | 研究内容を参考に大まかに指示（プロンプトの記録なし）。内容：ピースをする緑のパーカーの男の子 |

## プロンプト（ChatGPT・Gemini などにそのまま貼る）

### 1. object_ai_tune：緑のガラスびん（縦長 3:4）
```
A realistic smartphone photo of a single empty green glass bottle standing upright on a plain white tabletop against a white wall. Soft natural window light from the left, a faint soft shadow, slight reflections on the glass. The whole bottle is fully in frame with some white space around it and does not touch the image edges. No label, no text, no logo, no watermark. Portrait orientation, 3:4 aspect ratio.
```

### 2. photo_ai_01：本棚の前のくまのぬいぐるみ（横長 4:3）
```
A realistic smartphone photo of a fluffy brown teddy bear sitting on a wooden shelf in front of a cluttered bookshelf full of colorful books. The bear is in sharp focus and the background books are slightly blurred. Indoor warm lighting. The whole bear is fully in frame and does not touch the image edges. The book spines are plain with no readable text, no logos, no watermark. Landscape orientation, 4:3 aspect ratio.
```

### 3. photo_ai_02：木の机の上の水のボトル（縦長 3:4）
```
A realistic smartphone photo of a clear plastic water bottle with a blue cap, standing on a wooden desk with visible wood grain. Natural daylight from a window, a soft shadow on the desk, light reflections on the plastic. The whole bottle is fully in frame and does not touch the image edges. No label, no text, no logo, no watermark. Portrait orientation, 3:4 aspect ratio.
```

### 4. photo_ai_03：タイルの床の植木鉢（縦長 3:4）
```
A realistic smartphone photo of a leafy green houseplant in a terracotta pot, placed on a light gray tiled floor in a room, seen from slightly above. Many thin overlapping leaves. Natural indoor light with a soft shadow. The whole plant and pot are fully in frame and do not touch the image edges. No text, no logo, no watermark. Portrait orientation, 3:4 aspect ratio.
```

### 5. photo_ai_04：カーペットの上の本とマグカップ（横長 4:3）
```
A realistic smartphone photo taken from above of a closed hardcover book with a plain dark red cover and a red ceramic mug placed next to it, lying on a beige textured carpet. Two separate objects with a little space between them. Soft indoor light with gentle shadows. Both objects are fully in frame and do not touch the image edges. No text on the book, no logo, no watermark. Landscape orientation, 4:3 aspect ratio.
```

### 6. photo_ai_05：木の机の上の段ボール箱（横長 4:3）
```
A realistic smartphone photo of a closed brown cardboard box sitting on a light brown wooden desk, so the box and the desk have similar colors. Seen from a slight angle so the top and one side are visible, a strip of plain brown tape on top. Natural light with a soft shadow. The whole box is fully in frame and does not touch the image edges. No printed text, no labels, no logo, no watermark. Landscape orientation, 4:3 aspect ratio.
```

### 7. photo_ai_tune：ソファの上のリュック（縦長 3:4）
```
A realistic smartphone photo of a navy blue backpack with a top carry handle, leaning upright on a gray fabric sofa. The backpack and the sofa have fairly similar dark colors. Soft indoor light. The whole backpack, including the handle loop, is fully in frame and does not touch the image edges. No brand, no text, no logo, no watermark. Portrait orientation, 3:4 aspect ratio.
```

### 8. photo_ai_06：公園の並木道を歩く人（縦長 3:4）
```
A realistic smartphone photo of one person walking away from the camera along a tree-lined park path, seen from behind, full body visible from head to feet. Casual plain clothes, a small backpack. The background trees and path are slightly blurred. Daytime natural light. The whole person is fully in frame and does not touch the image edges. The face is not visible. No other people, no text, no logo, no watermark. Portrait orientation, 3:4 aspect ratio.
```

### 9. photo_ai_07：カフェで座っている人（横長 4:3）
```
A realistic smartphone photo of one person sitting on a chair at a wooden table inside a cozy cafe, seen from the side and slightly behind, upper body and the chair visible, holding a cup. The cafe background is slightly blurred. Warm indoor light. The person is fully in frame and does not touch the image edges. The face is turned away and not recognizable. No other people, no text, no signs, no logo, no watermark. Landscape orientation, 4:3 aspect ratio.
```

### 10. photo_ai_08：グレーの壁の前に立つ女性の後ろ姿（縦長）
作り方：RealVisXL V5.0 Lightning（Hugging Face の SG161222/RealVisXL_V5.0_Lightning）、896x1152、6 ステップ、ガイダンスなし、シード 12。長い辺を 1000px に縮めた。生成後の修正：なし。
```
RAW photo, rear view of one adult woman standing and facing the wall, only the back of her head is visible, straight brown shoulder length hair, loose cream knit sweater, wide navy trousers, white sneakers, arms at her sides, plain light gray photo studio, soft light, full body in frame from head to feet with space around
```

### 11. photo_ai_09：公園の道に立つ男性の後ろ姿（縦長）
作り方：RealVisXL V5.0 Lightning（Hugging Face の SG161222/RealVisXL_V5.0_Lightning）、896x1152、6 ステップ、ガイダンスなし、シード 1。長い辺を 1000px に縮めた。生成後の修正：靴の模様がブランドのロゴに見えたので、白い無地に塗り直した。
```
RAW photo, full body back view of one adult man standing on a path in a sunny green park, seen from directly behind, facing away from the camera, short black hair, navy blue jacket, beige pants, sneakers, one hand on his hip, trees and a wooden bench in the blurred background, whole person in frame from head to feet with space around
```

### 12. photo_ai_10：白い壁の前に立つ、白いフードをかぶった人の後ろ姿（縦長）
作り方：RealVisXL V5.0 Lightning（Hugging Face の SG161222/RealVisXL_V5.0_Lightning）、896x1152、6 ステップ、ガイダンスなし、シード 11。長い辺を 1000px に縮めた。生成後の修正：なし。
```
RAW photo, rear view of one adult man standing and facing a plain white wall, hood of his white hoodie pulled up over his head, only his back is visible, black trousers, gray sneakers, small gray backpack, arms at his sides, bright white photo studio, soft light, full body in frame from head to feet with space around
```

## 保存のしかた
1. 生成された画像をダウンロードし、上の表の名前（例：`photo_ai_01.png`、調整用は `photo_ai_tune.png`）を付けて、全部 `eval\raw\` に置く
2. この表の「作った AI」の欄に、使ったサービスの名前を書く
3. 次のコマンドで下ごしらえする
```
python -m segment.prepare
```
