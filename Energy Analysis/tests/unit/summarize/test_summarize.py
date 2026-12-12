import tempfile
import unittest
from pathlib import Path
import pandas as pd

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
