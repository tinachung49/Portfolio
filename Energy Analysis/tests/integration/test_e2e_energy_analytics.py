import os
import tempfile
import unittest
import matplotlib.pyplot as plt
from matplotlib.figure import Figure

from energy_analytics.query.query import EnergyQuery
from energy_analytics.summarize.summary import summarize_energy
from energy_analytics.visualize.barline import plot_barline
from energy_analytics.visualize.heatmap import plot_heatmap


class TestEnergyAnalyticsPipeline(unittest.TestCase):
    """End-to-end integration tests exercising real CSV storage across query, summarize, and visualize."""

    def setUp(self):
        """Create an isolated temporary directory with known readings and config CSVs."""
        self.temp_dir = tempfile.TemporaryDirectory()
        self.readings_path = os.path.join(self.temp_dir.name, "test_readings.csv")
        self.config_path = os.path.join(self.temp_dir.name, "test_config.csv")

        with open(self.readings_path, "w", encoding="utf-8") as f:
            f.write(
                "buildingID,meterID,timestamp,units\n"
                "BLD-SCI,MTR-SCI-01,2026-05-26 00:15:00,20.0\n"
                "BLD-SCI,MTR-SCI-01,2026-05-27 00:00:00,40.0\n"
                "BLD-LIB,MTR-LIB-01,2026-05-26 10:00:00,15.0\n"
            )

        with open(self.config_path, "w", encoding="utf-8") as f:
            f.write(
                "buildingID,meterID,faculty,building_name,meter_type,area_sqm\n"
                "BLD-SCI,MTR-SCI-01,Science,Science Building,Electricity,12500\n"
                "BLD-LIB,MTR-LIB-01,Academic,Main Library,Electricity,9800\n"
            )

    def tearDown(self):
        """Close all Matplotlib figures and remove temporary directory."""
        plt.close("all")
        self.temp_dir.cleanup()

    def test_plot_barline_from_stored_csv_and_config(self):
        """[Normal] Verify end-to-end barline chart using real CSV storage and config enrichment."""
        query = EnergyQuery(self.readings_path, config_filepath=self.config_path)
        fig = plot_barline(
            query,
            group_by="faculty",
            metric="total_units",
            title="Total Usage by Faculty",
        )

        self.assertIsInstance(fig, Figure)
        ax = fig.axes[0]
        # Academic = 15.0; Science = 20.0 + 40.0 = 60.0
        self.assertEqual([t.get_text() for t in ax.get_xticklabels()], ["Academic", "Science"])
        self.assertEqual(list(ax.lines[0].get_ydata()), [15.0, 60.0])

    def test_readings_only_pipeline_without_config_file(self):
        """[Normal] Verify end-to-end query, summarize_energy, and plot_barline without config.csv."""
        summary = summarize_energy(self.readings_path, group_by="buildingID")

        self.assertEqual(list(summary["buildingID"]), ["BLD-LIB", "BLD-SCI"])
        self.assertEqual(list(summary["peak_units"]), [15.0, 40.0])

        query = EnergyQuery(self.readings_path)
        fig = plot_barline(query, group_by="buildingID", metric="peak_units")
        self.assertIsInstance(fig, Figure)
        self.assertEqual(list(fig.axes[0].lines[0].get_ydata()), [15.0, 40.0])

    def test_plot_heatmap_midnight_attribution_from_stored_csv(self):
        """[Boundary] Verify right-labeled midnight reading (00:00:00 -> previous day hour 23) in heatmap."""
        query = EnergyQuery(self.readings_path, config_filepath=self.config_path)
        fig = plot_heatmap(
            query,
            mode=("day_of_week", "hour"),
            metric="avg_units",
            buildingID="BLD-SCI",
        )

        self.assertIsInstance(fig, Figure)
        ax = fig.axes[0]
        # 2026-05-26 00:15:00 (hour 0) and 2026-05-27 00:00:00 (hour 23) both map to Tuesday
        self.assertEqual([t.get_text() for t in ax.get_yticklabels()], ["Tuesday"])
        self.assertEqual([t.get_text() for t in ax.get_xticklabels()], ["0", "23"])

    def test_pipeline_handles_missing_csv_file_gracefully(self):
        """[Failure] Verify missing CSV storage produces empty query and visualizers return None."""
        missing_path = os.path.join(self.temp_dir.name, "non_existent_file.csv")
        bad_query = EnergyQuery(missing_path)

        with self.subTest(chart="barline"):
            self.assertIsNone(plot_barline(bad_query))

        with self.subTest(chart="heatmap"):
            self.assertIsNone(plot_heatmap(bad_query))

    def test_pipeline_handles_malformed_csv_schema_gracefully(self):
        """[Failure] Verify CSV on disk missing required 'units' column degrades cleanly across pipeline."""
        bad_schema_path = os.path.join(self.temp_dir.name, "malformed_readings.csv")
        with open(bad_schema_path, "w", encoding="utf-8") as f:
            f.write("buildingID,meterID,timestamp\nBLD-SCI,MTR-SCI-01,2026-05-26 00:15:00\n")

        with self.subTest(step="summarize_energy"):
            self.assertTrue(summarize_energy(bad_schema_path).empty)

        bad_query = EnergyQuery(bad_schema_path)
        with self.subTest(step="plot_barline"):
            self.assertIsNone(plot_barline(bad_query))

        with self.subTest(step="plot_heatmap"):
            self.assertIsNone(plot_heatmap(bad_query))


if __name__ == "__main__":
    unittest.main()
