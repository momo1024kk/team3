"""切り抜き（マスク）の約束（docs/mask-contract.md）を守れているかを確かめる。"""

import json
import tempfile
import unittest
from pathlib import Path

import cv2
import numpy as np

from features.preprocess import find_shapes
from segment.classic import mask_classic
from segment.postprocess import check_mask, keep_largest, to_binary
from segment.prepare import destination, prepare

ROOT = Path(__file__).resolve().parent.parent


class ClassicTests(unittest.TestCase):
    def test_sample_images_follow_contract(self):
        # 用意してある6図形で、A のマスクが約束の形になっている
        for path in sorted((ROOT / "images").glob("*.png")):
            with self.subTest(image=path.name):
                mask = mask_classic(path)
                check_mask(mask, cv2.imread(str(path)))
                # マスクをそのまま find_shapes に渡して、図形が見つかる
                self.assertGreaterEqual(len(find_shapes(mask)), 1)

    def test_missing_file(self):
        with self.assertRaises(FileNotFoundError):
            mask_classic(ROOT / "images" / "no_such_image.png")


class PostprocessTests(unittest.TestCase):
    def test_to_binary_soft_values(self):
        # rembg のような半透明の値は、128 以上が物になる
        soft = np.array([[0, 127, 128, 255]], dtype=np.uint8)
        np.testing.assert_array_equal(to_binary(soft), [[0, 0, 255, 255]])

    def test_to_binary_bool_and_float(self):
        np.testing.assert_array_equal(to_binary(np.array([[True, False]])), [[255, 0]])
        np.testing.assert_array_equal(to_binary(np.array([[0.2, 0.9]])), [[0, 255]])

    def test_check_mask_rejects_wrong_shapes(self):
        image = np.zeros((10, 20, 3), dtype=np.uint8)
        good = np.zeros((10, 20), dtype=np.uint8)
        check_mask(good, image)
        bad_cases = {
            "大きさが違う": np.zeros((20, 10), dtype=np.uint8),
            "型が違う": np.zeros((10, 20), dtype=np.float32),
            "中間の値": np.full((10, 20), 128, dtype=np.uint8),
            "3チャンネル": np.zeros((10, 20, 3), dtype=np.uint8),
            "配列でない": None,
        }
        for name, mask in bad_cases.items():
            with self.subTest(name), self.assertRaises(ValueError):
                check_mask(mask, image)

    def test_keep_largest(self):
        mask = np.zeros((100, 100), dtype=np.uint8)
        cv2.rectangle(mask, (10, 10), (60, 60), 255, -1)  # 大きい塊
        cv2.rectangle(mask, (30, 30), (40, 40), 0, -1)    # その中の穴
        cv2.rectangle(mask, (80, 80), (85, 85), 255, -1)  # 小さなゴミ
        result = keep_largest(mask)
        self.assertEqual(result[82, 82], 0)    # ゴミは消える
        self.assertEqual(result[35, 35], 0)    # 穴は残る
        self.assertEqual(result[15, 15], 255)  # 大きい塊は残る
        np.testing.assert_array_equal(keep_largest(np.zeros_like(mask)), np.zeros_like(mask))


class EvalDataTests(unittest.TestCase):
    def test_gt_and_points_match_images(self):
        # 評価用の画像には、同じ名前の正解マスクがあり、約束の形になっている。
        # クリック位置は、物の上（正解マスクの白いところ）にある
        points = json.loads((ROOT / "eval" / "points.json").read_text(encoding="utf-8"))
        for folder in ("images", "tune"):
            for path in sorted((ROOT / "eval" / folder).glob("*")):
                if path.suffix.lower() not in (".png", ".jpg", ".jpeg"):
                    continue
                gt_path = ROOT / "eval" / "gt" / (path.stem + ".png")
                if not gt_path.exists():
                    continue  # 正解がまだ作られていない写真は、ここでは調べない
                with self.subTest(image=path.name):
                    gt = cv2.imread(str(gt_path), cv2.IMREAD_GRAYSCALE)
                    check_mask(gt, cv2.imread(str(path)))
                    self.assertIn(path.name, points)
                    for x, y in points[path.name]:
                        self.assertEqual(gt[y, x], 255)


class PrepareTests(unittest.TestCase):
    def test_shrinks_long_side_only_when_large(self):
        with tempfile.TemporaryDirectory() as tmp:
            big = Path(tmp) / "big.png"
            small = Path(tmp) / "small.png"
            cv2.imwrite(str(big), np.zeros((1500, 3000, 3), dtype=np.uint8))
            cv2.imwrite(str(small), np.zeros((300, 400, 3), dtype=np.uint8))
            self.assertEqual(prepare(big, Path(tmp) / "out" / "big.png"), (1000, 500))
            self.assertEqual(prepare(small, Path(tmp) / "out" / "small.png"), (400, 300))

    def test_destination(self):
        # 名前が _tune で終わるものだけ eval/tune に入る
        self.assertEqual(destination("photo_ai_tune.jpg").parent.name, "tune")
        self.assertEqual(destination("photo_ai01.jpg").parent.name, "images")
        self.assertEqual(destination("tune_photo.jpg").parent.name, "images")


if __name__ == "__main__":
    unittest.main()
