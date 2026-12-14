"""ある方法で eval/images/ の全画像を切り抜き、output/masks/<方法名>/ に保存する。

使い方:
    python -m segment.run classic                  # A で eval/images/ の全画像
    python -m segment.run classic photo_cup01.jpg  # 1枚だけ
    python -m segment.run classic --dir images     # 別のフォルダ（例：用意してある6図形）
"""
import argparse
import importlib
import json
import time
from pathlib import Path

import cv2

from segment.postprocess import ROOT, check_mask, save_mask

# 方法名 → "ファイル:関数名"。新しい方法を作ったら、ここに1行足す。
# 使うときに初めて読み込むので、rembg や torch を入れていない人でも classic は動く。
METHODS = {
    "classic": "segment.classic:mask_classic",
    # "rembg": "segment.rembg_mask:mask_rembg",
    "sam2": "segment.sam_mask:mask_sam2",
}

# クリック位置（eval/points.json）を受け取る方法
NEEDS_POINTS = {"sam2"}

IMAGE_EXTS = (".png", ".jpg", ".jpeg")


def load_method(name):
    """方法名から、マスクを作る関数を取り出す。"""
    module_name, func_name = METHODS[name].split(":")
    return getattr(importlib.import_module(module_name), func_name)


def main():
    parser = argparse.ArgumentParser(description="切り抜きのマスクを作って保存する")
    parser.add_argument("method", choices=sorted(METHODS), help="切り抜き方の名前")
    parser.add_argument("names", nargs="*", help="画像の名前（省略すると全部）")
    parser.add_argument("--dir", default="eval/images", help="画像のフォルダ（既定：eval/images）")
    args = parser.parse_args()

    folder = ROOT / args.dir
    if args.names:
        files = [folder / name for name in args.names]
    else:
        files = sorted(p for p in folder.iterdir() if p.suffix.lower() in IMAGE_EXTS)
    if not files:
        print(f"{folder} に画像がありません")
        return

    make_mask = load_method(args.method)
    points = {}
    if args.method in NEEDS_POINTS:
        points = json.loads((ROOT / "eval" / "points.json").read_text(encoding="utf-8"))

    for path in files:
        start = time.perf_counter()
        if args.method in NEEDS_POINTS:
            image_points = points.get(path.name)
            if not image_points:
                print(f"{path.name}: 未評価（クリック位置が未登録）")
                continue
            mask = make_mask(path, image_points)
        else:
            mask = make_mask(path)
        seconds = time.perf_counter() - start
        # 約束の形になっているか確かめてから保存する
        check_mask(mask, cv2.imread(str(path)))
        out = save_mask(mask, args.method, path)
        white = (mask == 255).mean() * 100
        print(f"{path.name}: {seconds:.2f}秒 物の割合 {white:.1f}% → {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
