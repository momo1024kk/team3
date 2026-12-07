"""labelme の保存ファイルから正解のマスクを作る処理（eval/make_gt_masks.py）を確かめる。"""

import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("make_gt_masks", ROOT / "eval" / "make_gt_masks.py")
make_gt_masks = importlib.util.module_from_spec(spec)
spec.loader.exec_module(make_gt_masks)


def shape(label, points, kind="polygon"):
    return {"label": label, "points": points, "shape_type": kind}


class ConvertTests(unittest.TestCase):
    def test_object_hole_and_object_inside_hole(self):
        # 外の四角（物）→ 穴 → 穴の中の小さな四角（物）の順に囲んだ場合
        data = {"shapes": [
            shape("object", [[10, 10], [90, 10], [90, 90], [10, 90]]),
            shape("hole", [[30, 30], [70, 30], [70, 70], [30, 70]]),
            shape("object", [[45, 45], [55, 55]], "rectangle"),
            shape("click", [[20, 20]], "point"),
        ]}
        gt, clicks, warnings = make_gt_masks.convert(data, (100, 100))
        self.assertEqual(gt[20, 20], 255)  # 外の物
        self.assertEqual(gt[35, 35], 0)    # 穴
        self.assertEqual(gt[50, 50], 255)  # 穴の中の物
        self.assertEqual(gt[5, 5], 0)      # 背景
        self.assertEqual(clicks, [[20, 20]])
        self.assertEqual(warnings, [])

    def test_circle(self):
        data = {"shapes": [shape("object", [[50, 50], [70, 50]], "circle"),
                           shape("click", [[50, 50]], "point")]}
        gt, _, warnings = make_gt_masks.convert(data, (100, 100))
        self.assertEqual(gt[50, 65], 255)
        self.assertEqual(gt[50, 75], 0)
        self.assertEqual(warnings, [])

    def test_warnings(self):
        data = {"shapes": [
            shape("objct", [[0, 0], [10, 0], [10, 10]]),        # ラベルの打ち間違い
            shape("object", [[10, 10], [40, 10], [40, 40], [10, 40]]),
            shape("click", [[80, 80]], "point"),                  # 物の外のクリック
        ]}
        _, _, warnings = make_gt_masks.convert(data, (100, 100))
        self.assertEqual(len(warnings), 2)
        self.assertIn("objct", warnings[0])
        self.assertIn("物の上にありません", warnings[1])

    def test_empty(self):
        gt, clicks, warnings = make_gt_masks.convert({"shapes": []}, (10, 10))
        self.assertFalse(gt.any())
        self.assertEqual(clicks, [])
        self.assertEqual(len(warnings), 2)  # object も click もない


if __name__ == "__main__":
    unittest.main()
