"""切り抜きの追加テスト。班の評価画像や points.json は書き換えない。"""

import hashlib
import json
import os
import unittest
from pathlib import Path

import cv2
import numpy as np

from segment.classic import mask_classic
from segment.postprocess import check_mask

DATA = Path(__file__).resolve().parent / "fixtures" / "extra_masks"
CASES = json.loads((DATA / "cases.json").read_text(encoding="utf-8"))
SYNTHETIC = ("s01", "s02", "s06", "s07", "s09", "s16", "s23")
PHOTOS = ("p01", "p02", "p06")


class ExtraMaskTests(unittest.TestCase):
    def test_case_list(self):
        self.assertEqual(set(CASES), set(SYNTHETIC + PHOTOS))
        for name, case in CASES.items():
            with self.subTest(image=name):
                width, height = case["size"]
                x, y = case["point"]
                self.assertTrue(0 <= x < width and 0 <= y < height)

    def check_target(self, folder, name):
        path = folder / "gt_masks" / f"{name}.png"
        self.assertTrue(path.is_file(), str(path))
        # カラーのマスクを見逃さないように、保存された形式のまま読む。
        gt = cv2.imread(str(path), cv2.IMREAD_UNCHANGED)
        self.assertIsNotNone(gt, str(path))
        width, height = CASES[name]["size"]
        check_mask(gt, (height, width))
        self.assertEqual(gt.min(), 0)
        x, y = CASES[name]["point"]
        # 座標は (x, y)、配列は [行, 列] の順。
        self.assertEqual(gt[y, x], 255)
        return gt

    def check_classic(self, path, name):
        image = cv2.imread(str(path))
        self.assertIsNotNone(image, str(path))
        width, height = CASES[name]["size"]
        self.assertEqual(image.shape[:2], (height, width))
        result = mask_classic(path)
        check_mask(result, image)
        return result

    def test_synthetic_images(self):
        for name in SYNTHETIC:
            with self.subTest(image=name):
                gt = self.check_target(DATA, name)
                result = self.check_classic(DATA / "images" / f"{name}.png", name)
                # 背景が単色の円・U字・歯車は、穴やくぼみまで一致する。
                if name in {"s02", "s06", "s07"}:
                    np.testing.assert_array_equal(result, gt)

    def photo_folder(self):
        folder = os.environ.get("IR_SAM_EVAL_10")
        if not folder:
            self.skipTest("写真を試す場合は IR_SAM_EVAL_10 を指定してください")
        return Path(folder)

    def test_local_photos(self):
        folder = self.photo_folder()
        for name in PHOTOS:
            with self.subTest(image=name):
                path = folder / "images" / f"{name}.png"
                self.assertTrue(path.is_file(), str(path))
                # 同名の別写真を使っていないか、元のPNGの照合値で確認する。
                digest = hashlib.sha256(path.read_bytes()).hexdigest()
                self.assertEqual(digest, CASES[name]["image_sha256"], name)
                self.check_classic(path, name)

    def test_local_photo_masks(self):
        folder = self.photo_folder()
        # 写真だけを再現した場合は、暫定マスクの検査だけを省く。
        if not (folder / "gt_masks").exists():
            self.skipTest("手元に写真用の暫定マスクがありません")
        for name in PHOTOS:
            with self.subTest(image=name):
                self.check_target(folder, name)


if __name__ == "__main__":
    unittest.main()
