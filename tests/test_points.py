"""マスクから点を出す案（segment/points.py）と、その比べ方（segment/points_eval.py）を確かめる。"""

import unittest

import cv2
import numpy as np

from segment import points, points_eval


def square_mask(size=200, box=(50, 50, 150, 150)):
    """真ん中に白い正方形がある、黒いマスクを作る。"""
    mask = np.zeros((size, size), np.uint8)
    x1, y1, x2, y2 = box
    mask[y1:y2 + 1, x1:x2 + 1] = 255
    return mask


class EmptyMaskTests(unittest.TestCase):
    def test_no_object_gives_no_points(self):
        # 物がない（全部 0）マスクでは、どの案も点を出さない
        empty = np.zeros((100, 100), np.uint8)
        for name, plan in points.PLANS.items():
            with self.subTest(案=name):
                self.assertEqual(plan(empty), {})


class PlanTests(unittest.TestCase):
    def test_all_coordinates_are_int(self):
        for name, plan in points.PLANS.items():
            for label, pts in plan(square_mask()).items():
                for x, y in pts:
                    with self.subTest(案=name, ラベル=label):
                        self.assertIs(type(x), int)
                        self.assertIs(type(y), int)

    def test_plan_b_is_box_around_object(self):
        result = points.plan_b(square_mask())
        self.assertEqual(sorted(result["corner"]), [(50, 50), (50, 150), (150, 50), (150, 150)])
        self.assertEqual(result["center"], [(100, 100)])
        self.assertEqual(result["top"], [(100, 50)])

    def test_plan_c_has_extremes_and_center(self):
        result = points.plan_c(square_mask())
        self.assertEqual(set(result), {"top", "bottom", "left", "right", "center"})
        self.assertEqual(result["center"], [(100, 100)])
        for label in ("top", "bottom", "left", "right"):
            self.assertEqual(len(result[label]), 1)

    def test_plan_c_merges_jagged_bottom(self):
        # 下の辺に小さな欠けがいくつもあると、今の検出では「一番下の点」が何個も出る。
        # 案C は近くに並んだ点を1つにまとめる
        mask = square_mask()
        for x in range(60, 145, 10):
            mask[150, x:x + 6] = 0
        self.assertGreater(len(points.plan_a(mask)["bottom"]), 1)
        self.assertEqual(len(points.plan_c(mask)["bottom"]), 1)

    def test_plan_d_keeps_only_sharp_corners(self):
        # ふちに 1px ほどの細かいでこぼこ（切り抜きのギザギザ）がある正方形でも、頂点は4つの角の近くだけに出る
        mask = square_mask()
        rng = np.random.default_rng(0)
        for _ in range(30):
            x, y = rng.integers(55, 145, size=2)
            cv2.circle(mask, (int(x), 50), 1, 0, -1)
            cv2.circle(mask, (150, int(y)), 1, 255, -1)
        vertices = points.plan_d(mask)["vertex"]
        corners = [(50, 50), (150, 50), (50, 150), (150, 150)]
        self.assertGreaterEqual(len(vertices), 3)
        for x, y in vertices:
            nearest = min(np.hypot(x - cx, y - cy) for cx, cy in corners)
            self.assertLess(nearest, 15)

    def test_plan_e_gives_points_for_each_object(self):
        # 物が2つあれば重心も2つ。小さすぎる塊（ゴミ）には点を出さない
        mask = np.zeros((200, 300), np.uint8)
        mask[50:150, 20:120] = 255
        mask[50:150, 180:280] = 255
        mask[5:16, 145:156] = 255  # 一番大きい物の 5% 未満のゴミ
        result = points.plan_e(mask)
        self.assertEqual(sorted(result["center"]), [(70, 100), (230, 100)])
        self.assertEqual(len(points.plan_c(mask)["center"]), 1)  # 案C は一番大きい物だけ


class PointsFromMaskTests(unittest.TestCase):
    def check_plan_a(self, mask):
        """元のマスクを変えず、案Aと同じ点を画像内の整数座標で返す。"""
        before = mask.copy()
        result = points.points_from_mask(mask)
        np.testing.assert_array_equal(mask, before, strict=True)
        self.assertEqual(result, points.plan_a(before))
        height, width = mask.shape
        for pts in result.values():
            for x, y in pts:
                self.assertIs(type(x), int)
                self.assertIs(type(y), int)
                self.assertTrue(0 <= x < width and 0 <= y < height)
        return result

    def test_rectangle_uses_only_the_largest_outer_contour(self):
        # 横長の画像で、(x, y) と配列の [y, x] を取り違えていないかも確かめる。
        rectangle = np.zeros((100, 230), np.uint8)
        rectangle[10:71, 30:151] = 255
        two = rectangle.copy()
        two[74:95, 180:201] = 255
        hole = rectangle.copy()
        hole[20:61, 60:101] = 0
        noisy = rectangle.copy()
        noisy[80:90, 180:190] = 255

        for name, mask in [("長方形", rectangle), ("大小2つ", two), ("穴", hole), ("ノイズ", noisy)]:
            with self.subTest(形=name):
                result = self.check_plan_a(mask)
                self.assertEqual(set(result), {"top", "bottom", "left", "right", "vertex", "concavity"})
                self.assertEqual(result["top"], [(90, 10)])
                self.assertEqual(result["bottom"], [(90, 70)])
                self.assertEqual(result["left"], [(30, 40)])
                self.assertEqual(result["right"], [(150, 40)])
                self.assertCountEqual(result["vertex"], [(30, 10), (30, 70), (150, 10), (150, 70)])
                self.assertEqual(result["concavity"], [])

    def test_l_shape_has_a_concavity(self):
        mask = np.zeros((100, 230), np.uint8)
        mask[10:71, 30:151] = 255
        mask[10:41, 80:151] = 0
        self.assertTrue(self.check_plan_a(mask)["concavity"])

    def test_all_white_reaches_image_edges(self):
        mask = np.full((101, 231), 255, np.uint8)
        self.assertEqual(self.check_plan_a(mask)["right"], [(230, 50)])

    def test_background_or_noise_only_gives_no_points(self):
        empty = np.zeros((100, 230), np.uint8)
        noise = empty.copy()
        noise[80:90, 180:190] = 255  # 輪郭の面積は 9×9 で、100 未満
        self.assertEqual(self.check_plan_a(empty), {})
        self.assertEqual(self.check_plan_a(noise), {})

    def test_invalid_masks_raise_value_error(self):
        cases = {
            "配列でない": None,
            "リスト": [[0, 255]],
            "浮動小数": np.zeros((2, 3), np.float32),
            "16ビット整数": np.zeros((2, 3), np.uint16),
            "真偽値": np.zeros((2, 3), bool),
            "0次元": np.array(255, np.uint8),
            "1次元": np.zeros(3, np.uint8),
            "3次元で1チャンネル": np.zeros((2, 3, 1), np.uint8),
            "カラー画像": np.zeros((2, 3, 3), np.uint8),
            "高さ0": np.zeros((0, 3), np.uint8),
            "幅0": np.zeros((2, 0), np.uint8),
            "0と1": np.array([[0, 1]], np.uint8),
            "中間値が混ざる": np.array([[0, 128, 255]], np.uint8),
            "中間値を隠した配列": np.ma.masked_equal(np.array([[0, 128, 255]], np.uint8), 128),
        }
        for name, mask in cases.items():
            with self.subTest(入力=name):
                before = mask.copy() if isinstance(mask, np.ndarray) else None
                with self.assertRaises(ValueError):
                    points.points_from_mask(mask)
                if before is not None:
                    np.testing.assert_array_equal(mask, before, strict=True)

    def test_points_from_mask_is_not_a_new_plan(self):
        self.assertNotIn(points.points_from_mask, points.PLANS.values())


class MatchTests(unittest.TestCase):
    def test_same_label_within_tolerance(self):
        found = {"top": [(10, 10)], "vertex": [(50, 50), (52, 50)]}
        answer = {"top": [(12, 10)], "vertex": [(51, 50)], "left": [(0, 0)]}
        # top は一致、vertex は1対1なので1つだけ一致、left は出していないので一致しない
        self.assertEqual(points_eval.count_matches(found, answer, tolerance=3), 2)

    def test_different_label_does_not_match(self):
        self.assertEqual(points_eval.count_matches({"top": [(0, 0)]}, {"left": [(0, 0)]}, 3), 0)

    def test_tolerance_is_three_percent_of_diagonal(self):
        gt = np.zeros((100, 100), np.uint8)
        gt[0:30, 0:40] = 255  # 40×30 の四角 → 対角線 50
        self.assertAlmostEqual(points_eval.match_tolerance(gt), 1.5)

    def test_f_value(self):
        self.assertAlmostEqual(points_eval.f_value(1.0, 0.5), 2 / 3)
        self.assertIsNone(points_eval.f_value(None, 0.5))


if __name__ == "__main__":
    unittest.main()
