import configparser
import csv
import json
import tempfile
import unittest
from pathlib import Path

from geosimilarity_compare.core.reporting import comparison_report, heterogeneity_report, search_report, write_csv


ROOT = Path(__file__).resolve().parents[1]


class ReportTests(unittest.TestCase):
    def test_csv_is_utf8_and_readable(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "result.csv"
            write_csv(str(path), ["name", "score"], [["样本A", 98.5]])
            with path.open(encoding="utf-8-sig") as stream:
                rows = list(csv.reader(stream))
            self.assertEqual(rows[1], ["样本A", "98.5"])

    def test_search_report_contains_method_and_result(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "search.html"
            search_report(str(path), [{"feature_id": 1, "score": 98.2, "distance": 0.1, "rank": 1}], ["elev", "rain"], 1, "zscore")
            content = path.read_text(encoding="utf-8")
            self.assertIn("Third Law", content)
            self.assertIn("98.2", content)
            self.assertIn("Similarity = 100", content)

    def test_comparison_report_contains_all_laws(self):
        summary = {
            "feature_count": 6, "k": 2, "heterogeneity_k": 2, "standardization": "zscore",
            "near_mae": 2.0, "sim_mae": 1.0, "near_rmse": 3.0, "sim_rmse": 1.5,
            "winner": "Environmental similarity", "near_wins": 1, "sim_wins": 5,
            "ties": 0, "mean_hetero_idx": 0.8,
        }
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "comparison.html"
            comparison_report(str(path), summary, "habitat", ["elev", "rain"])
            content = path.read_text(encoding="utf-8")
            self.assertIn("First Law", content)
            self.assertIn("Second Law", content)
            self.assertIn("Third Law", content)
            self.assertIn("<svg", content)

    def test_heterogeneity_report_contains_class_counts(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "heterogeneity.html"
            heterogeneity_report(str(path), {"feature_count": 4, "high": 1, "moderate": 1, "low": 2}, "habitat", 2)
            content = path.read_text(encoding="utf-8")
            self.assertIn("Second Law", content)
            self.assertIn("≥ 1.0", content)


class PackageTests(unittest.TestCase):
    def test_metadata_has_required_local_install_fields(self):
        parser = configparser.ConfigParser()
        parser.read(ROOT / "metadata.txt", encoding="utf-8")
        for key in ["name", "qgisMinimumVersion", "description", "about", "version", "author", "email"]:
            self.assertIn(key, parser["general"])
        self.assertEqual(parser["general"]["hasProcessingProvider"], "yes")

    def test_mandatory_package_files_exist(self):
        for name in ["__init__.py", "metadata.txt", "LICENSE", "README.md", "icon.png"]:
            self.assertTrue((ROOT / name).is_file(), name)

    def test_sample_geojson_is_complete(self):
        data = json.loads((ROOT / "sample_data" / "geolaws_demo.geojson").read_text(encoding="utf-8"))
        self.assertEqual(data["name"], "geolaws_demo")
        self.assertEqual(len(data["features"]), 36)
        required = {"elev_m", "rain_mm", "green_ndvi", "soil_om", "habitat"}
        for feature in data["features"]:
            self.assertTrue(required.issubset(feature["properties"]))
            self.assertEqual(feature["geometry"]["type"], "Point")


if __name__ == "__main__":
    unittest.main()
