"""切り抜いたマスクから点を出す案（segment/points.py の A〜E）を比べる。担当：momo1024kk

やること:
  1. 方法（classic・rembg など）ごとに、保存してあるマスク（output/masks/<方法名>/）を読む
     （先に python -m segment.run <方法名> でマスクを作っておく）
  2. 案ごとに、そのマスクから点を出す
  3. 同じ案で「正解のマスク」（eval/gt/）からも点を出し、これを「正解の点」とする
  4. 2 と 3 の点がどれだけ一致するかを数え、表と、点を描いた一覧画像を作る

「一致」とは:
  同じラベル（top・vertex など）で、距離が「正解の物を囲む四角の対角線の長さ × 3%」以内のこと。
  （docs/mask-contract.md の 8.「比較2-1」の案に合わせた。班で決まったら見直す）
  1つの正解の点には、1つの点しか一致させない（近いものから順に組にする）。

  - 当たり率（適合率）：出した点のうち、正解の点と一致した割合。低いと、余計な点が多い
  - 拾えた率（再現率）：正解の点のうち、出した点と一致した割合。低いと、点が足りない・ずれている
  - F値：上の2つをまとめた点数（2つの調和平均）
  - 点の数：1枚あたりに出た点の数。多すぎるとスナップ先だらけになって使いにくい

注意:
  正解の点も同じ案で出すので、この点数は「切り抜きが少しずれても、同じ点が出るか（ぶれにくさ）」を表す。
  その点がスナップに役立つかは、点の数と一覧画像を見て判断する。

使い方:
    python -m segment.points_eval                    # classic と rembg、eval/images/ の全画像
    python -m segment.points_eval rembg              # 方法を選ぶ
    python -m segment.points_eval --dir eval/tune    # 調整用の画像で試す（調整する値はこちらで決める）
"""
import argparse
import csv
import time
from pathlib import Path

import cv2
import numpy as np

from segment.compare import GROUP_ORDER, group_of
from segment.points import PLANS
from segment.postprocess import ROOT, load_mask
from segment.run import IMAGE_EXTS

GT_DIR = ROOT / "eval" / "gt"
OUT_DIR = ROOT / "output" / "points"

# 「同じ点」とみなす距離（正解の物を囲む四角の対角線に対する割合）
MATCH_RATIO = 0.03

# 一覧画像の1マスの高さ（px）
TILE_HEIGHT = 200

# ラベルごとの色 (B, G, R)。main.py の STYLES と同じ色に、案B〜Eで増えたラベルを足した
COLORS = {
    "top": (0, 0, 255),
    "bottom": (255, 0, 0),
    "left": (0, 200, 0),
    "right": (0, 200, 255),
    "vertex": (255, 0, 255),
    "concavity": (255, 255, 0),
    "corner": (0, 128, 255),
    "center": (255, 255, 255),
}


def match_tolerance(gt):
    """正解の物を囲む四角の対角線 × MATCH_RATIO（px）を返す。"""
    ys, xs = np.nonzero(gt == 255)
    if len(xs) == 0:
        return 0.0
    diagonal = np.hypot(xs.max() - xs.min() + 1, ys.max() - ys.min() + 1)
    return float(diagonal * MATCH_RATIO)


def count_matches(found, answer, tolerance):
    """同じラベルで tolerance 以内にある点を、近い組から1対1で数える。一致した数を返す。"""
    matched = 0
    for label, answer_pts in answer.items():
        found_pts = found.get(label, [])
        if not found_pts or not answer_pts:
            continue
        pairs = []
        for i, (fx, fy) in enumerate(found_pts):
            for j, (ax, ay) in enumerate(answer_pts):
                d = np.hypot(fx - ax, fy - ay)
                if d <= tolerance:
                    pairs.append((d, i, j))
        used_f, used_a = set(), set()
        for _, i, j in sorted(pairs):
            if i not in used_f and j not in used_a:
                used_f.add(i)
                used_a.add(j)
                matched += 1
    return matched


def n_points(features):
    return sum(len(pts) for pts in features.values())


def rate(a, b):
    """a ÷ b を返す（b が 0 のときは空欄）。"""
    return a / b if b else None


def f_value(precision, recall):
    if precision is None or recall is None or precision + recall == 0:
        return None if precision is None or recall is None else 0.0
    return 2 * precision * recall / (precision + recall)


def percent(value):
    return "－" if value is None else f"{value * 100:.1f}%"


def draw_tile(image, mask, found, answer, title):
    """元の画像を暗くして、マスクのふち（緑）・正解の点（白い輪）・出した点（色つきの丸）を描く。"""
    scale = TILE_HEIGHT / image.shape[0]
    size = (max(1, int(image.shape[1] * scale)), TILE_HEIGHT)
    tile = (cv2.resize(image, size) * 0.45).astype(np.uint8)
    small = cv2.resize(mask, size, interpolation=cv2.INTER_NEAREST)
    edges, _ = cv2.findContours(small, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    cv2.drawContours(tile, edges, -1, (0, 160, 0), 1)
    for pts in answer.values():
        for x, y in pts:
            cv2.circle(tile, (int(x * scale), int(y * scale)), 7, (255, 255, 255), 1)
    for label, pts in found.items():
        for x, y in pts:
            cv2.circle(tile, (int(x * scale), int(y * scale)), 4, COLORS.get(label, (128, 128, 128)), -1)
    cv2.rectangle(tile, (0, 0), (size[0], 22), (0, 0, 0), -1)
    cv2.putText(tile, title, (4, 16), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
    return tile


def save_gallery(rows, path):
    """1行 = 1枚の画像、1列 = 1つの案 の一覧画像を JPEG で保存する。"""
    if not rows:
        return
    width = max(sum(t.shape[1] for t in row) + 4 * (len(row) - 1) for row in rows)
    canvas = []
    for row in rows:
        line = np.full((TILE_HEIGHT, width, 3), 255, np.uint8)
        x = 0
        for tile in row:
            line[:, x:x + tile.shape[1]] = tile
            x += tile.shape[1] + 4
        canvas += [line, np.full((4, width, 3), 255, np.uint8)]
    legend = np.full((26, width, 3), 255, np.uint8)
    cv2.putText(legend, "white ring = point from answer mask   dot = point from cut-out mask   "
                "green line = cut-out edge", (4, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 1)
    path.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(path), np.vstack([legend] + canvas), [cv2.IMWRITE_JPEG_QUALITY, 80])


def evaluate(methods, folder, plans=PLANS, out_dir=OUT_DIR, gallery=True):
    """全部の組み合わせを採点して、表の行（辞書）のリストを返す。"""
    files = sorted(p for p in folder.iterdir() if p.suffix.lower() in IMAGE_EXTS)
    rows = []
    for method in methods:
        tiles = {}
        for path in files:
            gt_path = GT_DIR / (path.stem + ".png")
            gt = cv2.imread(str(gt_path), cv2.IMREAD_GRAYSCALE)
            try:
                mask = load_mask(method, path)
            except FileNotFoundError:
                print(f"  {method} {path.name}: マスクがない（先に python -m segment.run {method} を実行）")
                continue
            if gt is None:
                print(f"  {path.name}: 正解のマスクがないので飛ばします")
                continue
            image = cv2.imread(str(path))
            tolerance = match_tolerance(gt)
            for name, plan in plans.items():
                answer = plan(gt)
                start = time.perf_counter()
                found = plan(mask)
                seconds = time.perf_counter() - start
                rows.append({
                    "画像": path.name, "種類": group_of(path.name), "方法": method, "案": name,
                    "一致": count_matches(found, answer, tolerance),
                    "出した点": n_points(found), "正解の点": n_points(answer),
                    "秒": round(seconds, 4),
                })
                tiles.setdefault(group_of(path.name), {}).setdefault(path.name, []).append(
                    draw_tile(image, mask, found, answer, f"{path.stem}  plan {name}"))
        if gallery:
            for group, by_image in tiles.items():
                save_gallery(list(by_image.values()), out_dir / f"gallery_{method}_{group}.jpg")
    return rows


def summarize(rows):
    """種類・方法・案ごとに合計して、{(種類, 方法, 案): 数字の辞書} を返す。"""
    table = {}
    for r in rows:
        key = (r["種類"], r["方法"], r["案"])
        t = table.setdefault(key, {"一致": 0, "出した点": 0, "正解の点": 0, "枚数": 0})
        for k in ("一致", "出した点", "正解の点"):
            t[k] += r[k]
        t["枚数"] += 1
    for t in table.values():
        t["当たり率"] = rate(t["一致"], t["出した点"])
        t["拾えた率"] = rate(t["一致"], t["正解の点"])
        t["F値"] = f_value(t["当たり率"], t["拾えた率"])
        t["点の数"] = t["出した点"] / t["枚数"]
        t["正解の点の数"] = t["正解の点"] / t["枚数"]
    return table


def write_outputs(rows, out_dir=OUT_DIR):
    out_dir.mkdir(parents=True, exist_ok=True)
    with open(out_dir / "results.csv", "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    table = summarize(rows)
    groups = sorted({k[0] for k in table},
                    key=lambda g: GROUP_ORDER.index(g) if g in GROUP_ORDER else len(GROUP_ORDER))
    methods = sorted({k[1] for k in table})
    plans = sorted({k[2] for k in table})
    lines = ["# 切り抜いたマスクから点を出す案の比較", "",
             "各マスの数字は「F値（1枚あたりの点の数）」。F値は、正解のマスクから同じ案で出した点と、",
             f"どれだけ一致するか（同じラベルで、物を囲む四角の対角線の {MATCH_RATIO:.0%} 以内）。", ""]
    for method in methods:
        lines += [f"## {method}", "", "| 種類 | " + " | ".join(f"案{p}" for p in plans) + " |",
                  "|---|" + "---|" * len(plans)]
        for group in groups:
            cells = []
            for p in plans:
                t = table.get((group, method, p))
                cells.append("－" if t is None else f"{percent(t['F値'])}（{t['点の数']:.1f}点）")
            lines.append(f"| {group} | " + " | ".join(cells) + " |")
        lines.append("")
    # 正解のマスク（切り抜きが完ぺきなとき）でも、点がいくつ出るか。多すぎる案はスナップに使いにくい
    lines += ["## 正解のマスクから出した点の数（1枚あたり）", "",
              "切り抜きが完ぺきでも点がいくつ出るか。方法によらず同じ。", "",
              "| 種類 | " + " | ".join(f"案{p}" for p in plans) + " |", "|---|" + "---|" * len(plans)]
    for group in groups:
        cells = []
        for p in plans:
            t = table.get((group, methods[0], p))
            cells.append("－" if t is None else f"{t['正解の点の数']:.1f}点")
        lines.append(f"| {group} | " + " | ".join(cells) + " |")
    lines.append("")
    (out_dir / "summary.md").write_text("\n".join(lines), encoding="utf-8")
    return out_dir / "summary.md"


def main():
    parser = argparse.ArgumentParser(description="マスクから点を出す案（A〜E）を比べる")
    parser.add_argument("methods", nargs="*", default=["classic", "rembg"], help="切り抜き方の名前")
    parser.add_argument("--dir", default="eval/images", help="画像のフォルダ（既定：eval/images）")
    args = parser.parse_args()
    rows = evaluate(args.methods, ROOT / args.dir)
    if not rows:
        print("採点できる画像がありませんでした")
        return
    summary = write_outputs(rows)
    print(summary.read_text(encoding="utf-8"))
    print(f"結果を {OUT_DIR.relative_to(ROOT)} に保存しました")


if __name__ == "__main__":
    main()
