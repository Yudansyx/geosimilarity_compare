from qgis.core import (
    QgsProcessingAlgorithm,
    QgsProcessingException,
    QgsProcessingParameterFeatureSink,
    QgsProcessingParameterFeatureSource,
    QgsProcessingParameterField,
    QgsProcessingParameterFileDestination,
    QgsProcessingParameterNumber,
)
from qgis.PyQt.QtCore import QVariant

from ..core.analysis import AnalysisError, local_heterogeneity
from ..core.qgis_compat import FIELD_NUMERIC, NUMBER_INTEGER, SOURCE_VECTOR_POINT, SOURCE_VECTOR_POLYGON
from ..core.qgis_data import output_feature, output_fields, read_records
from ..core.reporting import heterogeneity_report, write_csv


class HeterogeneityScanAlgorithm(QgsProcessingAlgorithm):
    INPUT = "INPUT"
    TARGET = "TARGET"
    K = "K"
    OUTPUT = "OUTPUT"
    REPORT = "REPORT"
    CSV = "CSV"

    def createInstance(self):
        return HeterogeneityScanAlgorithm()

    def name(self):
        return "heterogeneity_scan"

    def displayName(self):
        return "Local Spatial Heterogeneity Scan"

    def group(self):
        return "Geographic Laws"

    def groupId(self):
        return "geographic_laws"

    def shortHelpString(self):
        return """<html><body>
<h3>Local Spatial Heterogeneity Scan</h3>
<p>Maps neighbourhood variability as an operational indicator related to the <b>Second Law of Geography</b>.</p>
<p>For each feature, the local neighbourhood contains the focal feature and its k nearest spatial neighbours. A projected CRS is required; non-point geometry is represented by its centroid.</p>
<p>Heterogeneity index = local population standard deviation ÷ global population standard deviation. Classes: Low &lt;0.5, Moderate 0.5–1.0, High ≥1.0. Local CV is standard deviation divided by absolute local mean and is empty when the mean is zero.</p>
</body></html>"""

    def initAlgorithm(self, config=None):
        self.addParameter(QgsProcessingParameterFeatureSource(self.INPUT, "Input point or polygon features", [SOURCE_VECTOR_POINT, SOURCE_VECTOR_POLYGON]))
        self.addParameter(QgsProcessingParameterField(self.TARGET, "Numeric target field", parentLayerParameterName=self.INPUT, type=FIELD_NUMERIC))
        self.addParameter(QgsProcessingParameterNumber(self.K, "Nearest neighbours (k)", type=NUMBER_INTEGER, defaultValue=5, minValue=1, maxValue=999))
        self.addParameter(QgsProcessingParameterFeatureSink(self.OUTPUT, "Heterogeneity result"))
        self.addParameter(QgsProcessingParameterFileDestination(self.REPORT, "HTML report (optional)", fileFilter="HTML files (*.html)", optional=True))
        self.addParameter(QgsProcessingParameterFileDestination(self.CSV, "Detailed results CSV (optional)", fileFilter="CSV files (*.csv)", optional=True))

    def processAlgorithm(self, parameters, context, feedback):
        source = self.parameterAsSource(parameters, self.INPUT, context)
        if source is None:
            raise QgsProcessingException("Input layer is required")
        if source.sourceCrs().isGeographic():
            raise QgsProcessingException("Use a projected CRS before calculating spatial neighbourhoods")
        target = self.parameterAsFields(parameters, self.TARGET, context)[0]
        records = read_records(source, [target], True, feedback)
        k = self.parameterAsInt(parameters, self.K, context)
        try:
            result = local_heterogeneity([r["values"][0] for r in records], [r["xy"] for r in records], k)
        except AnalysisError as exc:
            raise QgsProcessingException(str(exc)) from exc
        specs = [
            ("local_mean", "local_mean", QVariant.Double),
            ("local_std", "local_std", QVariant.Double),
            ("local_cv", "local_cv", QVariant.Double),
            ("hetero_idx", "hetero_idx", QVariant.Double),
            ("hetero_cls", "hetero_cls", QVariant.String),
        ]
        fields, names = output_fields(source.fields(), specs)
        sink, dest_id = self.parameterAsSink(parameters, self.OUTPUT, context, fields, source.wkbType(), source.sourceCrs())
        if sink is None:
            raise QgsProcessingException("Could not create output layer")
        csv_rows = []
        counts = {"Low": 0, "Moderate": 0, "High": 0}
        for index, record in enumerate(records):
            if feedback.isCanceled():
                raise QgsProcessingException("Analysis cancelled by user")
            category = str(result["hetero_cls"][index])
            counts[category] += 1
            local_cv = result["local_cv"][index]
            values = [float(result["local_mean"][index]), float(result["local_std"][index]), None if local_cv != local_cv else float(local_cv), float(result["hetero_idx"][index]), category]
            sink.addFeature(output_feature(record, fields, values))
            csv_rows.append([record["id"]] + values)
            feedback.setProgress(100.0 * (index + 1) / len(records))
        summary = {"feature_count": len(records), "k": k, "low": counts["Low"], "moderate": counts["Moderate"], "high": counts["High"]}
        report_path = self.parameterAsFileOutput(parameters, self.REPORT, context)
        csv_path = self.parameterAsFileOutput(parameters, self.CSV, context)
        if report_path:
            heterogeneity_report(report_path, summary, target, k)
        if csv_path:
            write_csv(csv_path, ["feature_id", "local_mean", "local_std", "local_cv", "hetero_idx", "hetero_cls"], csv_rows)
        feedback.pushInfo(f"Heterogeneity scan: {counts['High']} High, {counts['Moderate']} Moderate, {counts['Low']} Low.")
        results = {self.OUTPUT: dest_id}
        if report_path:
            results[self.REPORT] = report_path
        if csv_path:
            results[self.CSV] = csv_path
        return results
