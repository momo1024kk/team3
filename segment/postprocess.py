"""全部の方法で共通に使う、マスクの形をそろえる処理と後片付け。

後片付け（keep_largest など）は、1つの方法だけにかけると不公平になるので、各方法の中ではかけない。
メインの比較は後片付けの前のマスクで行い、後片付けをかけた結果は参考として A・B・C すべてに同じようにかける。
ここを変えるときは班で相談すること。
"""
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
MASK_DIR = ROOT / "output" / "masks"


def to_binary(mask, threshold=128):
    """中間の値（半透明など）が混ざったマスクを、物=255・背景=0 の2値にする。

    True/False のマスクや、0〜1 の小数のマスクも受け付ける。"""
    mask = np.asarray(mask)
    if mask.dtype == bool:
        return mask.astype(np.uint8) * 255
    if mask.ndim == 3:
        # 色つき（3チャンネル）で渡されたら、白黒にしてから考える
        mask = cv2.cvtColor(mask.astype(np.uint8), cv2.COLOR_BGR2GRAY)
    if np.issubdtype(mask.dtype, np.floating) and mask.max(initial=0) <= 1.0:
        # 0〜1 の小数なら 0〜255 に直す
        mask = mask * 255
    return np.where(mask >= threshold, 255, 0).astype(np.uint8)


def check_mask(mask, image):
    """マスクが約束の形（uint8・白黒1チャンネル・0/255だけ・元の画像と同じ大きさ）か確かめる。

    image は元の画像（配列）か、その大きさ (高さ, 幅)。
    約束と違うところがあれば、理由をつけて ValueError を出す。"""
    size = tuple(image[:2]) if isinstance(image, tuple) else image.shape[:2]
    if not isinstance(mask, np.ndarray):
        raise ValueError(f"マスクが NumPy の配列ではありません（{type(mask).__name__}）")
    if mask.dtype != np.uint8:
        raise ValueError(f"マスクの型が uint8 ではありません（{mask.dtype}）")
    if mask.ndim != 2:
        raise ValueError(f"マスクが白黒1チャンネルではありません（shape={mask.shape}）")
    if mask.shape != size:
        raise ValueError(f"マスクの大きさ {mask.shape} が元の画像 {size} と違います")
    extra = set(np.unique(mask).tolist()) - {0, 255}
    if extra:
        raise ValueError(f"マスクに 0 と 255 以外の値があります（例：{sorted(extra)[:5]}）")


def keep_largest(mask):
    """一番大きい白い塊だけを残す（小さなゴミを消す）。穴はそのまま残る。"""
    count, labels, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
    if count <= 1:
        # 白い塊がない
        return np.zeros_like(mask)
    # 0番は背景なので、1番以降で面積が一番大きいものを選ぶ
    largest = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
    return np.where(labels == largest, 255, 0).astype(np.uint8)


def mask_path(method, image_path):
    """保存先 output/masks/<方法名>/<画像の名前>.png を返す。"""
    return MASK_DIR / method / (Path(image_path).stem + ".png")


def save_mask(mask, method, image_path):
    """マスクを約束の場所に PNG で保存し、保存したパスを返す。"""
    out = mask_path(method, image_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(out), mask)
    return out


def load_mask(method, image_path):
    """保存してあるマスクを読み込む（なければ FileNotFoundError）。"""
    path = mask_path(method, image_path)
    mask = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
    if mask is None:
        raise FileNotFoundError(path)
    return mask
