import contextlib
import io
import tempfile
import unittest
from pathlib import Path
import pandas as pd

from energy_analytics.exceptions import EnergySummarizationError
from energy_analytics.query.query import EnergyQuery
from energy_analytics.summarize.summary import EnergySummarizer, summarize_energy


class TestEnergySummarizer(unittest.TestCase):

    def setUp(self):
        # Create an isolated temporary directory and small known dataset for independent tests
        self.test_dir = tempfile.TemporaryDirectory()
        self.tmp_path = Path(self.test_dir.name)
        self.csv_path = self.tmp_path / "summary_sample.csv"

        # 2026-06-01 is Monday (Summer), 2026-06-05 is Friday (Summer)
        sample_data = pd.DataFrame([
            {"buildingID": "BLD-A", "meterID": "MTR-1", "timestamp": "2026-06-01 08:15:00", "units": 10.0},
            {"buildingID": "BLD-A", "meterID": "MTR-1", "timestamp": "2026-06-01 09:15:00", "units": 30.0},
            {"buildingID": "BLD-A", "meterID": "MTR-2", "timestamp": "2026-06-05 10:15:00", "units": 21.0},
            {"buildingID": "BLD-B", "meterID": "MTR-3", "timestamp": "2026-06-05 11:15:00", "units": 50.0},
        ])
        sample_data.to_csv(self.csv_path, index=False)
        self.query = EnergyQuery(self.csv_path)
        self.summarizer = EnergySummarizer(self.query)

    def tearDown(self):
        # Clean up temporary resources after each test
        self.test_dir.cleanup()

    def test_1d_asset_benchmarking_metrics(self):
        """[Normal] Verify total, average, and peak unit calculations grouped by buildingID."""
        res = self.summarizer.summarize(group_by="buildingID")
        self.assertEqual(len(res), 2)

        # Independent expectation for BLD-A: sum=61.0, mean=20.33, max=30.0
        self.assertEqual(res.loc[0, "buildingID"], "BLD-A")
        self.assertEqual(res.loc[0, "total_units"], 61.0)
        self.assertEqual(res.loc[0, "avg_units"], 20.33)
        self.assertEqual(res.loc[0, "peak_units"], 30.0)

        # Independent expectation for BLD-B: sum=50.0, mean=50.0, max=50.0
        self.assertEqual(res.loc[1, "buildingID"], "BLD-B")
        self.assertEqual(res.loc[1, "total_units"], 50.0)
        self.assertEqual(res.loc[1, "avg_units"], 50.0)
        self.assertEqual(res.loc[1, "peak_units"], 50.0)

    def test_temporal_calendar_sorting(self):
        """[Boundary] Verify day_of_week grouping sorts Monday before Tuesday instead of alphabetically."""
        res = self.summarizer.summarize(group_by="day_of_week")
        self.assertEqual(list(res["day_of_week"]), ["Monday", "Friday"])
        self.assertEqual(list(res["total_units"]), [40.0, 71.0])

    def test_filtered_subgroup_and_2d_grouping(self):
        """[Normal] Verify multi-column grouping and filter forwarding in summarize()."""
        res = self.summarizer.summarize(
            group_by=["day_of_week", "hour"],
            buildingID="BLD-A",
        )
        self.assertEqual(len(res), 3)
        self.assertEqual(list(res.columns), ["day_of_week", "hour", "total_units", "avg_units", "peak_units"])

    def test_summarize_energy_wrapper_with_config_storage(self):
        """[Integration] Verify summarize_energy() wrapper loads readings + custom config.csv from storage."""
        config_path = self.tmp_path / "custom_config.csv"
        pd.DataFrame([
            {"buildingID": "BLD-A", "zone_type": "Academic"},
            {"buildingID": "BLD-B", "zone_type": "Housing"},
        ]).to_csv(config_path, index=False)

        res = summarize_energy(
            self.csv_path,
            group_by="zone_type",
            config_filepath=config_path,
            day_of_week="Friday",
        )
        self.assertEqual(len(res), 2)
        self.assertEqual(list(res["zone_type"]), ["Academic", "Housing"])
        self.assertEqual(list(res["total_units"]), [21.0, 50.0])

    def test_empty_results_and_invalid_groupby_guardrails(self):
        """[Failure] Verify guardrails return empty DataFrames for unmatched filters or invalid group_by."""
        # Zero-row filter match
        empty_filter_res = self.summarizer.summarize(group_by="buildingID", buildingID="BLD-NOT-EXIST")
        self.assertTrue(empty_filter_res.empty)

        # Non-existent column name
        invalid_col_res = self.summarizer.summarize(group_by="invalid_column")
        self.assertTrue(invalid_col_res.empty)

        # 'units' is explicitly disallowed as a group_by column
        units_groupby_res = self.summarizer.summarize(group_by="units")
        self.assertTrue(units_groupby_res.empty)

        # Empty list
        empty_list_res = self.summarizer.summarize(group_by=[])
        self.assertTrue(empty_list_res.empty)

        # Duplicate grouping columns
        duplicate_res = self.summarizer.summarize(group_by=["buildingID", "buildingID"])
        self.assertTrue(duplicate_res.empty)

    def test_validate_group_by_raises_summarization_error_for_invalid_inputs(self):
        """[Failure] Verify _validate_group_by() raises EnergySummarizationError for invalid or duplicate inputs."""
        available_cols = list(self.query.df.columns)
        invalid_cases = [
            ("non_existent_column", "invalid_column"),
            ("non_existent_in_list", ["buildingID", "missing_col"]),
            ("disallowed_metric_column", "units"),
            ("disallowed_metric_in_list", ["buildingID", "units"]),
            ("empty_list", []),
            ("empty_tuple", ()),
            ("empty_string", ""),
            ("none_value", None),
            ("non_string_element", ["buildingID", 123]),
            ("duplicate_columns_list", ["buildingID", "buildingID"]),
            ("duplicate_columns_tuple", ("day_of_week", "hour", "day_of_week")),
        ]
        for label, group_by_value in invalid_cases:
            with self.subTest(case=label, group_by=group_by_value):
                with self.assertRaises(EnergySummarizationError):
                    self.summarizer._validate_group_by(group_by_value, available_cols)

    def test_boundary_catches_error_warns_and_returns_empty_dataframe(self):
        """[Failure] Verify summarize() catches EnergySummarizationError, prints actionable warnings, and returns empty DataFrame."""
        boundary_cases = [
            ("non_existent_column", "invalid_column", "invalid_column"),
            ("disallowed_metric_column", "units", "units"),
            ("empty_list", [], "Invalid group_by"),
            ("duplicate_columns", ["buildingID", "buildingID"], "Duplicate"),
        ]
        for label, group_by_value, expected_snippet in boundary_cases:
            with self.subTest(case=label, group_by=group_by_value):
                stdout_buf = io.StringIO()
                with contextlib.redirect_stdout(stdout_buf):
                    res = self.summarizer.summarize(group_by=group_by_value)

                output = stdout_buf.getvalue()
                self.assertIsInstance(res, pd.DataFrame)
                self.assertTrue(res.empty)
                self.assertIn("Warning:", output)
                self.assertIn(expected_snippet, output)

    def test_summarize_energy_wrapper_handles_invalid_and_duplicate_group_by(self):
        """[Failure] Verify summarize_energy() catches EnergySummarizationError cleanly at the user boundary."""
        wrapper_cases = [
            ("duplicate_columns", ["buildingID", "buildingID"], "Duplicate"),
            ("disallowed_metric", "units", "units"),
            ("non_existent_column", "invalid_column", "invalid_column"),
        ]
        for label, group_by_value, expected_snippet in wrapper_cases:
            with self.subTest(case=label, group_by=group_by_value):
                stdout_buf = io.StringIO()
                with contextlib.redirect_stdout(stdout_buf):
                    res = summarize_energy(self.csv_path, group_by=group_by_value)

                output = stdout_buf.getvalue()
                self.assertIsInstance(res, pd.DataFrame)
                self.assertTrue(res.empty)
                self.assertIn("Warning:", output)
                self.assertIn(expected_snippet, output)


if __name__ == "__main__":
    unittest.main()
