"""模擬予測器で点の渡し方と保存を確認する。実モデルの精度は測らない。"""
import io
import json
import sys
import tempfile
import unittest
from contextlib import nullcontext, redirect_stdout
from pathlib import Path
from unittest.mock import Mock, patch

import cv2
import numpy as np

from segment import postprocess, run, sam_mask

ROOT = Path(__file__).resolve().parent.parent


class FakePredictor:
    def __init__(self, gt):
        # テスト専用。クリックを含む図形だけを、2番目の候補として返す。
        self.components = cv2.connectedComponents(gt, connectivity=8)[1]
        self.images = []
        self.clicks = []

    def set_image(self, rgb):
        self.images.append(rgb)

    def predict(self, point_coords, point_labels, **options):
        assert point_coords.shape == (1, 2)
        assert list(point_labels) == [1]
        assert options == {"multimask_output": True, "return_logits": False}
        x, y = [int(v) for v in point_coords[0]]
        self.clicks.append([x, y])
        index = self.components[y, x]
        assert index != 0
        chosen = self.components == index
        return np.stack([np.zeros_like(chosen), chosen]), np.array([0.1, 0.9]), None


class SamMaskTests(unittest.TestCase):
    def check_cli(self, name, npoints):
        points = json.loads((ROOT / "eval/points.json").read_text(encoding="utf-8"))[name]
        gt = cv2.imread(str(ROOT / "eval/gt" / name), cv2.IMREAD_GRAYSCALE)
        fake = FakePredictor(gt)
        # 保存先だけを一時フォルダに替え、実際の CLI を通して PNG を読み戻す。
        with (
            tempfile.TemporaryDirectory(dir=ROOT) as folder,
            patch.object(sam_mask, "_official_predictor", return_value=(fake, nullcontext)),
            patch.object(postprocess, "MASK_DIR", Path(folder)),
            patch.object(sys, "argv", ["segment.run", "sam2", name]),
        ):
            run.main()
            mask = postprocess.load_mask("sam2", name)
        self.assertEqual(len(fake.images), 1)
        self.assertEqual(len(fake.clicks), npoints)
        self.assertEqual(fake.clicks, points)
        self.assertEqual(mask.dtype, np.uint8)
        np.testing.assert_array_equal(mask, gt)
        return mask

    def test_single(self):
        self.check_cli("shape_01.png", 1)

    def test_hole(self):
        mask = self.check_cli("shape_02.png", 1)
        self.assertEqual(mask[370, 500], 0)

    def test_three_objects(self):
        self.check_cli("shape_03.png", 3)

    def test_cli_skips_missing_prompt(self):
        with (
            patch.object(sam_mask, "_official_predictor") as predictor,
            patch.object(run, "save_mask") as saver,
            patch.object(sys, "argv", ["segment.run", "sam2", "missing_click_test.png"]),
            redirect_stdout(io.StringIO()) as output,
        ):
            run.main()
        self.assertIn("未評価", output.getvalue())
        predictor.assert_not_called()
        saver.assert_not_called()

    def test_bad_points_never_load_model(self):
        with patch.object(sam_mask, "_official_predictor") as predictor:
            for points in ([], [(-1, 0)], [(1000, 0)], [(0, 750)], [(np.nan, 5)]):
                with self.subTest(points=points), self.assertRaises(ValueError):
                    sam_mask.mask_sam2(ROOT / "eval/images/shape_01.png", points)
        predictor.assert_not_called()

    def test_tie_selects_first_and_keeps_empty(self):
        rgb = np.zeros((4, 5, 3), dtype=np.uint8)
        predictor = Mock()
        masks = np.stack([np.zeros((4, 5), bool), np.ones((4, 5), bool)])
        predictor.predict.return_value = masks, np.array([0.7, 0.7]), None
        out = sam_mask._predict_union(predictor, rgb, np.array([[2, 1]], dtype=np.float32))
        self.assertEqual(out.dtype, np.uint8)
        self.assertFalse(out.any())

    def test_invalid_candidates_are_failure(self):
        predictor = Mock()
        predictor.predict.return_value = np.zeros((1, 3, 3)), np.array([0.9]), None
        with self.assertRaises(RuntimeError):
            sam_mask._predict_union(predictor, np.zeros((4, 5, 3), np.uint8), np.array([[2, 1]]))

    def test_predict_error_does_not_save_a_mask(self):
        predictor = Mock()
        predictor.predict.side_effect = RuntimeError("模擬推論エラー")
        with (
            patch.object(sam_mask, "_official_predictor", return_value=(predictor, nullcontext)),
            patch.object(run, "save_mask") as saver,
            patch.object(sys, "argv", ["segment.run", "sam2", "shape_01.png"]),
            self.assertRaisesRegex(RuntimeError, "模擬推論エラー"),
        ):
            run.main()
        saver.assert_not_called()
