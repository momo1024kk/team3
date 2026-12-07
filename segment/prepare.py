"""集めた写真を、評価用に下ごしらえして保存する（1枚につき1回だけ行う）。

- スマホの写真の向きを直す（OpenCV は読み込むときに向きの情報を使って回転してくれる）
- 長い辺が 1000px より大きければ 1000px に縮める（小さい画像はそのまま）
- 保存し直すことで、向きの情報や撮影場所などの情報（EXIF）を消す

使い方:
    python -m segment.prepare eval\\raw eval\\images
"""
import argparse
import re
from pathlib import Path

import cv2

LONG_SIDE = 1000
IMAGE_EXTS = (".png", ".jpg", ".jpeg")


def prepare(src, dst, long_side=LONG_SIDE):
    """1枚の画像を下ごしらえして dst に保存し、保存後の大きさ (幅, 高さ) を返す。"""
    img = cv2.imread(str(src))  # 向きの情報があれば、ここで正しい向きに回る
    if img is None:
        raise FileNotFoundError(src)
    h, w = img.shape[:2]
    scale = long_side / max(h, w)
    if scale < 1:
        # 縮めるときは INTER_AREA を使うと、ギザギザが出にくい
        img = cv2.resize(img, (round(w * scale), round(h * scale)), interpolation=cv2.INTER_AREA)
    Path(dst).parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(dst), img)
    return img.shape[1], img.shape[0]


def main():
    parser = argparse.ArgumentParser(description="写真の向きを直し、長い辺を1000pxにそろえる")
    parser.add_argument("src", help="集めた写真のフォルダ（例：eval/raw）")
    parser.add_argument("dst", help="保存先のフォルダ（eval/images か eval/tune）")
    args = parser.parse_args()

    for src in sorted(Path(args.src).iterdir()):
        if src.suffix.lower() not in IMAGE_EXTS:
            continue
        if not re.fullmatch(r"[A-Za-z0-9_]+", src.stem):
            print(f"とばしました：{src.name}（ファイル名は半角英数字と _ だけにしてください）")
            continue
        w, h = prepare(src, Path(args.dst) / src.name)
        print(f"{src.name}: {w}x{h}")


if __name__ == "__main__":
    main()
