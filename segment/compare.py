"""④ 比較プログラム：A・B・C の切り抜きを同じ画像に通して、点数（IoU）と処理時間を比べる。担当：momo1024kk

やること:
  1. 方法ごとに eval/images/ の画像を切り抜き、output/masks/<方法名>/ に保存する（segment.run と同じ場所）
  2. 正解のマスク（eval/gt/）と比べて IoU を出す
  3. 表（output/compare/results.csv・summary.md）と、
     結果画像の一覧（output/compare/gallery_<種類>.png）を作る

IoU とは:
  「正解と結果の両方で物になっている面積」÷「どちらか片方でも物になっている面積」。
  100% ならぴったり同じ、0% なら全く重なっていない。

約束（docs/mask-contract.md の 7.）に合わせていること:
  - 正解がない画像や、クリック位置がない画像（SAM だけ）は「未評価」にして、平均に入れない
  - メインの点数は、各方法が出したマスクをそのまま採点する。
    keep_largest（一番大きい塊だけ残す）をかけた点数は「参考」として別の列に出す
  - 種類（shape・illust・object_gen・photo_ai・撮った写真 など）ごとに別の行にする（まぜて平均しない）
  - 物が複数ある画像は、全部の物を合わせた1枚のマスクで IoU を出す
    （8. の「案1」。班で決まったら見直す）

使い方:
    python -m segment.compare                  # segment/run.py の METHODS にある方法を全部
    python -m segment.compare classic rembg    # 方法を選ぶ
    python -m segment.compare --saved          # 切り抜き直さず、保存済みのマスクで採点だけする
"""
import argparse
import csv
import json
import statistics
import time
from pathlib import Path

import cv2
import numpy as np

from segment.postprocess import ROOT, check_mask, keep_largest, load_mask, save_mask
from segment.run import IMAGE_EXTS, METHODS, NEEDS_POINTS, load_method

GT_DIR = ROOT / "eval" / "gt"
OUT_DIR = ROOT / "output" / "compare"

# 表に並べる種類の順番（ここにない種類は最後に並ぶ）
GROUP_ORDER = ["shape", "illust", "object_gen", "photo_gen", "object_ai", "photo_ai",
               "object_real", "photo_real"]

# 一覧画像の1マスの高さ（px）
TILE_HEIGHT = 180


def group_of(name):
    """画像の名前から種類を決める。例：photo_ai_03.jpg → photo_ai、object_mug_01.jpg → object_real（撮った写真）"""
    parts = Path(name).stem.split("_")
    if parts[0] in ("shape", "illust"):
        return parts[0]
    if len(parts) >= 3 and parts[1] in ("gen", "ai"):
        return f"{parts[0]}_{parts[1]}"
    # gen でも ai でもないものは、自分たちで撮った写真
    return f"{parts[0]}_real"


def iou(mask, gt):
    """2つのマスク（物=255）の IoU を 0〜1 で返す。"""
    m = mask == 255
    g = gt == 255
    union = np.logical_or(m, g).sum()
    if union == 0:
        # どちらも物がない（全部背景）なら、一致しているとみなす
        return 1.0
    return float(np.logical_and(m, g).sum() / union)


def make_masks(method, files, points):
    """1つの方法で画像を切り抜いて保存し、{画像の名前: かかった秒数 or エラーの文} を返す。

    1枚目から動かない（準備ができていない）ときは、文字列 "準備できていない" を返す。"""
    try:
        make_mask = load_method(method)
    except ImportError as error:
        # ファイルを読み込む時点で、必要なライブラリがない（準備ができていない）
        print(f"  {method} は準備ができていないので飛ばします：{error}")
        return "準備できていない"
    times = {}
    for path in files:
        if method in NEEDS_POINTS and not points.get(path.name):
            continue  # クリック位置がない → 採点のときに「未評価」になる
        start = time.perf_counter()
        try:
            if method in NEEDS_POINTS:
                mask = make_mask(path, [tuple(p) for p in points[path.name]])
            else:
                mask = make_mask(path)
            seconds = time.perf_counter() - start
            check_mask(mask, cv2.imread(str(path)))
        except Exception as error:
            if not times:
                # 1枚目から動かないときは、ライブラリや重みの準備ができていないことが多い。
                # 約束 7. のとおり、準備の問題は失敗に数えず、この方法はまるごと「未評価」にする
                print(f"  {method} は準備ができていないので飛ばします：{error}")
                return "準備できていない"
            # 2枚目以降の失敗は、その画像だけ「エラー」にして、ほかの画像は続ける
            times[path.name] = f"エラー：{error}"
            print(f"  {path.name}: {times[path.name]}")
            continue
        save_mask(mask, method, path)
        times[path.name] = seconds
    return times


def score(method, path, gt, times, points):
    """1枚・1つの方法を採点して、表の1行（辞書）を返す。"""
    row = {"画像": path.name, "種類": group_of(path.name), "方法": method,
           "状態": "", "IoU": "", "IoU_参考": "", "秒": "", "メモ": ""}
    if times == "準備できていない":
        row["状態"], row["メモ"] = "未評価", "この方法の準備ができていない"
        return row, None
    result = times.get(path.name) if times is not None else None
    if isinstance(result, str):
        row["状態"], row["メモ"] = "エラー", result
        return row, None
    if gt is None:
        row["状態"], row["メモ"] = "未評価", "正解のマスクがない"
        return row, None
    if method in NEEDS_POINTS and not points.get(path.name):
        # クリック位置がない画像は、前のマスクが残っていても採点しない（--saved のときも同じ）
        row["状態"], row["メモ"] = "未評価", "クリック位置がない"
        return row, None
    try:
        mask = load_mask(method, path)
    except FileNotFoundError:
        row["状態"], row["メモ"] = "未評価", "マスクが保存されていない"
        return row, None
    row["状態"] = "採点"
    row["IoU"] = round(iou(mask, gt), 4)
    row["IoU_参考"] = round(iou(keep_largest(mask), gt), 4)
    if isinstance(result, float):
        row["秒"] = round(result, 3)
    return row, mask


def overlay(image, mask, gt):
    """結果の見やすい画像を作る。緑＝正しく物、赤＝余計に物にした、青＝物なのに取れなかった。"""
    out = (image * 0.45).astype(np.uint8)  # 元の画像を暗くして、色を目立たせる
    m, g = mask == 255, gt == 255
    for area, color in ((m & g, (0, 200, 0)), (m & ~g, (0, 0, 255)), (~m & g, (255, 80, 0))):
        out[area] = (out[area] * 0.4 + np.array(color) * 0.6).astype(np.uint8)
    return out


def tile(picture, text):
    """一覧の1マス：高さをそろえて、上に文字を書く（OpenCV は日本語を書けないので英数字だけ）。"""
    if picture.ndim == 2:
        picture = cv2.cvtColor(picture, cv2.COLOR_GRAY2BGR)
    h, w = picture.shape[:2]
    picture = cv2.resize(picture, (round(w * TILE_HEIGHT / h), TILE_HEIGHT))
    header = np.full((24, picture.shape[1], 3), 255, np.uint8)
    cv2.putText(header, text, (4, 17), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 1, cv2.LINE_AA)
    return np.vstack([header, picture])


def join_row(tiles):
    """マスを横に並べる（すき間は白）。"""
    gap = np.full((tiles[0].shape[0], 6, 3), 255, np.uint8)
    parts = []
    for t in tiles:
        parts += [t, gap]
    return np.hstack(parts[:-1])


def save_gallery(group, rows_of_tiles):
    """種類ごとに、1枚の画像に縦に並べて保存する。"""
    width = max(r.shape[1] for r in rows_of_tiles)
    padded = [np.hstack([r, np.full((r.shape[0], width - r.shape[1], 3), 255, np.uint8)])
              for r in rows_of_tiles]
    legend = np.full((26, width, 3), 255, np.uint8)
    cv2.putText(legend, "green = correct   red = extra   blue = missing", (4, 18),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 1, cv2.LINE_AA)
    gap = np.full((8, width, 3), 255, np.uint8)
    stacked = [legend]
    for r in padded:
        stacked += [gap, r]
    out = OUT_DIR / f"gallery_{group}.png"
    cv2.imwrite(str(out), np.vstack(stacked))
    return out


def percent(values):
    return f"{statistics.mean(values) * 100:.1f}%" if values else "－"


def summary_table(rows, methods):
    """種類 × 方法の表（Markdown）を作る。"""
    groups = sorted({r["種類"] for r in rows},
                    key=lambda g: (GROUP_ORDER.index(g) if g in GROUP_ORDER else 99, g))
    lines = ["| 種類 | " + " | ".join(methods) + " |",
             "|---|" + "---|" * len(methods)]
    for group in groups:
        cells = []
        for method in methods:
            mine = [r for r in rows if r["種類"] == group and r["方法"] == method]
            done = [r for r in mine if r["状態"] == "採点"]
            cell = f"{percent([r['IoU'] for r in done])}（参考 {percent([r['IoU_参考'] for r in done])}）"
            cell += f" {len(done)}枚"
            skipped = len(mine) - len(done)
            if skipped:
                cell += f"・未評価/エラー {skipped}枚"
            cells.append(cell)
        lines.append(f"| {group} | " + " | ".join(cells) + " |")
    # 処理時間：1枚目はモデルの読み込みが入って遅くなるので、真ん中の値（中央値）を出す
    times = []
    for method in methods:
        secs = [r["秒"] for r in rows if r["方法"] == method and r["秒"] != ""]
        times.append(f"{statistics.median(secs):.2f}秒" if secs else "－")
    lines.append("| 1枚の処理時間（中央値） | " + " | ".join(times) + " |")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description="切り抜き方を、同じ画像・同じ正解で比べる")
    parser.add_argument("methods", nargs="*", help="比べる方法の名前（省略すると全部）")
    parser.add_argument("--saved", action="store_true", help="切り抜き直さず、保存済みのマスクで採点する")
    parser.add_argument("--dir", default="eval/images", help="画像のフォルダ（既定：eval/images）")
    args = parser.parse_args()

    methods = args.methods or list(METHODS)
    unknown = [m for m in methods if m not in METHODS]
    if unknown:
        parser.error(f"知らない方法です：{unknown}（使えるのは {list(METHODS)}）")

    folder = ROOT / args.dir
    files = sorted(p for p in folder.iterdir() if p.suffix.lower() in IMAGE_EXTS)
    points = json.loads((ROOT / "eval" / "points.json").read_text(encoding="utf-8"))

    # 1. 切り抜く（--saved のときは飛ばす）
    all_times = {}
    for method in methods:
        if args.saved:
            all_times[method] = None
            continue
        print(f"{method} で切り抜いています…")
        all_times[method] = make_masks(method, files, points)

    # 2. 採点して、3. 一覧画像のマスを作る
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    rows = []
    gallery = {}
    for path in files:
        gt_path = GT_DIR / (path.stem + ".png")
        gt = cv2.imread(str(gt_path), cv2.IMREAD_GRAYSCALE) if gt_path.exists() else None
        image = cv2.imread(str(path))
        tiles = [tile(image, path.stem), tile(gt if gt is not None else np.zeros(image.shape[:2], np.uint8),
                                              "answer" if gt is not None else "no answer")]
        for method in methods:
            row, mask = score(method, path, gt, all_times[method], points)
            rows.append(row)
            if mask is None:
                tiles.append(tile(np.full(image.shape, 200, np.uint8), f"{method}: -"))
            else:
                tiles.append(tile(overlay(image, mask, gt), f"{method}: {row['IoU'] * 100:.1f}%"))
        if gt is not None:  # 正解がない画像は一覧に入れない
            gallery.setdefault(group_of(path.name), []).append(join_row(tiles))

    # 表を保存する（csv は Excel で開けるように BOM 付き）
    csv_path = OUT_DIR / "results.csv"
    with csv_path.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    table = summary_table(rows, methods)
    note = ("数字は IoU の平均（各方法のマスクをそのまま採点）。"
            "（参考）は keep_largest をかけたあとの点数。\n"
            "SAM2 だけは、決まったクリック位置（eval/points.json）を受け取って切り抜いている。\n")
    (OUT_DIR / "summary.md").write_text(f"# 切り抜きの比較\n\n{note}\n{table}\n", encoding="utf-8")
    print()
    print(table)
    print()

    for group, rows_of_tiles in gallery.items():
        save_gallery(group, rows_of_tiles)
    print(f"結果を {OUT_DIR} に保存しました（results.csv・summary.md・gallery_*.png）")


if __name__ == "__main__":
    main()
