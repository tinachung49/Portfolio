import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
import pandas as pd

from energy_analytics.exceptions import EnergyDataError, EnergyQueryError
from energy_analytics.query import EnergyQuery


class TestEnergyQuery(unittest.TestCase):
    """Unit and storage integration tests for Subpackage 1 (EnergyQuery)."""

    def setUp(self):
        """Create isolated temporary CSV fixtures before each test method."""
        self.temp_dir = tempfile.TemporaryDirectory()
        self.tmp_path = Path(self.temp_dir.name)

        self.readings_path = self.tmp_path / "readings.csv"
        self.config_path = self.tmp_path / "campus_config.csv"

        # Small, known fixture dataset with normal rows and boundary cases:
        # - Row 1: 2026-05-27 00:00:00 (midnight boundary -> previous day, hour 23, Tuesday, Spring)
        # - Row 2: 2026-07-07 12:15:00 (normal Summer Tuesday reading)
        # - Row 3: 2026-07-07 12:30:00 (zero-unit boundary: 0.0 is valid non-negative)
        # - Row 4: 2026-01-15 08:00:00 (Winter reading for another building)
        readings_df = pd.DataFrame([
            {"buildingID": "BLD-SCI", "meterID": "MTR-SCI-01", "timestamp": "2026-05-27 00:00:00", "units": 42.5},
            {"buildingID": "BLD-SCI", "meterID": "MTR-SCI-01", "timestamp": "2026-07-07 12:15:00", "units": 88.0},
            {"buildingID": "BLD-LIB", "meterID": "MTR-LIB-01", "timestamp": "2026-07-07 12:30:00", "units": 0.0},
            {"buildingID": "BLD-ADM", "meterID": "MTR-ADM-01", "timestamp": "2026-01-15 08:00:00", "units": 15.2},
        ])
        readings_df.to_csv(self.readings_path, index=False)

        config_df = pd.DataFrame([
            {"buildingID": "BLD-SCI", "meterID": "MTR-SCI-01", "faculty": "Science", "meter_scope": "HVAC"},
            {"buildingID": "BLD-LIB", "meterID": "MTR-LIB-01", "faculty": "Academic", "meter_scope": "Lighting"},
            {"buildingID": "BLD-ADM", "meterID": "MTR-ADM-01", "faculty": "Administration", "meter_scope": "HVAC"},
        ])
        config_df.to_csv(self.config_path, index=False)

    def tearDown(self):
        """Remove temporary directory and fixture files after each test."""
        self.temp_dir.cleanup()

    def test_load_and_midnight_boundary_enrichment(self):
        """Verify CSV ingestion, calendar enrichment, and right-labeled midnight attribution."""
        q = EnergyQuery(self.readings_path)

        self.assertEqual(len(q.df), 4)
        for col in ["hour", "day_of_week", "date", "month", "season"]:
            self.assertIn(col, q.df.columns)

        # Boundary case: 2026-05-27 00:00:00 minus 1s -> 2026-05-26, hour 23, Tuesday, Spring
        midnight_df = q.filter(
            buildingID="BLD-SCI",
            meterID="MTR-SCI-01",
            timestamp="2026-05-27 00:00:00",
        )
        self.assertEqual(len(midnight_df), 1)
        self.assertEqual(midnight_df.loc[0, "hour"], 23)
        self.assertEqual(midnight_df.loc[0, "date"], "2026-05-26")
        self.assertEqual(midnight_df.loc[0, "day_of_week"], "Tuesday")
        self.assertEqual(midnight_df.loc[0, "month"], "May")
        self.assertEqual(midnight_df.loc[0, "season"], "Spring")

    def test_filter_single_multi_and_zero_unit_boundary(self):
        """Verify single/multi-ID filtering, chronological sorting, and zero-unit acceptance."""
        q = EnergyQuery(self.readings_path)

        # Single building filter + chronological sort check
        sci_df = q.filter(buildingID="BLD-SCI")
        self.assertEqual(len(sci_df), 2)
        self.assertEqual(set(sci_df["buildingID"].unique()), {"BLD-SCI"})
        self.assertTrue(sci_df["timestamp"].is_monotonic_increasing)

        # Multi-building filter + zero-unit boundary preservation
        multi_df = q.filter(buildingID=["BLD-LIB", "BLD-ADM"])
        self.assertEqual(len(multi_df), 2)
        self.assertEqual(set(multi_df["buildingID"].unique()), {"BLD-LIB", "BLD-ADM"})

        lib_row = q.filter(buildingID="BLD-LIB")
        self.assertEqual(lib_row.loc[0, "units"], 0.0)

    def test_config_join_and_custom_attribute_filtering(self):
        """Verify optional config CSV left-join and filtering on custom metadata columns."""
        q = EnergyQuery(self.readings_path, config_filepath=self.config_path)

        hvac_df = q.filter(meter_scope="HVAC")
        self.assertEqual(len(hvac_df), 3)
        self.assertEqual(set(hvac_df["buildingID"].unique()), {"BLD-SCI", "BLD-ADM"})

        academic_df = q.filter(faculty="Academic")
        self.assertEqual(len(academic_df), 1)
        self.assertEqual(academic_df.loc[0, "buildingID"], "BLD-LIB")

    def test_invalid_inputs_return_empty_dataframe(self):
        """Verify failure/guardrail cases fail cleanly with empty DataFrames."""
        # 1. Missing readings file
        q_missing = EnergyQuery(self.tmp_path / "does_not_exist.csv")
        self.assertTrue(q_missing.df.empty)

        # 2. Non-CSV file extension
        txt_path = self.tmp_path / "readings.txt"
        txt_path.write_text("buildingID,meterID,timestamp,units\n", encoding="utf-8")
        self.assertTrue(EnergyQuery(txt_path).df.empty)

        # 3. Missing required columns
        bad_cols_path = self.tmp_path / "bad_cols.csv"
        pd.DataFrame({"buildingID": ["BLD-SCI"], "units": [10.0]}).to_csv(bad_cols_path, index=False)
        self.assertTrue(EnergyQuery(bad_cols_path).df.empty)

        # 4. Negative units (boundary violation: units < 0)
        neg_units_path = self.tmp_path / "neg_units.csv"
        pd.DataFrame([{
            "buildingID": "BLD-SCI",
            "meterID": "MTR-SCI-01",
            "timestamp": "2026-05-26 00:15:00",
            "units": -0.1,
        }]).to_csv(neg_units_path, index=False)
        self.assertTrue(EnergyQuery(neg_units_path).df.empty)

        # 5. Config without valid join keys
        bad_cfg_path = self.tmp_path / "bad_config.csv"
        pd.DataFrame({"faculty": ["Science"]}).to_csv(bad_cfg_path, index=False)
        self.assertTrue(EnergyQuery(self.readings_path, config_filepath=bad_cfg_path).df.empty)

        
    def test_validation_helpers_raise_energy_data_error(self):
        """Verify internal CSV/schema validation raises EnergyDataError for malformed inputs."""
        q = EnergyQuery(self.readings_path)

        # Missing file
        with self.assertRaises(EnergyDataError):
            q._load_and_validate_readings(self.tmp_path / "missing.csv")

        # Non-CSV extension
        txt_path = self.tmp_path / "wrong_ext.txt"
        txt_path.write_text("buildingID,meterID,timestamp,units\n", encoding="utf-8")
        with self.assertRaises(EnergyDataError):
            q._load_and_validate_readings(txt_path)

        # Empty / unreadable CSV file (triggers EmptyDataError -> EnergyDataError)
        empty_file = self.tmp_path / "empty.csv"
        empty_file.write_text("", encoding="utf-8")
        with self.assertRaises(EnergyDataError):
            q._load_and_validate_readings(empty_file)

        # Missing required columns
        bad_cols = self.tmp_path / "missing_cols.csv"
        pd.DataFrame({"buildingID": ["BLD-SCI"], "units": [10.0]}).to_csv(bad_cols, index=False)
        with self.assertRaises(EnergyDataError):
            q._load_and_validate_readings(bad_cols)

        # Negative units
        neg_units = self.tmp_path / "neg_units.csv"
        pd.DataFrame([{
            "buildingID": "BLD-SCI",
            "meterID": "MTR-SCI-01",
            "timestamp": "2026-05-26 00:15:00",
            "units": -5.0,
        }]).to_csv(neg_units, index=False)
        with self.assertRaises(EnergyDataError):
            q._load_and_validate_readings(neg_units)

        # Config CSV without join keys
        bad_cfg = self.tmp_path / "bad_cfg.csv"
        pd.DataFrame({"faculty": ["Science"]}).to_csv(bad_cfg, index=False)
        with self.assertRaises(EnergyDataError):
            q._load_and_validate_config(bad_cfg)

    def test_init_boundary_handles_energy_data_error_with_message(self):
        """Verify EnergyQuery.__init__ catches EnergyDataError, prints message, and sets empty df."""
        buf = io.StringIO()
        with redirect_stdout(buf):
            q = EnergyQuery(self.tmp_path / "nonexistent.csv")

        self.assertTrue(q.df.empty)
        self.assertIn("[EnergyQuery Error]", buf.getvalue())
        self.assertIn("not found", buf.getvalue())

    def test_filter_raises_energy_query_error_on_invalid_inputs(self):
        """Verify filter() raises EnergyQueryError directly on invalid columns or timestamps."""
        q = EnergyQuery(self.readings_path)

        # Invalid column raises EnergyQueryError with actionable message
        with self.assertRaises(EnergyQueryError) as col_ctx:
            q.filter(non_existent_col="foo")
        self.assertIn("Invalid filter column", str(col_ctx.exception))

        # Unparseable timestamp raises EnergyQueryError with actionable message
        with self.assertRaises(EnergyQueryError) as ts_ctx:
            q.filter(timestamp="not-a-timestamp")
        self.assertIn("Invalid timestamp filter value", str(ts_ctx.exception))


if __name__ == "__main__":
    unittest.main()