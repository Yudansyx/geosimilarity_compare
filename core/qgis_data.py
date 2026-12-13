"""QGIS-facing data validation and output helpers."""

from __future__ import annotations

import math
from typing import Dict, List, Sequence

from qgis.core import QgsFeature, QgsField, QgsFields, QgsGeometry, QgsProcessingException
from qgis.PyQt.QtCore import QVariant


def read_records(source, field_names: Sequence[str], need_coordinates: bool, feedback=None) -> List[Dict]:
    available = {field.name() for field in source.fields()}
    missing = [name for name in field_names if name not in available]
    if missing:
        raise QgsProcessingException("Input layer is missing required field(s): " + ", ".join(missing))
    records = []
    for index, feature in enumerate(source.getFeatures(), start=1):
        if feedback is not None and feedback.isCanceled():
            raise QgsProcessingException("Analysis cancelled by user")
        values = []
        for name in field_names:
            value = feature[name]
            if value is None or (isinstance(value, QVariant) and value.isNull()):
                raise QgsProcessingException(f"Feature {feature.id()} has a missing value in field '{name}'")
            try:
                number = float(value)
            except (TypeError, ValueError) as exc:
                raise QgsProcessingException(f"Feature {feature.id()} has a non-numeric value in field '{name}'") from exc
            if not math.isfinite(number):
                raise QgsProcessingException(f"Feature {feature.id()} has an infinite value in field '{name}'")
            values.append(number)
        xy = None
        if need_coordinates:
            geometry = feature.geometry()
            if geometry is None or geometry.isEmpty():
                raise QgsProcessingException(f"Feature {feature.id()} has an empty geometry")
            point = geometry.asPoint() if geometry.type() == 0 and not geometry.isMultipart() else geometry.centroid().asPoint()
            xy = (float(point.x()), float(point.y()))
        records.append({
            "id": feature.id(),
            "attributes": list(feature.attributes()),
            "geometry": QgsGeometry(feature.geometry()),
            "values": values,
            "xy": xy,
        })
    if not records:
        raise QgsProcessingException("No usable input features were found")
    return records


def output_fields(source_fields, specifications):
    """Append fields without colliding with existing attribute names.

    specifications is a sequence of (key, preferred_name, QVariant type).
    Returns (QgsFields, {key: actual_name}).
    """
    fields = QgsFields(source_fields)
    used = {field.name().lower() for field in fields}
    names = {}
    for key, preferred, field_type in specifications:
        candidate = preferred
        suffix = 2
        while candidate.lower() in used:
            candidate = f"{preferred}_{suffix}"
            suffix += 1
        fields.append(QgsField(candidate, field_type))
        used.add(candidate.lower())
        names[key] = candidate
    return fields, names


def output_feature(record, fields, attributes):
    feature = QgsFeature(fields)
    feature.setGeometry(QgsGeometry(record["geometry"]))
    feature.setAttributes(list(record["attributes"]) + list(attributes))
    return feature


def translate_analysis_error(exc: ValueError) -> QgsProcessingException:
    return QgsProcessingException(str(exc))
