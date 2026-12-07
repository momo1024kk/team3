"""集めた写真を、評価用に下ごしらえして保存する（1枚につき1回だけ行う）。

- スマホの写真の向きを直す（OpenCV は読み込むときに向きの情報を使って回転してくれる）
- 長い辺が 1000px より大きければ 1000px に縮める（小さい画像はそのまま）
- 保存し直すことで、向きの情報や撮影場所などの情報（EXIF）を消す

集めた写真は、全部 eval/raw/ に1つにまとめて置く。
名前が _tune で終わるもの（例：photo_ai_tune.jpg）は eval/tune/ に、それ以外は eval/images/ に入る。

使い方:
    python -m segment.prepare              # eval/raw/ の全部の画像
    python -m segment.prepare photo_cup01.jpg  # 1枚だけ
"""
import argparse
import re
from pathlib import Path

import cv2

EVAL = Path(__file__).resolve().parent.parent / "eval"
LONG_SIDE = 1000
IMAGE_EXTS = (".png", ".jpg", ".jpeg")


def destination(name):
    """画像の名前から、入れるフォルダ（eval/tune か eval/images）を決める"""
    folder = "tune" if Path(name).stem.endswith("_tune") else "images"
    return EVAL / folder / Path(name).name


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
    parser = argparse.ArgumentParser(description="写真の向きを直し、長い辺を1000pxにそろえて eval/ に入れる")
    parser.add_argument("names", nargs="*", help="eval/raw/ の中の画像の名前（省略すると全部）")
    args = parser.parse_args()

    raw = EVAL / "raw"
    if args.names:
        files = [raw / name for name in args.names]
    else:
        files = sorted(p for p in raw.iterdir() if p.suffix.lower() in IMAGE_EXTS)
    if not files:
        print(f"{raw} に画像がありません")
        return

    for src in files:
        if not re.fullmatch(r"[A-Za-z0-9_]+", src.stem):
            print(f"とばしました：{src.name}（ファイル名は半角英数字と _ だけにしてください）")
            continue
        dst = destination(src.name)
        w, h = prepare(src, dst)
        print(f"{src.name}: {w}x{h} → eval/{dst.parent.name}/")


if __name__ == "__main__":
    main()
