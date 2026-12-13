from qgis.core import (
    QgsProcessing,
    QgsProcessingAlgorithm,
    QgsProcessingException,
    QgsProcessingOutputNumber,
    QgsProcessingParameterEnum,
    QgsProcessingParameterFeatureSink,
    QgsProcessingParameterFeatureSource,
    QgsProcessingParameterField,
    QgsProcessingParameterFileDestination,
    QgsProcessingParameterNumber,
)
from qgis.PyQt.QtCore import QVariant

from ..core.analysis import AnalysisError, compare_predictions
from ..core.qgis_data import output_feature, output_fields, read_records
from ..core.reporting import comparison_report, write_csv


class ComparePredictionsAlgorithm(QgsProcessingAlgorithm):
    INPUT = "INPUT"
    TARGET = "TARGET"
    ENVIRONMENT = "ENVIRONMENT"
    K = "K"
    STANDARDIZE = "STANDARDIZE"
    HETEROGENEITY_K = "HETEROGENEITY_K"
    OUTPUT = "OUTPUT"
    REPORT = "REPORT"
    CSV = "CSV"
    NEAR_RMSE = "NEAR_RMSE"
    SIM_RMSE = "SIM_RMSE"

    def createInstance(self):
        return ComparePredictionsAlgorithm()

    def name(self):
        return "compare_predictions"

    def displayName(self):
        return "Spatial vs Environmental Prediction Comparison"

    def group(self):
        return "Geographic Laws"

    def groupId(self):
        return "geographic_laws"

    def shortHelpString(self):
        return """<html><body>
<h3>Spatial vs Environmental Prediction Comparison</h3>
<p>Uses leave-one-out prediction to compare <b>spatial proximity</b> (First Law) with <b>environmental similarity</b> (Third Law), while mapping <b>local heterogeneity</b> (Second Law).</p>
<p>Input point or polygon features must contain a numeric target and one or more numeric environmental fields. A projected CRS is required for meaningful spatial distances. Non-point geometry is represented by its centroid.</p>
<p>Each feature is predicted from k other features. Spatial neighbours use inverse-distance weights; environmental neighbours use exp(−RMS standardized difference) weights. Positive errors mean overprediction. The better model is selected separately for every feature by absolute error and overall by RMSE.</p>
<p>The heterogeneity index is local standard deviation divided by global standard deviation: Low &lt;0.5, Moderate 0.5–1.0, High ≥1.0.</p>
</body></html>"""

    def initAlgorithm(self, config=None):
        self.addParameter(QgsProcessingParameterFeatureSource(self.INPUT, "Observed point or polygon features", [QgsProcessing.TypeVectorPoint, QgsProcessing.TypeVectorPolygon]))
        self.addParameter(QgsProcessingParameterField(self.TARGET, "Observed target field", parentLayerParameterName=self.INPUT, type=QgsProcessingParameterField.Numeric))
        self.addParameter(QgsProcessingParameterField(self.ENVIRONMENT, "Environmental predictor fields", parentLayerParameterName=self.INPUT, type=QgsProcessingParameterField.Numeric, allowMultiple=True))
        self.addParameter(QgsProcessingParameterNumber(self.K, "Neighbours for each prediction (k)", type=QgsProcessingParameterNumber.Integer, defaultValue=5, minValue=1, maxValue=999))
        self.addParameter(QgsProcessingParameterEnum(self.STANDARDIZE, "Environmental standardization", options=["Z-score", "Min-max"], defaultValue=0))
        self.addParameter(QgsProcessingParameterNumber(self.HETEROGENEITY_K, "Neighbours for heterogeneity scan", type=QgsProcessingParameterNumber.Integer, defaultValue=5, minValue=1, maxValue=999))
        self.addParameter(QgsProcessingParameterFeatureSink(self.OUTPUT, "Prediction comparison"))
        self.addParameter(QgsProcessingParameterFileDestination(self.REPORT, "HTML report (optional)", fileFilter="HTML files (*.html)", optional=True))
        self.addParameter(QgsProcessingParameterFileDestination(self.CSV, "Detailed results CSV (optional)", fileFilter="CSV files (*.csv)", optional=True))
        self.addOutput(QgsProcessingOutputNumber(self.NEAR_RMSE, "Spatial model RMSE"))
        self.addOutput(QgsProcessingOutputNumber(self.SIM_RMSE, "Environmental similarity model RMSE"))

    def processAlgorithm(self, parameters, context, feedback):
        source = self.parameterAsSource(parameters, self.INPUT, context)
        if source is None:
            raise QgsProcessingException("Input layer is required")
        if source.sourceCrs().isGeographic():
            raise QgsProcessingException("Use a projected CRS before comparing spatial distances")
        target = self.parameterAsFields(parameters, self.TARGET, context)[0]
        environment = self.parameterAsFields(parameters, self.ENVIRONMENT, context)
        if not environment:
            raise QgsProcessingException("Select at least one environmental predictor field")
        if target in environment:
            raise QgsProcessingException("The target field cannot also be an environmental predictor")
        records = read_records(source, [target] + environment, True, feedback)
        k = self.parameterAsInt(parameters, self.K, context)
        heterogeneity_k = self.parameterAsInt(parameters, self.HETEROGENEITY_K, context)
        method = "zscore" if self.parameterAsEnum(parameters, self.STANDARDIZE, context) == 0 else "minmax"
        try:
            result = compare_predictions(
                [record["values"][0] for record in records],
                [record["xy"] for record in records],
                [record["values"][1:] for record in records],
                k=k,
                standardization=method,
                heterogeneity_k=heterogeneity_k,
            )
        except AnalysisError as exc:
            raise QgsProcessingException(str(exc)) from exc

        specs = [
            ("observed", "observed", QVariant.Double),
            ("near_pred", "near_pred", QVariant.Double),
            ("sim_pred", "sim_pred", QVariant.Double),
            ("near_error", "near_error", QVariant.Double),
            ("sim_error", "sim_error", QVariant.Double),
            ("better", "better", QVariant.String),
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
        for index, record in enumerate(records):
            if feedback.isCanceled():
                raise QgsProcessingException("Analysis cancelled by user")
            observed = float(record["values"][0])
            near_error = float(result["near_error"][index])
            sim_error = float(result["sim_error"][index])
            local_cv = result["local_cv"][index]
            values = [
                observed,
                float(result["near_pred"][index]),
                float(result["sim_pred"][index]),
                near_error,
                sim_error,
                str(result["better"][index]),
                float(result["local_mean"][index]),
                float(result["local_std"][index]),
                None if local_cv != local_cv else float(local_cv),
                float(result["hetero_idx"][index]),
                str(result["hetero_cls"][index]),
            ]
            sink.addFeature(output_feature(record, fields, values))
            csv_rows.append([record["id"]] + values + [abs(near_error), abs(sim_error)])
            feedback.setProgress(100.0 * (index + 1) / len(records))
        summary = result["summary"]
        report_path = self.parameterAsFileOutput(parameters, self.REPORT, context)
        csv_path = self.parameterAsFileOutput(parameters, self.CSV, context)
        if report_path:
            comparison_report(report_path, summary, target, environment)
        if csv_path:
            headers = ["feature_id", "observed", "near_pred", "sim_pred", "near_error", "sim_error", "better", "local_mean", "local_std", "local_cv", "hetero_idx", "hetero_cls", "abs_near_error", "abs_sim_error"]
            write_csv(csv_path, headers, csv_rows)
        feedback.pushInfo(f"Overall winner by RMSE: {summary['winner']}. Spatial RMSE={summary['near_rmse']:.6g}; similarity RMSE={summary['sim_rmse']:.6g}.")
        results = {self.OUTPUT: dest_id, self.NEAR_RMSE: summary["near_rmse"], self.SIM_RMSE: summary["sim_rmse"]}
        if report_path:
            results[self.REPORT] = report_path
        if csv_path:
            results[self.CSV] = csv_path
        return results
