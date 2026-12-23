import unittest
from unittest.mock import Mock
import matplotlib.pyplot as plt
from matplotlib.figure import Figure
import pandas as pd

from energy_analytics.visualize.barline import BarLineVisualizer, plot_barline
from energy_analytics.visualize.base import EnergyVisualizer
from energy_analytics.exceptions import EnergyVisualizationError


class TestBarLineVisualizer(unittest.TestCase):
    """Unit tests for BarLineVisualizer and plot_barline()."""

    def setUp(self):
        """Prepare deterministic in-memory readings matching demo schema."""
        self.sample_df = pd.DataFrame({
            "buildingID": ["BLD-ADM", "BLD-ADM", "BLD-SCI"],
            "meterID": ["MTR-ADM-01", "MTR-ADM-01", "MTR-SCI-01"],
            "hour":[8, 9, 10],
            "day_of_week": ["Wednesday", "Wednesday", "Thursday"],
            "month": ["May", "May", "May"],
            "season": ["Spring", "Spring", "Spring"],
            "units": [10.0, 30.0, 50.0],
        })
        self.mock_query = Mock()
        self.mock_query.filter.return_value = self.sample_df.copy()

    def tearDown(self):
        """Close all Matplotlib figures after each test."""
        plt.close("all")

    
    def test_barline_generates_default_title_when_omitted(self):
        """[Normal] Verify automatic title formatting when title=None."""
        fig = plot_barline(self.mock_query, group_by="buildingID", metric="total_units")
        self.assertIsInstance(fig, Figure)
        self.assertTrue(len(fig.axes[0].get_title()) > 0)

    
    def test_barline_renders_bars_and_line_with_expected_values(self):
        """[Normal] Verify child inheritance and rendered bar patches and line data."""
        visualizer = BarLineVisualizer(self.mock_query)
        self.assertIsInstance(visualizer, EnergyVisualizer)

        fig = plot_barline(
            self.mock_query,
            group_by="buildingID",
            metric="total_units",
            title="Total Energy Units by Building",
        )

        self.assertIsInstance(fig, Figure)
        ax = fig.axes[0]
        self.assertEqual(ax.get_title(), "Total Energy Units by Building")
        self.assertEqual(ax.get_ylabel(), "Total Units (kWh)")
        # BLD-ADM = 10 + 30 = 40.0; BLD-SCI = 50.0
        self.assertEqual(len(ax.patches), 2)
        self.assertEqual(len(ax.lines), 1)
        self.assertEqual(list(ax.lines[0].get_ydata()), [40.0, 50.0])

    def test_barline_preserves_calendar_order_on_xaxis(self):
        """[Normal] Verify day_of_week grouping plots Wednesday before Thursday."""
        fig = plot_barline(self.mock_query, group_by="day_of_week", metric="peak_units")

        self.assertIsInstance(fig, Figure)
        ax = fig.axes[0]
        x_labels = [t.get_text() for t in ax.get_xticklabels()]
        self.assertEqual(x_labels, ["Wednesday", "Thursday"])
        # Wednesday peak = 30.0, Thursday peak = 50.0
        self.assertEqual(list(ax.lines[0].get_ydata()), [30.0, 50.0])


    def test_barline_single_group_boundary_case(self):
        """[Boundary] Verify rendering when data has only one X-axis category."""
        single_df = self.sample_df[self.sample_df["buildingID"] == "BLD-ADM"]
        self.mock_query.filter.return_value = single_df

        fig = plot_barline(self.mock_query, group_by="buildingID", metric="avg_units")

        self.assertIsInstance(fig, Figure)
        ax = fig.axes[0]
        self.assertEqual(len(ax.patches), 1)
        self.assertEqual(list(ax.lines[0].get_ydata()), [20.0])

    def test_barline_returns_none_for_invalid_metric_or_empty_summary(self):
        """[Failure] Verify guardrails return None for unsupported metrics or empty filter matches."""
        self.assertIsNone(plot_barline(self.mock_query, metric="median_units"))

        self.mock_query.filter.return_value = pd.DataFrame()
        self.assertIsNone(plot_barline(self.mock_query, buildingID="BLD-NOT-EXIST"))
        self.mock_query.filter.assert_called_with(buildingID="BLD-NOT-EXIST", meterID=None)

        self.assertIsNone(plot_barline(self.mock_query, meterID="MTR-NOT-EXIST"))
        self.mock_query.filter.assert_called_with(buildingID=None, meterID="MTR-NOT-EXIST")

    def test_barline_returns_none_for_invalid_group_by_column(self):
        """[Failure] Verify guardrail returns None when group_by column does not exist."""
        self.assertIsNone(plot_barline(self.mock_query, group_by="invalid_column"))

    def test_barline_raises_visualization_error_internally_and_handles_in_wrapper(self):
        """[Failure] Verify BarLineVisualizer._render raises EnergyVisualizationError and plot_barline catches it."""
        visualizer = BarLineVisualizer(self.mock_query)
        
        with self.assertRaises(EnergyVisualizationError):
            visualizer._render(group_by="buildingID", metric="median_units")

        self.assertIsNone(plot_barline(self.mock_query, group_by="buildingID", metric="median_units"))



if __name__ == "__main__":
    unittest.main()
