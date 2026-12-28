"""「切り抜く」ボタン用の API（POST /api/cutout）を確かめる。

実行: python -m unittest discover -s tests -v
rembg が入っていない人でも動くように、ほとんどのテストでは切り抜きを仮のマスクに置き換える。
本物の rembg で動くかのテストは、rembg が入っているときだけ実行する。
"""
import base64
import importlib.util
import unittest
from pathlib import Path
from unittest.mock import patch

import cv2
import numpy as np
from fastapi.testclient import TestClient

from app import server

ROOT = Path(__file__).resolve().parents[1]
LABELS = {"top", "bottom", "left", "right", "vertex", "concavity"}


def square_mask(image):
    """仮の切り抜き：画像の真ん中に白い四角があるマスクを返す。"""
    mask = np.zeros(image.shape[:2], np.uint8)
    h, w = mask.shape
    mask[h // 4:h * 3 // 4, w // 4:w * 3 // 4] = 255
    return mask


def decode_mask(text):
    data = np.frombuffer(base64.b64decode(text), np.uint8)
    return cv2.imdecode(data, cv2.IMREAD_UNCHANGED)


class CutoutApiTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(server.app)
        self.addCleanup(self.client.close)

    def post_image(self, image, **data):
        success, encoded = cv2.imencode(".png", image)
        self.assertTrue(success)
        return self.client.post(
            "/api/cutout", files={"file": ("test.png", encoded.tobytes(), "image/png")}, data=data
        )

    def test_returns_mask_and_points(self):
        with patch.object(server, "make_mask", side_effect=lambda method, image: square_mask(image)):
            response = self.post_image(np.full((200, 300, 3), 128, np.uint8))
        self.assertEqual(response.status_code, 200, response.text)
        result = response.json()
        self.assertEqual(set(result), {"width", "height", "method", "mask", "points"})
        self.assertEqual((result["width"], result["height"]), (300, 200))
        self.assertEqual(result["method"], "rembg")

        # マスクは元の画像と同じ大きさで、0 と 255 だけ
        mask = decode_mask(result["mask"])
        self.assertEqual(mask.shape, (200, 300))
        self.assertEqual(set(np.unique(mask).tolist()), {0, 255})

        # 点は /api/detect と同じラベル。四角の4つの角が頂点になる
        self.assertEqual(set(result["points"]), LABELS)
        self.assertEqual(len(result["points"]["vertex"]), 4)
        for coordinates in result["points"].values():
            for x, y in coordinates:
                self.assertTrue(type(x) is int and type(y) is int)
                self.assertTrue(0 <= x < 300 and 0 <= y < 200)

    def test_empty_mask_returns_empty_points(self):
        # 物が見つからない（全部 0 のマスク）ときは、点は全部空
        blank = lambda method, image: np.zeros((100, 100), np.uint8)
        with patch.object(server, "make_mask", side_effect=blank):
            response = self.post_image(np.zeros((100, 100, 3), np.uint8))
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["points"], {label: [] for label in LABELS})

    def test_unknown_method(self):
        response = self.post_image(np.zeros((50, 50, 3), np.uint8), method="sam2")
        self.assertEqual(response.status_code, 400, response.text)
        self.assertIn("rembg", response.json()["detail"])

    def test_invalid_image(self):
        for content in (b"not an image", b""):
            with self.subTest(content=content):
                response = self.client.post(
                    "/api/cutout", files={"file": ("bad.png", content, "image/png")}
                )
                self.assertEqual(response.status_code, 400, response.text)

    def test_rembg_not_ready(self):
        # rembg が入っていない・準備に失敗したときは 503。画面は外枠でスナップに戻る
        def not_ready(method, image):
            raise server.CutoutUnavailable("rembg がインストールされていません")
        with patch.object(server, "make_mask", side_effect=not_ready):
            response = self.post_image(np.zeros((50, 50, 3), np.uint8))
        self.assertEqual(response.status_code, 503, response.text)
        self.assertIn("切り抜きの準備ができていません", response.json()["detail"])

    def test_missing_rembg_becomes_unavailable(self):
        # rembg の準備でどんな失敗が起きても、make_mask は CutoutUnavailable にする
        errors = (
            ImportError("No module named 'rembg'"),
            RuntimeError("rembg がない"),
            ConnectionError("モデルをダウンロードできない"),  # モデルのダウンロード失敗
            OSError("モデルのファイルが壊れている"),
            ValueError("思わぬエラー"),
            SystemExit(1),  # rembg は部品が足りないとアプリごと止めようとする
        )
        for error in errors:
            with self.subTest(error=type(error).__name__):
                with patch("segment.rembg_mask.mask_rembg_image", side_effect=error):
                    with self.assertRaises(server.CutoutUnavailable):
                        server.make_mask("rembg", cv2.imread(str(ROOT / "images" / "star.png")))

    def test_model_download_failure_returns_503(self):
        # API を通しても、モデルのダウンロード失敗は 500 ではなく 503 になる
        with patch("segment.rembg_mask.mask_rembg_image", side_effect=ConnectionError("つながらない")):
            response = self.post_image(np.zeros((50, 50, 3), np.uint8))
        self.assertEqual(response.status_code, 503, response.text)
        self.assertIn("ConnectionError", response.json()["detail"])

    def test_prepare_failure_does_not_stop_app(self):
        # 起動時の準備に失敗しても、例外を外に出さない（アプリは止まらない）
        for error in (RuntimeError("rembg がない"), SystemExit(1)):
            with self.subTest(error=type(error).__name__):
                with patch("segment.rembg_mask.prepare", side_effect=error):
                    server.prepare_cutout()

    def test_wrong_mask_size(self):
        small = lambda method, image: np.zeros((10, 10), np.uint8)
        with patch.object(server, "make_mask", side_effect=small):
            response = self.post_image(np.zeros((50, 50, 3), np.uint8))
        self.assertEqual(response.status_code, 500, response.text)

    def test_file_is_required(self):
        self.assertEqual(self.client.post("/api/cutout").status_code, 422)


@unittest.skipUnless(importlib.util.find_spec("rembg"), "rembg が入っていないので飛ばす")
class CutoutWithRembgTests(unittest.TestCase):
    def test_star_with_real_rembg(self):
        client = TestClient(server.app)
        self.addCleanup(client.close)
        image = (ROOT / "images" / "star.png").read_bytes()
        response = client.post("/api/cutout", files={"file": ("star.png", image, "image/png")})
        self.assertEqual(response.status_code, 200, response.text)
        result = response.json()
        self.assertEqual(decode_mask(result["mask"]).shape, (400, 400))
        # 星の5つの先と5つのへこみ
        self.assertEqual(len(result["points"]["vertex"]), 10)


if __name__ == "__main__":
    unittest.main()
