from pathlib import Path

from qgis.core import QgsProcessingProvider
from qgis.PyQt.QtGui import QIcon

from .algorithms import ComparePredictionsAlgorithm, HeterogeneityScanAlgorithm, SimilaritySearchAlgorithm


class GeoSimilarityProvider(QgsProcessingProvider):
    def loadAlgorithms(self):
        self.addAlgorithm(SimilaritySearchAlgorithm())
        self.addAlgorithm(ComparePredictionsAlgorithm())
        self.addAlgorithm(HeterogeneityScanAlgorithm())

    def id(self):
        return "geosimilarity"

    def name(self):
        return "GeoSimilarity Compare"

    def longName(self):
        return "GeoSimilarity Compare — Geographic Laws"

    def icon(self):
        return QIcon(str(Path(__file__).parent / "icon.png"))

    def versionInfo(self):
        return "1.0.0"
