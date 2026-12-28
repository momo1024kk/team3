"""B：rembgによる背景除去（領域分割）。

使用モデル:
    isnet-general-use

使用ライブラリ:
    rembg[cpu]==2.0.92

出力仕様:
    mask_rembg(path) -> numpy.ndarray
    元画像と同じ縦横サイズ
    データ型: uint8
    対象物: 255（白）
    背景: 0（黒）

処理内容:
    rembgによって濃淡マスクを取得し、
    共通関数to_binary()で二値化する。

注意:
    比較条件を統一するため、
    穴埋め・最大領域抽出などの
    独自の後処理は行わない。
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


def prepare():
    """rembg の準備（モデルの読み込み）を済ませる。アプリの起動時に1回呼ぶ。

    初めて使うパソコンでは、モデル（約180MB）のダウンロードも行う。
    準備できなければ RuntimeError を出す。2回目からは、準備済みのものを使い回す。
    """
    try:
        _get_session()
    except RuntimeError:
        raise
    except (Exception, SystemExit) as exc:
        # モデルのダウンロードに失敗した、部品の onnxruntime がない など。
        # rembg は onnxruntime がないと sys.exit() でプログラムごと終わろうとするので、
        # アプリまで止まらないように SystemExit もここで受け止める。
        raise RuntimeError(f"rembg の準備に失敗しました: {exc}") from exc


def mask_rembg_image(image):
    """画像の配列を受け取り、前景=255・背景=0の二値マスクを返す（アプリ用）。

    入力: cv2.imread() で読んだ画像（uint8、BGR の3チャンネル）
    出力: 入力と同じ縦横サイズのマスク（uint8、白黒1チャンネル）
    切り抜き方は mask_rembg(path) と同じ。
    """
    # cv2.imread() は、画像を読めなかったとき None を返す
    if image is None:
        raise ValueError("画像がありません（読み込みに失敗している可能性があります）")
    if image.dtype != np.uint8 or image.ndim != 3 or image.shape[2] != 3:
        raise ValueError(
            "画像は uint8・BGR の3チャンネルで渡してください"
            f"（dtype={image.dtype}, shape={image.shape}）"
        )

    prepare()
    from rembg import remove

    # OpenCV は BGR、rembg は RGB の順なので並べかえる
    image_pil = Image.fromarray(cv2.cvtColor(image, cv2.COLOR_BGR2RGB))
    # only_mask=True で、濃淡のマスクだけを受け取る
    soft_mask = remove(image_pil, session=_get_session(), only_mask=True)
    soft_mask = np.asarray(soft_mask.convert("L"), dtype=np.uint8)

    height, width = image.shape[:2]
    if soft_mask.shape != (height, width):
        raise ValueError(
            f"rembg マスクの大きさが元画像と異なります: "
            f"mask={soft_mask.shape}, image={(height, width)}"
        )

    # 班共通のしきい値（既定128）を使用。穴埋め・最大領域選択は行わない。
    return to_binary(soft_mask)
