"""④ 比較プログラム（segment/compare.py）の点数の計算と、表・一覧画像の保存を確かめる。"""

import csv
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

import cv2
import numpy as np

from segment import compare, postprocess

ROOT = Path(__file__).resolve().parent.parent


class IouTests(unittest.TestCase):
    def test_same_and_no_overlap(self):
        a = np.zeros((10, 10), np.uint8)
        a[:, :5] = 255
        b = np.zeros((10, 10), np.uint8)
        b[:, 5:] = 255
        self.assertEqual(compare.iou(a, a), 1.0)  # ぴったり同じ
        self.assertEqual(compare.iou(a, b), 0.0)  # 全く重ならない

    def test_half(self):
        # 正解は左半分、結果は全部 → 重なり 50 ÷ 合わせた面積 100 = 0.5
        gt = np.zeros((10, 10), np.uint8)
        gt[:, :5] = 255
        self.assertAlmostEqual(compare.iou(np.full((10, 10), 255, np.uint8), gt), 0.5)

    def test_both_empty(self):
        empty = np.zeros((4, 4), np.uint8)
        self.assertEqual(compare.iou(empty, empty), 1.0)


class GroupTests(unittest.TestCase):
    def test_group_names(self):
        self.assertEqual(compare.group_of("shape_01.png"), "shape")
        self.assertEqual(compare.group_of("illust_05.jpg"), "illust")
        self.assertEqual(compare.group_of("photo_gen_02.jpg"), "photo_gen")
        self.assertEqual(compare.group_of("object_ai_tune.jpg"), "object_ai")
        self.assertEqual(compare.group_of("photo_cup_01.jpg"), "photo_real")  # 撮った写真


class MainTests(unittest.TestCase):
    def test_classic_end_to_end(self):
        # 保存先だけ一時フォルダに替えて、本物の画像で最後まで動かす
        with (
            tempfile.TemporaryDirectory() as folder,
            patch.object(postprocess, "MASK_DIR", Path(folder) / "masks"),
            patch.object(compare, "OUT_DIR", Path(folder) / "compare"),
            patch.object(sys, "argv", ["segment.compare", "classic"]),
            redirect_stdout(StringIO()),
        ):
            compare.main()
            out = Path(folder) / "compare"
            with (out / "results.csv").open(encoding="utf-8-sig") as f:
                rows = list(csv.DictReader(f))
            self.assertTrue((out / "summary.md").exists())
            self.assertTrue((out / "gallery_shape.png").exists())

        by_name = {r["画像"]: r for r in rows}
        # 星だけの画像は classic でぴったり取れる
        self.assertEqual(by_name["shape_01.png"]["状態"], "採点")
        self.assertGreater(float(by_name["shape_01.png"]["IoU"]), 0.99)
        # 物が3つの画像：そのままなら高い点数、keep_largest をかけると L 字だけになって下がる
        self.assertGreater(float(by_name["shape_03.png"]["IoU"]),
                           float(by_name["shape_03.png"]["IoU_参考"]))
        # 正解がない画像は「未評価」で、点数を入れない
        for row in rows:
            if not (ROOT / "eval" / "gt" / (Path(row["画像"]).stem + ".png")).exists():
                self.assertEqual(row["状態"], "未評価")
                self.assertEqual(row["IoU"], "")

    def test_method_not_ready_is_not_scored(self):
        # 1枚目から動かない方法（ライブラリや重みがない）は、失敗ではなく「未評価」にする
        def broken(path):
            raise RuntimeError("重みがありません")

        with (
            tempfile.TemporaryDirectory() as folder,
            patch.object(compare, "METHODS", {"broken": "x:y"}),
            patch.object(compare, "load_method", return_value=broken),
            patch.object(postprocess, "MASK_DIR", Path(folder) / "masks"),
            patch.object(compare, "OUT_DIR", Path(folder) / "compare"),
            patch.object(sys, "argv", ["segment.compare", "broken"]),
            redirect_stdout(StringIO()),
        ):
            compare.main()
            with (Path(folder) / "compare" / "results.csv").open(encoding="utf-8-sig") as f:
                rows = list(csv.DictReader(f))
        self.assertTrue(rows)
        self.assertTrue(all(r["状態"] == "未評価" for r in rows))

    def test_saved_without_click_is_not_scored(self):
        # SAM のようにクリック位置が要る方法で、正解と同じマスクが残っていても、
        # クリック位置がなければ、--saved でも通常の実行でも「未評価」にする
        def needs_points(path, points):
            return cv2.imread(str(ROOT / "eval" / "gt" / "shape_01.png"), cv2.IMREAD_GRAYSCALE)

        name = "shape_01.png"
        gt = cv2.imread(str(ROOT / "eval" / "gt" / name), cv2.IMREAD_GRAYSCALE)
        for saved in (True, False):
            with (
                self.subTest(saved=saved),
                tempfile.TemporaryDirectory() as folder,
                patch.object(compare, "METHODS", {"fake_sam": "x:y"}),
                patch.object(compare, "NEEDS_POINTS", {"fake_sam"}),
                patch.object(compare, "load_method", return_value=needs_points),
                patch.object(postprocess, "MASK_DIR", Path(folder) / "masks"),
                patch.object(compare, "OUT_DIR", Path(folder) / "compare"),
                patch.object(compare.json, "loads", return_value={}),  # クリック位置が1つもない
                patch.object(sys, "argv", ["segment.compare", "fake_sam"] + (["--saved"] if saved else [])),
                redirect_stdout(StringIO()),
            ):
                # 正解とぴったり同じマスクを、前の結果として置いておく
                postprocess.save_mask(gt, "fake_sam", Path(name))
                compare.main()
                with (Path(folder) / "compare" / "results.csv").open(encoding="utf-8-sig") as f:
                    row = next(r for r in csv.DictReader(f) if r["画像"] == name)
            self.assertEqual(row["状態"], "未評価")
            self.assertEqual(row["IoU"], "")


    def test_method_that_cannot_be_imported_is_not_scored(self):
        # ライブラリがなくて、方法のファイル自体を読み込めない場合も「未評価」にする
        with (
            tempfile.TemporaryDirectory() as folder,
            patch.object(compare, "METHODS", {"broken": "x:y"}),
            patch.object(compare, "load_method", side_effect=ImportError("No module named 'PIL'")),
            patch.object(postprocess, "MASK_DIR", Path(folder) / "masks"),
            patch.object(compare, "OUT_DIR", Path(folder) / "compare"),
            patch.object(sys, "argv", ["segment.compare", "broken"]),
            redirect_stdout(StringIO()),
        ):
            compare.main()
            with (Path(folder) / "compare" / "results.csv").open(encoding="utf-8-sig") as f:
                rows = list(csv.DictReader(f))
        self.assertTrue(rows)
        self.assertTrue(all(r["状態"] == "未評価" for r in rows))


if __name__ == "__main__":
    unittest.main()
