"""B：rembg による背景除去（領域分割）。

比較用の共通仕様:
    mask_rembg(path) -> numpy.ndarray (H, W), dtype=uint8, values={0, 255}
    前景（物）=255、背景=0。元画像と必ず同じ縦横サイズ。

注意: 比較の公平性のため、穴埋め・最大領域抽出・平滑化などの後処理はしない。
      rembg が返す濃淡マスクを共通関数 to_binary() で二値化するのみ。
"""

from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

from segment.postprocess import to_binary

# 今回は全画像で同じモデルを使う。モデルの自動切り替えは行わない。
MODEL_NAME = "isnet-general-use"


@lru_cache(maxsize=1)
def _get_session():
    """モデルを1回だけ初期化し、一括処理時に再利用する。"""
    try:
        from rembg import new_session
    except ImportError as exc:
        raise RuntimeError(
            "rembg がインストールされていません。"
            " Python 3.12 の環境で pip install -r requirements-dl.txt "
            "を実行してください。"
        ) from exc
    return new_session(MODEL_NAME)


def mask_rembg(path):
    """画像パスから前景=255・背景=0の二値マスクを生成する。"""
    path = Path(path)
    # OpenCV は BGR で読み込む。日本語パスを扱う場合は後日拡張できる。
    image_bgr = cv2.imread(str(path), cv2.IMREAD_COLOR)
    if image_bgr is None:
        raise FileNotFoundError(f"入力画像が読み込めません: {path}")

    height, width = image_bgr.shape[:2]
    image_rgb = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2RGB)
    image_pil = Image.fromarray(image_rgb)

    try:
        from rembg import remove
    except ImportError as exc:
        raise RuntimeError(
            "rembg がインストールされていません。"
            " pip install -r requirements-dl.txt を実行してください。"
        ) from exc

    # only_mask=True は、透明な切り抜き画像ではなくグレースケールの前景マスクを返す。
    # PIL.Image を入力として渡すので、通常は PIL.Image が返る。
    soft_mask = remove(image_pil, session=_get_session(), only_mask=True)
    soft_mask = np.asarray(soft_mask.convert("L"), dtype=np.uint8)

    if soft_mask.shape != (height, width):
        raise ValueError(
            f"rembg マスクの大きさが元画像と異なります: "
            f"mask={soft_mask.shape}, image={(height, width)}"
        )

    # 班共通のしきい値（既定128）を使用。穴埋め・最大領域選択は行わない。
    return to_binary(soft_mask)
