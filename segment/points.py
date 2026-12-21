"""切り抜いたマスクから、スナップに使う点を出す方法の案（A〜E）。担当：momo1024kk

今の約束（docs/mask-contract.md の 6.）では、マスクを今の検出（上下左右・頂点・くぼみ）に
そのまま通すことになっている（案A）。写真やイラストでは点が多すぎたり、物が1つしか使われなかったり
しそうなので、ほかの出し方（案B〜E）を試すために作った。まだ班で決まった方法ではない。

どの案も plan_〇(mask) -> {ラベル: [(x, y), ...]} の形で、座標は int。
mask は約束の形（物=255・背景=0、uint8、白黒1チャンネル）。物がないときは空の辞書 {} を返す。

  案A：今のまま。一番大きい物の輪郭を、今の検出にそのまま通す
  案B：物にぴったり合う四角の9点（角4つ・辺の真ん中4つ・真ん中1つ）
  案C：一番大きい物の上下左右と、重心（物の重さの中心）だけ（近くに並んだ同じラベルの点は1つにまとめる）
  案D：ふちをなめらかにしてから今の検出に通し、頂点とくぼみは十分に鋭いものだけ残す
  案E：物が複数あるとき、物ごとに案Cの点を出す（今後の案。今の操作案では、確定するのは物が1つのときだけ）

ほかの人の担当ファイル（features/ の中）は変えずに、detect() を呼び出すだけにしている。
"""
import cv2
import numpy as np

from features import concavity, edges_vertices, extremes
from features.preprocess import find_shapes

# --- 調整する値（eval/tune/ の調整用の画像だけで決めた。採点用の画像では決めていない） ---
# 案D：ふちをならす強さ。物の大きさ（面積の平方根）に対する割合
SMOOTH_RATIO = 0.02
# 案D：これより鋭い（とがり具合が大きい）頂点・くぼみだけを残す（0〜180）
MIN_SHARPNESS = 30
# 案D：残す頂点・くぼみの数の上限（鋭いものから残す）。星の10個の角が残るように 12 にした
MAX_VERTEX = 12
MAX_CONCAVITY = 6
# 案C・D・E：同じラベルの点がこの距離（物を囲む四角の対角線に対する割合）より近いときは1つにまとめる
# （写真のふちが少しギザギザだと、平らな下の辺に「一番下の点」がいくつも出るため）
MERGE_RATIO = 0.1
# 案E：一番大きい物の、この割合より小さい塊はゴミとみなして点を出さない
MIN_PART_RATIO = 0.05

# 鋭さを測るとき、輪郭に沿って前後どれだけ離れた点と比べるか（周りの長さに対する割合）
SHARP_STEP_RATIO = 0.02


def _empty():
    return {}


def _objects(mask):
    """マスクの中の物の輪郭を、大きい順に返す（小さすぎるゴミは find_shapes が除く）。"""
    return sorted(find_shapes(mask), key=cv2.contourArea, reverse=True)


def _to_int(features):
    """座標を Python の int にそろえる（NumPy の整数が混ざらないように）。"""
    return {label: [(int(x), int(y)) for x, y in pts] for label, pts in features.items()}


def _detect_all(contour):
    """今の検出（上下左右・頂点・くぼみ）を1つの輪郭に通す。"""
    features = {}
    for detector in (extremes, edges_vertices, concavity):
        features.update(detector.detect(contour))
    return features


def _centroid(contour):
    """輪郭で囲まれた部分の重心（重さの中心）を返す。"""
    m = cv2.moments(contour)
    if m["m00"] == 0:
        # 面積が 0（線だけ）のときは、点の平均で代わりにする
        x, y = contour.reshape(-1, 2).mean(axis=0)
        return (int(round(x)), int(round(y)))
    return (int(round(m["m10"] / m["m00"])), int(round(m["m01"] / m["m00"])))


def merge_close(features, contour, score=None):
    """同じラベルで近くにある点を、1つにまとめる。

    score を渡さないときは、並んだ点の真ん中の1つを残す。
    score（点 → 数）を渡したときは、まとめた中で score が一番大きい点を残す。"""
    _, _, w, h = cv2.boundingRect(contour)
    limit = np.hypot(w, h) * MERGE_RATIO
    merged = {}
    for label, pts in features.items():
        groups = []
        for p in pts:
            for group in groups:
                if any(np.hypot(p[0] - q[0], p[1] - q[1]) <= limit for q in group):
                    group.append(p)
                    break
            else:
                groups.append([p])
        if score is None:
            merged[label] = [g[len(g) // 2] for g in groups]
        else:
            merged[label] = [max(g, key=score) for g in groups]
    return merged


def sharpness(contour, point):
    """輪郭上の点の「とがり具合」を 0〜180 で返す（大きいほど鋭い）。

    点の前後で、輪郭に沿って少し離れた2点を結んだときの角度を測る。
    まっすぐなら角度 180 度 → とがり具合 0、針のように折り返すと 180 に近づく。"""
    pts = contour.reshape(-1, 2).astype(np.float64)
    n = len(pts)
    if n < 3:
        return 0.0
    # point に一番近い輪郭上の点を探す
    i = int(np.argmin(np.sum((pts - np.asarray(point, np.float64)) ** 2, axis=1)))
    k = max(3, int(cv2.arcLength(contour, True) * SHARP_STEP_RATIO))
    k = min(k, max(1, n // 3))
    a = pts[(i - k) % n] - pts[i]
    b = pts[(i + k) % n] - pts[i]
    norm = np.linalg.norm(a) * np.linalg.norm(b)
    if norm == 0:
        return 0.0
    angle = np.degrees(np.arccos(np.clip(np.dot(a, b) / norm, -1.0, 1.0)))
    return float(180.0 - angle)


def smooth_contour(contour, shape):
    """1つの物の輪郭をぼかしてから2値に戻し、なめらかになった輪郭を返す。"""
    single = np.zeros(shape, np.uint8)
    cv2.drawContours(single, [contour], -1, 255, cv2.FILLED)
    size = int(np.sqrt(cv2.contourArea(contour)) * SMOOTH_RATIO)
    size = max(3, size | 1)  # ぼかしの大きさは 3 以上の奇数にする
    blurred = cv2.GaussianBlur(single, (size, size), 0)
    _, single = cv2.threshold(blurred, 127, 255, cv2.THRESH_BINARY)
    objects = _objects(single)
    # ぼかしで消えてしまったら、元の輪郭を使う
    return objects[0] if objects else contour


def plan_a(mask):
    """案A：今のまま。一番大きい物を、今の検出にそのまま通す（今の API と同じ）。"""
    objects = _objects(mask)
    if not objects:
        return _empty()
    return _to_int(_detect_all(objects[0]))


def points_from_mask(mask):
    """アプリ用。マスクからスナップ用の点を {ラベル: [(x, y), ...]} で返す。

    座標は左上を原点とする整数で、右が x、下が y。案Aと同じく、一番大きい
    物の外側の輪郭だけを使う。対象がなければ {}、入力の形式が違えば ValueError。
    """
    # ここではマスクだけを受け取る。元画像と縦横が合うかは呼び出し側で確認する。
    if not isinstance(mask, np.ndarray):
        raise ValueError("マスクは NumPy の配列で渡してください")
    if mask.dtype != np.uint8:
        raise ValueError("マスクの型は uint8 にしてください")
    if mask.ndim != 2:
        raise ValueError("マスクは (高さ, 幅) の2次元配列にしてください")
    if mask.size == 0:
        raise ValueError("マスクの高さと幅はどちらも1以上にしてください")
    # MaskedArray で隠れた値も、OpenCV が読み取る画素として確かめる。
    pixels = np.asarray(mask)
    if np.any((pixels != 0) & (pixels != 255)):
        raise ValueError("マスクには背景の 0 と物の 255 だけを使ってください")

    return plan_a(mask)


def plan_b(mask):
    """案B：物（全部まとめて）にぴったり合う四角の9点。"""
    objects = _objects(mask)
    if not objects:
        return _empty()
    x, y, w, h = cv2.boundingRect(np.vstack(objects))
    x2, y2 = x + w - 1, y + h - 1
    cx, cy = x + (w - 1) // 2, y + (h - 1) // 2
    return _to_int({
        "top": [(cx, y)],
        "bottom": [(cx, y2)],
        "left": [(x, cy)],
        "right": [(x2, cy)],
        "corner": [(x, y), (x2, y), (x, y2), (x2, y2)],
        "center": [(cx, cy)],
    })


def plan_c(mask):
    """案C：一番大きい物の上下左右と重心だけ（頂点・くぼみは出さない）。"""
    objects = _objects(mask)
    if not objects:
        return _empty()
    features = merge_close(extremes.detect(objects[0]), objects[0])
    features["center"] = [_centroid(objects[0])]
    return _to_int(features)


def plan_d(mask):
    """案D：ふちをなめらかにしてから今の検出に通し、頂点とくぼみは十分に鋭いものだけ残す。"""
    objects = _objects(mask)
    if not objects:
        return _empty()
    contour = smooth_contour(objects[0], mask.shape)
    found = _detect_all(contour)
    # 上下左右は、案C と同じように近くに並んだ点をまとめる
    features = merge_close({k: v for k, v in found.items() if k in ("top", "bottom", "left", "right")},
                           contour)

    def sharp(p):
        return sharpness(contour, p)

    for label, limit in (("vertex", MAX_VERTEX), ("concavity", MAX_CONCAVITY)):
        # 先に、十分に鋭い点だけを残す（先にまとめると、ふちの細かいでこぼこが
        # 鎖のようにつながって、本当の角まで1つにまとめてしまうため）
        pts = [p for p in found.get(label, []) if sharp(p) >= MIN_SHARPNESS]
        # 近くの点は、一番鋭い1つにまとめる。鋭い順に並べて、上から limit 個だけ残す
        pts = merge_close({label: pts}, contour, score=sharp)[label]
        features[label] = sorted(pts, key=sharp, reverse=True)[:limit]
    return _to_int(features)


def plan_e(mask):
    """案E：物ごとに案Cの点を出す（一番大きい物の MIN_PART_RATIO 未満の塊は除く）。"""
    objects = _objects(mask)
    if not objects:
        return _empty()
    largest = cv2.contourArea(objects[0])
    features = {}
    for contour in objects:
        if cv2.contourArea(contour) < largest * MIN_PART_RATIO:
            continue
        part = merge_close(extremes.detect(contour), contour)
        part["center"] = [_centroid(contour)]
        for label, pts in part.items():
            features.setdefault(label, []).extend(pts)
    return _to_int(features)


# 案の名前 → 関数（比べるプログラム segment/points_eval.py が使う）
PLANS = {"A": plan_a, "B": plan_b, "C": plan_c, "D": plan_d, "E": plan_e}
