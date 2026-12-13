import math
import unittest

import numpy as np

from geosimilarity_compare.core.analysis import (
    AnalysisError,
    compare_predictions,
    local_heterogeneity,
    similarity_to_reference,
    standardize,
    validate_k,
)


class StandardizationTests(unittest.TestCase):
    def test_zscore_has_zero_mean_and_unit_std(self):
        scaled, offset, scale = standardize([[1, 10], [2, 20], [3, 30]], "zscore")
        np.testing.assert_allclose(scaled.mean(axis=0), [0, 0], atol=1e-12)
        np.testing.assert_allclose(scaled.std(axis=0), [1, 1], atol=1e-12)
        np.testing.assert_allclose(offset, [2, 20])
        np.testing.assert_allclose(scale, np.std([1, 2, 3]) * np.array([1, 10]))

    def test_minmax_has_expected_range(self):
        scaled, _, _ = standardize([[2, 10], [4, 20], [6, 30]], "minmax")
        np.testing.assert_allclose(scaled, [[0, 0], [0.5, 0.5], [1, 1]])

    def test_constant_environment_is_rejected(self):
        with self.assertRaisesRegex(AnalysisError, "constant"):
            standardize([[1, 5], [2, 5]], "zscore")

    def test_non_finite_value_is_rejected(self):
        with self.assertRaisesRegex(AnalysisError, "missing or infinite"):
            standardize([[1], [math.nan]], "zscore")


class SimilaritySearchTests(unittest.TestCase):
    def test_identical_profile_scores_100(self):
        result = similarity_to_reference([[1, 2]], [[1, 2], [2, 4]])
        self.assertAlmostEqual(result["score"][0], 100.0)
        self.assertEqual(result["rank"][0], 1)

    def test_ranking_is_descending_and_deterministic(self):
        result = similarity_to_reference([[0, 0]], [[0, 0], [2, 2], [1, 1]])
        self.assertEqual(result["rank"].tolist(), [1, 3, 2])
        self.assertTrue(result["score"][0] > result["score"][2] > result["score"][1])

    def test_multiple_references_use_mean_profile(self):
        result = similarity_to_reference([[0, 0], [2, 2]], [[1, 1]])
        self.assertAlmostEqual(result["distance"][0], 0.0)

    def test_minmax_mode_is_supported(self):
        result = similarity_to_reference([[0, 0]], [[0, 0], [1, 1]], "minmax")
        self.assertEqual(result["score"][0], 100.0)
        self.assertLess(result["score"][1], 100.0)

    def test_field_count_mismatch_is_rejected(self):
        with self.assertRaisesRegex(AnalysisError, "field counts differ"):
            similarity_to_reference([[1, 2]], [[1]])


class HeterogeneityTests(unittest.TestCase):
    def test_local_statistics_include_focal_feature(self):
        result = local_heterogeneity([1, 1, 1, 2], [[0, 0], [1, 0], [2, 0], [3, 0]], k=1)
        self.assertAlmostEqual(result["local_mean"][0], 1.0)
        self.assertAlmostEqual(result["local_std"][0], 0.0)
        self.assertGreater(result["hetero_idx"][-1], 0.0)

    def test_constant_target_is_rejected(self):
        with self.assertRaisesRegex(AnalysisError, "constant"):
            local_heterogeneity([2, 2, 2], [[0, 0], [1, 0], [2, 0]], 1)

    def test_invalid_k_is_rejected(self):
        with self.assertRaisesRegex(AnalysisError, "At least"):
            validate_k(3, 3)
        with self.assertRaisesRegex(AnalysisError, "at least 1"):
            validate_k(3, 0)


class PredictionComparisonTests(unittest.TestCase):
    def test_leave_one_out_never_predicts_from_self(self):
        result = compare_predictions(
            [0, 0, 100, 0],
            [[0, 0], [1, 0], [2, 0], [3, 0]],
            [[0], [1], [2], [3]],
            k=1,
        )
        self.assertEqual(result["near_pred"][2], 0.0)
        self.assertEqual(result["sim_pred"][2], 0.0)

    def test_result_fields_and_summary_are_complete(self):
        result = compare_predictions(
            [1, 2, 4, 8, 16, 32],
            [[0, 0], [1, 0], [2, 0], [3, 0], [4, 0], [5, 0]],
            [[0, 1], [1, 1.1], [2, 1.9], [3, 3.2], [4, 3.8], [5, 5.1]],
            k=2,
        )
        self.assertEqual(result["near_pred"].shape, (6,))
        self.assertEqual(result["sim_pred"].shape, (6,))
        self.assertIn(result["summary"]["winner"], ["Spatial proximity", "Environmental similarity", "Tie"])
        self.assertEqual(result["summary"]["near_wins"] + result["summary"]["sim_wins"] + result["summary"]["ties"], 6)
        self.assertTrue(np.all(np.isfinite(result["hetero_idx"])))

    def test_row_count_mismatch_is_rejected(self):
        with self.assertRaisesRegex(AnalysisError, "row counts differ"):
            compare_predictions([1, 2], [[0, 0], [1, 0]], [[1]], 1)


if __name__ == "__main__":
    unittest.main()
