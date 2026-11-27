"""Focused tests for notebook-output extraction; no model training."""

import json
import tempfile
import unittest
from pathlib import Path

from build_comparison_page import extract_output


class ComparisonExtractionTests(unittest.TestCase):
    def extract(self, text: str) -> list[dict[str, str]]:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "output.json"
            path.write_text(json.dumps([{"outputItems": [{
                "mimeType": "application/vnd.code.notebook.stdout", "data": text,
            }]}]), encoding="utf-8")
            return extract_output(path)

    def test_negative_scores_and_failed_configuration_are_not_dropped(self):
        rows = self.extract(
            "Error evaluando AdvancedRegressionModel(polynomial, degree=3, transformation=log): Input contains infinity\n"
            "Fitting 5 folds for each of 10 candidates, totalling 50 fits\n"
            "name r2 rmse status\n"
            "0 StandardLinearModel(transformation=log) -1927.7655 1678402194.3900 Invalido\n"
            "1 DecisionTreeRegressor (Arbol de Decision) 0.9066 11681647.9800 Válido [0.78, 0.95]\n"
            ">>> Modelo Ganador Seleccionado: DecisionTreeRegressor <<<\n"
        )
        self.assertEqual(len(rows), 3)
        self.assertEqual(rows[0]["R2"], "-1927.7655")
        self.assertEqual(rows[1]["Seleccionado"], "true")
        self.assertEqual(rows[2]["R2"], "")
        self.assertEqual(rows[2]["RMSE"], "")
        self.assertTrue(rows[2]["Estado"].startswith("Fallo:"))

    def test_malformed_printed_row_is_an_explicit_error(self):
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            self.extract(
                "name r2 rmse status\n"
                "0 StandardLinearModel(transformation=linear) truncated\n"
                "1 DecisionTreeRegressor (Arbol de Decision) 0.9066 11681647.98 Válido [0.78, 0.95]\n"
                ">>> Modelo Ganador Seleccionado: DecisionTreeRegressor <<<\n"
            )

    def test_tuning_parameters_cannot_be_inferred_from_another_run(self):
        rows = self.extract(
            "name r2 rmse status\n"
            "0 DecisionTreeRegressor (Arbol de Decision) 0.9066 11681647.98 Válido [0.78, 0.95]\n"
            "1 DecisionTreeRegressor (Tuned) 0.8685 13855971.73 Válido [0.78, 0.95]\n"
            ">>> Modelo Ganador Seleccionado: DecisionTreeRegressor <<<\n"
        )
        self.assertEqual(rows[1]["Version"], "Optimizado")
        self.assertIn("no publicados", rows[1]["Parametros"])
        self.assertNotIn("max_depth=10", rows[1]["Parametros"])


if __name__ == "__main__":
    unittest.main()
