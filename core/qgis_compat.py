"""Processing enum compatibility for QGIS 3 (Qt 5) and QGIS 4 (Qt 6)."""

from qgis.core import QgsProcessing, QgsProcessingParameterField, QgsProcessingParameterNumber


def _enum_scope(owner, scope_name):
    """Use scoped enums when available, with the QGIS 3.22 API as fallback."""
    return getattr(owner, scope_name, owner)


_SOURCE_TYPE = _enum_scope(QgsProcessing, "SourceType")
_FIELD_DATA_TYPE = _enum_scope(QgsProcessingParameterField, "DataType")
_NUMBER_TYPE = _enum_scope(QgsProcessingParameterNumber, "Type")

SOURCE_VECTOR = _SOURCE_TYPE.TypeVector
SOURCE_VECTOR_POINT = _SOURCE_TYPE.TypeVectorPoint
SOURCE_VECTOR_POLYGON = _SOURCE_TYPE.TypeVectorPolygon
FIELD_NUMERIC = _FIELD_DATA_TYPE.Numeric
NUMBER_INTEGER = _NUMBER_TYPE.Integer
