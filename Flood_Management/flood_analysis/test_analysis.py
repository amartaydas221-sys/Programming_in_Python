import json
import threading
import unittest
from http.server import ThreadingHTTPServer
from urllib.request import Request, urlopen
from urllib.error import HTTPError

from app import FloodManagementHandler
from flood_analysis.analysis import (
    DAMAGE_SCORES,
    DEPTH_SCORES,
    FLOOD_FREQUENCY_SCORES,
    HOUSEHOLD_SCORES,
    analyze_survey,
)


class SurveyAnalysisTests(unittest.TestCase):
    def test_survey_cleaning_and_calculations(self):
        report = analyze_survey()

        self.assertEqual(report["cleaning"]["responses_before_cleaning"], 35)
        self.assertEqual(report["cleaning"]["duplicates_removed"], 4)
        self.assertEqual(report["cleaning"]["invalid_responses_removed"], 1)
        self.assertEqual(report["cleaning"]["missing_depth_values_filled"], 2)
        self.assertEqual(report["cleaning"]["responses_after_cleaning"], 30)
        self.assertEqual(report["summary"]["shelter_requests"], 13)
        self.assertEqual(report["summary"]["shelter_percentage"], 43.3)
        self.assertEqual(
            {item["item"]: item["households"] for item in report["relief_needs"]},
            {
                "Drinking water": 21,
                "Dry food": 14,
                "Rice": 9,
                "Medicine": 17,
            },
        )

    def test_model_metrics_cover_the_test_set(self):
        report = analyze_survey()
        metrics = report["model_metrics"]
        self.assertEqual(
            sum(sum(row) for row in metrics["random_forest_confusion_matrix"]),
            metrics["test_responses"],
        )
        self.assertAlmostEqual(
            sum(item["importance"] for item in metrics["feature_importance"]),
            1.0,
        )
        self.assertEqual(len(metrics["supervised_benchmark"]), 6)
        for model in metrics["supervised_benchmark"]:
            matrix = model["confusion_matrix"]
            self.assertEqual(len(matrix), 2)
            self.assertTrue(all(len(row) == 2 for row in matrix))
            self.assertGreaterEqual(model["train_accuracy"], 0)
            self.assertLessEqual(model["train_accuracy"], 100)
            self.assertEqual(
                sum(sum(row) for row in matrix),
                metrics["test_responses"],
            )
            correct_predictions = matrix[0][0] + matrix[1][1]
            self.assertAlmostEqual(
                model["accuracy"],
                correct_predictions * 100 / metrics["test_responses"],
            )
            self.assertEqual(
                model["accuracy_gap"],
                round(model["train_accuracy"] - model["accuracy"], 2),
            )
        random_forest_benchmark = next(
            item
            for item in metrics["supervised_benchmark"]
            if item["model_name"] == "Random Forest"
        )
        self.assertEqual(
            random_forest_benchmark["confusion_matrix"],
            metrics["random_forest_confusion_matrix"],
        )
        self.assertEqual(
            random_forest_benchmark["accuracy"],
            round(metrics["random_forest_accuracy"] * 100, 2),
        )
        self.assertEqual(len(metrics["regression_benchmark"]), 3)
        self.assertEqual(
            {item["model_name"] for item in metrics["regression_benchmark"]},
            {
                "Linear Regression",
                "Decision Tree Regressor",
                "Random Forest Regressor",
            },
        )
        self.assertTrue(
            all(
                item["mae"] >= 0 and item["rmse"] >= 0
                for item in metrics["regression_benchmark"]
            )
        )
        self.assertEqual(len(metrics["pca_explained_variance"]), 2)
        self.assertTrue(
            all(0 <= value <= 1 for value in metrics["pca_explained_variance"])
        )
        self.assertLessEqual(sum(metrics["pca_explained_variance"]), 1)
        self.assertEqual(len(metrics["risk_segments"]), 3)
        self.assertEqual(
            sum(item["households"] for item in report["relief_by_area"]),
            report["cleaning"]["responses_after_cleaning"],
        )
        self.assertEqual(
            sum(item["households"] for item in report["damage_summary"]),
            report["cleaning"]["responses_after_cleaning"],
        )
        self.assertEqual(
            report["user_perception"][-1]["benefit_counts"]["All"],
            report["cleaning"]["responses_after_cleaning"],
        )


class AnalysisApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), FloodManagementHandler)
        cls.server_thread = threading.Thread(target=cls.server.serve_forever)
        cls.server_thread.start()
        cls.base_url = f"http://127.0.0.1:{cls.server.server_port}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.server_thread.join()

    def test_analysis_endpoint_returns_calculations(self):
        with urlopen(f"{self.base_url}/api/analysis") as response:
            result = json.load(response)

        self.assertEqual(result["summary"]["shelter_requests"], 13)
        self.assertEqual(result["model_metrics"]["test_responses"], 8)

    def test_home_page_links_to_survey_analysis(self):
        with urlopen(self.base_url) as response:
            page = response.read().decode("utf-8")

        self.assertIn('href="#analysis">Survey Analysis</a>', page)

    def test_analysis_image_assets_are_served_as_png(self):
        image_names = (
            "classification_confusion_matrices.png",
            "classification_roc_and_accuracy.png",
            "decision_tree_shelter_prediction.png",
            "linear_regression_actual_vs_predicted.png",
            "random_forest_feature_importance.png",
        )
        for image_name in image_names:
            with self.subTest(image_name=image_name):
                with urlopen(f"{self.base_url}/Image/{image_name}") as response:
                    self.assertEqual(response.headers["Content-Type"], "image/png")
                    self.assertEqual(response.read(8), b"\x89PNG\r\n\x1a\n")

    def test_assessment_endpoint_validates_inputs_and_returns_probability(self):
        values = {
            "area_type": "Riverbank area",
            "water_depth": next(iter(DEPTH_SCORES)),
            "damage_severity": next(iter(DAMAGE_SCORES)),
            "household_size": next(iter(HOUSEHOLD_SCORES)),
            "flood_frequency": next(iter(FLOOD_FREQUENCY_SCORES)),
        }
        request = Request(
            f"{self.base_url}/api/analysis/assess",
            data=json.dumps(values).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(request) as response:
            result = json.load(response)

        self.assertIsInstance(result["shelter_required"], bool)
        self.assertGreaterEqual(result["probability"], 0)
        self.assertLessEqual(result["probability"], 100)
        self.assertEqual(len(result["classifier_predictions"]), 6)
        self.assertTrue(
            all(
                0 <= item["probability"] <= 100
                for item in result["classifier_predictions"].values()
            )
        )
        self.assertGreaterEqual(result["predicted_damage_score"], 0)
        self.assertIsInstance(result["vulnerability_tier"], str)

        values["water_depth"] = "Unknown depth"
        invalid_request = Request(
            f"{self.base_url}/api/analysis/assess",
            data=json.dumps(values).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with self.assertRaises(HTTPError) as context:
            urlopen(invalid_request)
        self.assertEqual(context.exception.code, 400)
        context.exception.close()


if __name__ == "__main__":
    unittest.main()
