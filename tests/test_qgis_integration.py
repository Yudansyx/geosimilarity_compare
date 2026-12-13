import unittest

try:
    from qgis.core import Qgis
    QGIS_AVAILABLE = True
except ImportError:
    QGIS_AVAILABLE = False


@unittest.skipUnless(QGIS_AVAILABLE, "QGIS Python API is not installed in this environment")
class QgisIntegrationTests(unittest.TestCase):
    def test_provider_and_algorithms_can_be_constructed(self):
        from geosimilarity_compare.provider import GeoSimilarityProvider

        provider = GeoSimilarityProvider()
        provider.loadAlgorithms()
        self.assertEqual(provider.id(), "geosimilarity")
        self.assertEqual(len(provider.algorithms()), 3)

    def test_algorithm_ids(self):
        from geosimilarity_compare.algorithms import (
            ComparePredictionsAlgorithm,
            HeterogeneityScanAlgorithm,
            SimilaritySearchAlgorithm,
        )

        self.assertEqual(SimilaritySearchAlgorithm().name(), "similarity_search")
        self.assertEqual(ComparePredictionsAlgorithm().name(), "compare_predictions")
        self.assertEqual(HeterogeneityScanAlgorithm().name(), "heterogeneity_scan")


if __name__ == "__main__":
    unittest.main()
