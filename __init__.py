"""GeoSimilarity Compare QGIS plugin."""


def classFactory(iface):
    from .geosimilarity_plugin import GeoSimilarityPlugin

    return GeoSimilarityPlugin(iface)
