"""labelme の保存ファイル（eval/labels/*.json）から、正解のマスクとクリック位置を作る。

- 正解のマスク：eval/gt/<画像の名前>.png（物=255・背景=0、元の画像と同じ大きさ）
- クリック位置：eval/points.json に書き足す（ほかの画像の分は消さない）

使い方:
    python eval/make_gt_masks.py                 # eval/labels/ の全部
    python eval/make_gt_masks.py photo_ai_01     # 1枚だけ（拡張子なしの名前）

labelme のラベル:
    object … 物のふち（物が複数あるときは1つずつ囲む）
    hole   … 穴のふち
    click  … SAM でクリックする位置（点）。物1つにつき1点

形は labelme に保存された順に塗る。object は白、hole は黒で塗るので、
「穴の中にある物」は、穴を囲んだあとで囲むこと。
"""
import json
import sys
from pathlib import Path

import cv2
import numpy as np

EVAL = Path(__file__).resolve().parent
LABELS = {"object", "hole", "click"}
IMAGE_EXTS = (".png", ".jpg", ".jpeg")


def find_image(stem):
    """画像の名前（拡張子なし）から、eval/images か eval/tune にある画像を探す"""
    for folder in ("images", "tune"):
        for ext in IMAGE_EXTS:
            path = EVAL / folder / (stem + ext)
            if path.exists():
                return path
    return None


def shape_mask(shape, size):
    """labelme の形1つを、白(255)で塗ったマスクにする。塗れない形なら None"""
    h, w = size
    m = np.zeros((h, w), np.uint8)
    pts = np.array(shape["points"], dtype=float)
    kind = shape.get("shape_type", "polygon")
    if kind == "polygon" and len(pts) >= 3:
        cv2.fillPoly(m, [np.round(pts).astype(np.int32)], 255)
    elif kind == "rectangle" and len(pts) == 2:
        (x1, y1), (x2, y2) = np.round(pts).astype(int)
        cv2.rectangle(m, (min(x1, x2), min(y1, y2)), (max(x1, x2), max(y1, y2)), 255, -1)
    elif kind == "circle" and len(pts) == 2:
        # labelme の円は (中心, ふちの1点) で保存される
        center = tuple(np.round(pts[0]).astype(int))
        radius = int(round(np.linalg.norm(pts[1] - pts[0])))
        cv2.circle(m, center, radius, 255, -1)
    else:
        return None
    return m


def convert(data, size):
    """labelme の中身（辞書）から (正解のマスク, クリック位置, 注意のリスト) を作る"""
    h, w = size
    gt = np.zeros((h, w), np.uint8)
    clicks, warnings = [], []
    for i, shape in enumerate(data.get("shapes", [])):
        label = shape.get("label")
        if label not in LABELS:
            warnings.append(f"{i + 1}番目の形のラベル「{label}」は使えません（object・hole・click のどれか）")
            continue
        if label == "click":
            if shape.get("shape_type") != "point":
                warnings.append(f"{i + 1}番目の click が点ではありません（点で打ってください）")
                continue
            x, y = np.round(shape["points"][0]).astype(int)
            clicks.append([int(np.clip(x, 0, w - 1)), int(np.clip(y, 0, h - 1))])
            continue
        m = shape_mask(shape, size)
        if m is None:
            warnings.append(f"{i + 1}番目の {label} は、多角形・四角・円のどれでもないので使いませんでした")
            continue
        gt[m > 0] = 255 if label == "object" else 0

    if not gt.any():
        warnings.append("object が1つもありません")
    if not clicks:
        warnings.append("click が1つもありません")
    for x, y in clicks:
        if gt[y, x] == 0:
            warnings.append(f"click ({x}, {y}) が物の上にありません")
    return gt, clicks, warnings


def write_points(points):
    """points.json を、1枚につき1行の形で書き直す（差分が見やすくなる）"""
    lines = [f'  "{k}": {json.dumps(v)}' for k, v in sorted(points.items())]
    (EVAL / "points.json").write_text("{\n" + ",\n".join(lines) + "\n}\n", encoding="utf-8")


def main():
    names = sys.argv[1:]
    label_files = ([EVAL / "labels" / (n + ".json") for n in names] if names
                   else sorted((EVAL / "labels").glob("*.json")))
    if not label_files:
        print("eval/labels/ に labelme の保存ファイルがありません")
        return

    points_path = EVAL / "points.json"
    points = json.loads(points_path.read_text(encoding="utf-8")) if points_path.exists() else {}
    (EVAL / "gt").mkdir(exist_ok=True)
    problems = 0

    for label_file in label_files:
        image = find_image(label_file.stem)
        if image is None:
            print(f"× {label_file.name}：同じ名前の画像が eval/images にも eval/tune にもありません")
            problems += 1
            continue
        h, w = cv2.imread(str(image)).shape[:2]
        data = json.loads(label_file.read_text(encoding="utf-8"))
        if (data.get("imageHeight"), data.get("imageWidth")) != (h, w):
            print(f"× {label_file.name}：画像の大きさが labelme の記録と違います"
                  f"（下ごしらえの前の画像に付けた可能性があります）")
            problems += 1
            continue

        gt, clicks, warnings = convert(data, (h, w))
        cv2.imwrite(str(EVAL / "gt" / (label_file.stem + ".png")), gt)
        points[image.name] = clicks
        mark = "△" if warnings else "○"
        print(f"{mark} {image.parent.name}/{image.name}: 物の割合 {(gt > 0).mean() * 100:.1f}%"
              f" クリック {len(clicks)}点")
        for message in warnings:
            print(f"    - {message}")
        problems += bool(warnings)

    write_points(points)
    print(f"正解のマスクを eval/gt/ に、クリック位置を eval/points.json に保存しました"
          f"（注意があったファイル：{problems}）")


if __name__ == "__main__":
    main()
