from qgis.core import (
    QgsProcessing,
    QgsProcessingAlgorithm,
    QgsProcessingException,
    QgsProcessingParameterBoolean,
    QgsProcessingParameterEnum,
    QgsProcessingParameterFeatureSource,
    QgsProcessingParameterFeatureSink,
    QgsProcessingParameterField,
    QgsProcessingParameterFileDestination,
    QgsProcessingParameterNumber,
)
from qgis.PyQt.QtCore import QVariant

from ..core.analysis import AnalysisError, similarity_to_reference
from ..core.qgis_data import output_feature, output_fields, read_records
from ..core.reporting import search_report, write_csv


class SimilaritySearchAlgorithm(QgsProcessingAlgorithm):
    INPUT = "INPUT"
    REFERENCE = "REFERENCE"
    SELECTED = "SELECTED"
    FIELDS = "FIELDS"
    STANDARDIZE = "STANDARDIZE"
    TOP_N = "TOP_N"
    OUTPUT = "OUTPUT"
    REPORT = "REPORT"
    CSV = "CSV"

    def createInstance(self):
        return SimilaritySearchAlgorithm()

    def name(self):
        return "similarity_search"

    def displayName(self):
        return "Geographic Similarity Search"

    def group(self):
        return "Geographic Laws"

    def groupId(self):
        return "geographic_laws"

    def shortHelpString(self):
        return """<html><body>
<h3>Geographic Similarity Search</h3>
<p>Ranks candidate features by similarity to one or more reference features, applying the <b>Third Law of Geography</b>.</p>
<p>Reference and candidate layers must contain the same numeric environmental fields. Select <i>Use selected reference features only</i> to use the current selection in the reference layer.</p>
<p><b>Method:</b> all profiles are standardized together. Distance is root-mean-square standardized attribute difference from the mean reference profile. Similarity = 100 × exp(−distance). Identical profiles score 100; scores are not probabilities.</p>
<p>The optional CSV and HTML report contain the ranked results and method notes.</p>
</body></html>"""

    def initAlgorithm(self, config=None):
        self.addParameter(QgsProcessingParameterFeatureSource(self.INPUT, "Candidate features", [QgsProcessing.TypeVector]))
        self.addParameter(QgsProcessingParameterFeatureSource(self.REFERENCE, "Reference features", [QgsProcessing.TypeVector]))
        self.addParameter(QgsProcessingParameterBoolean(self.SELECTED, "Use selected reference features only", defaultValue=True))
        self.addParameter(QgsProcessingParameterField(self.FIELDS, "Environmental fields (same names in both layers)", parentLayerParameterName=self.INPUT, type=QgsProcessingParameterField.Numeric, allowMultiple=True))
        self.addParameter(QgsProcessingParameterEnum(self.STANDARDIZE, "Standardization", options=["Z-score", "Min-max"], defaultValue=0))
        self.addParameter(QgsProcessingParameterNumber(self.TOP_N, "Keep only top N candidates (0 = all)", type=QgsProcessingParameterNumber.Integer, defaultValue=0, minValue=0, maxValue=1000000))
        self.addParameter(QgsProcessingParameterFeatureSink(self.OUTPUT, "Similarity ranking"))
        self.addParameter(QgsProcessingParameterFileDestination(self.REPORT, "HTML report (optional)", fileFilter="HTML files (*.html)", optional=True))
        self.addParameter(QgsProcessingParameterFileDestination(self.CSV, "Ranking CSV (optional)", fileFilter="CSV files (*.csv)", optional=True))

    def processAlgorithm(self, parameters, context, feedback):
        candidate_source = self.parameterAsSource(parameters, self.INPUT, context)
        reference_source = self.parameterAsSource(parameters, self.REFERENCE, context)
        if candidate_source is None or reference_source is None:
            raise QgsProcessingException("Both candidate and reference layers are required")
        fields = self.parameterAsFields(parameters, self.FIELDS, context)
        if not fields:
            raise QgsProcessingException("Select at least one environmental field")
        candidates = read_records(candidate_source, fields, False, feedback)
        references = read_records(reference_source, fields, False, feedback)
        if self.parameterAsBoolean(parameters, self.SELECTED, context):
            reference_layer = self.parameterAsVectorLayer(parameters, self.REFERENCE, context)
            selected_ids = set(reference_layer.selectedFeatureIds()) if reference_layer is not None else set()
            if not selected_ids:
                raise QgsProcessingException("No reference features are selected; select features or disable 'Use selected reference features only'")
            references = [record for record in references if record["id"] in selected_ids]
        if not references:
            raise QgsProcessingException("The reference selection is empty")
        method = "zscore" if self.parameterAsEnum(parameters, self.STANDARDIZE, context) == 0 else "minmax"
        try:
            analysis = similarity_to_reference([r["values"] for r in references], [r["values"] for r in candidates], method)
        except AnalysisError as exc:
            raise QgsProcessingException(str(exc)) from exc

        specs = [
            ("score", "sim_score", QVariant.Double),
            ("distance", "sim_dist", QVariant.Double),
            ("rank", "sim_rank", QVariant.Int),
            ("ref_count", "ref_count", QVariant.Int),
        ]
        fields_out, names = output_fields(candidate_source.fields(), specs)
        sink, dest_id = self.parameterAsSink(parameters, self.OUTPUT, context, fields_out, candidate_source.wkbType(), candidate_source.sourceCrs())
        if sink is None:
            raise QgsProcessingException("Could not create output layer")
        top_n = self.parameterAsInt(parameters, self.TOP_N, context)
        ranked = sorted(zip(candidates, analysis["score"], analysis["distance"], analysis["rank"]), key=lambda row: row[3])
        report_rows = []
        kept = 0
        for index, (record, score, distance, rank) in enumerate(ranked):
            if feedback.isCanceled():
                raise QgsProcessingException("Analysis cancelled by user")
            row = {"feature_id": record["id"], "score": float(score), "distance": float(distance), "rank": int(rank)}
            report_rows.append(row)
            if top_n and rank > top_n:
                continue
            feature = output_feature(record, fields_out, [float(score), float(distance), int(rank), len(references)])
            sink.addFeature(feature)
            kept += 1
            feedback.setProgress(100.0 * (index + 1) / len(ranked))
        if kept == 0:
            raise QgsProcessingException("No candidates matched the requested output filter")

        report_path = self.parameterAsFileOutput(parameters, self.REPORT, context)
        csv_path = self.parameterAsFileOutput(parameters, self.CSV, context)
        if report_path:
            search_report(report_path, report_rows, fields, len(references), method)
        if csv_path:
            write_csv(csv_path, ["feature_id", "similarity_score", "standardized_distance", "rank"], [[r["feature_id"], r["score"], r["distance"], r["rank"]] for r in report_rows])
        feedback.pushInfo(f"Ranked {len(ranked)} candidates using {len(references)} reference features; wrote {kept} features.")
        results = {self.OUTPUT: dest_id}
        if report_path:
            results[self.REPORT] = report_path
        if csv_path:
            results[self.CSV] = csv_path
        return results
