"""Meta 公式の SAM2.1 Hiera Tiny で、物ごとに前景を1点ずつ指定して切り抜く。"""

from functools import lru_cache
from hashlib import sha256
from pathlib import Path
from threading import Lock

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
CHECKPOINT = ROOT / "models" / "sam2.1_hiera_tiny.pt"
EXPECTED_SHA256 = "7402e0d864fa82708a20fbd15bc84245c2f26dff0eb43a4b5b93452deb34be69"
CONFIG = "configs/sam2.1/sam2.1_hiera_t.yaml"
_LOCK = Lock()


# 重みの照合とモデルの読み込みは、最初の画像を処理するときに1回だけ行う。
@lru_cache(maxsize=1)
def _official_predictor():
    if not CHECKPOINT.is_file():
        raise RuntimeError(f"SAM2.1 Tinyの重みがありません: {CHECKPOINT}（docs/sam2-setup.md を参照）")
    with CHECKPOINT.open("rb") as stream:
        digest = sha256()
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    if digest.hexdigest() != EXPECTED_SHA256:
        raise RuntimeError("SAM2.1 Tinyの重みのSHA-256が一致しません")
    try:
        import torch
        from sam2.build_sam import build_sam2
        from sam2.sam2_image_predictor import SAM2ImagePredictor
    except ImportError as error:
        raise RuntimeError("SAM2の依存環境がありません（docs/sam2-setup.md を参照）") from error
    device = "cuda" if torch.cuda.is_available() else "cpu"
    model = build_sam2(CONFIG, str(CHECKPOINT), device=device, apply_postprocessing=False)
    return SAM2ImagePredictor(model, max_hole_area=0, max_sprinkle_area=0), torch.inference_mode


def _points_array(points, width, height):
    coords = np.asarray(points, dtype=np.float32)
    if coords.size == 0:
        raise ValueError("SAM2のクリック位置が未登録です")
    if coords.ndim != 2 or coords.shape[1] != 2 or not np.isfinite(coords).all():
        raise ValueError("クリック位置は有限な (x, y) のペアの列が必要です")
    if ((coords < 0).any() or (coords[:, 0] >= width).any()
            or (coords[:, 1] >= height).any()):
        raise ValueError("クリック位置が画像の範囲外です")
    return coords


def _predict_union(predictor, rgb, coords):
    h, w = rgb.shape[:2]
    selected = np.zeros((h, w), dtype=bool)
    # 画像の特徴は1回だけ計算し、各点を別々の物として扱う。
    predictor.set_image(rgb)
    for xy in coords:
        masks, scores, _ = predictor.predict(
            point_coords=xy.reshape(1, 2),
            point_labels=np.array([1], dtype=np.int32),
            multimask_output=True,
            return_logits=False,
        )
        scores = np.asarray(scores)
        masks = np.asarray(masks)
        if (scores.ndim != 1 or not scores.size or not np.isfinite(scores).all()
                or masks.shape != (scores.size, h, w) or not np.isin(masks, (0, 1)).all()):
            raise RuntimeError("SAM2の候補マスクまたはスコアが不正です")
        # argmax は同点なら先頭を選ぶ。選んだ領域をすべて重ねる。
        selected |= masks[int(np.argmax(scores))].astype(bool)
    return selected.astype(np.uint8) * 255


def mask_sam2(path, points):
    """画像を読み、各前景点の最高スコア候補を重ねて2D 0/255 uint8を返す。"""
    bgr = cv2.imread(str(path))
    if bgr is None:
        raise FileNotFoundError(path)
    rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
    coords = _points_array(points, rgb.shape[1], rgb.shape[0])
    # 予測器が記憶している画像を、処理中に別の呼び出しが入れ替えないようにする。
    with _LOCK:
        predictor, inference_mode = _official_predictor()
        with inference_mode():
            return _predict_union(predictor, rgb, coords)
