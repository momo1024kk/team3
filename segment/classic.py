"""A：今のやり方（大津の二値化＋背景が白なら反転）で切り抜く。担当：momo1024kk

features/preprocess.py の load_binary をそのまま使うので、アプリと同じ結果になる。
比べるときの「基準」になる方法。
"""
from features.preprocess import load_binary


def mask_classic(path):
    """画像のパスを受け取り、物=255・背景=0 のマスクを返す（元の画像と同じ大きさ）。"""
    _, binary = load_binary(path)
    return binary
