import unittest
from unittest.mock import Mock
import matplotlib.pyplot as plt
from matplotlib.axes import Axes
from matplotlib.figure import Figure
import pandas as pd

import energy_analytics.visualize as visualize_pkg
from energy_analytics.visualize.base import EnergyVisualizer
from energy_analytics.exceptions import EnergyVisualizationError


class TestEnergyVisualizerBase(unittest.TestCase):
    """Unit tests for the EnergyVisualizer base class and package exports."""

    def setUp(self):
        """Prepare a known in-memory query mock."""
        self.sample_df = pd.DataFrame({
            "buildingID": ["BLD-ADM", "BLD-SCI"],
            "meterID": ["MTR-ADM-01", "MTR-SCI-01"],
            "units": [15.0, 25.0],
        })
        self.mock_query = Mock()
        self.mock_query.filter.return_value = self.sample_df.copy()
        self.base_visualizer = EnergyVisualizer(self.mock_query)

    def tearDown(self):
        """Close all Matplotlib figures after each test."""
        plt.close("all")

    def test_fetch_summary_validates_metrics(self):
        """[Normal] Verify _fetch_summary returns data for valid metrics and empty DataFrame otherwise."""
        for valid_metric in ("avg_units", "total_units", "peak_units"):
            with self.subTest(metric=valid_metric):
                summary = self.base_visualizer._fetch_summary(
                    group_by="buildingID", metric=valid_metric
                )
                self.assertFalse(summary.empty)
                self.assertIn(valid_metric, summary.columns)

        with self.assertRaises(EnergyVisualizationError):
            self.base_visualizer._fetch_summary(
                group_by="buildingID", metric="median_units"
            )

    def test_fetch_summary_forwards_filter_kwargs(self):
        """[Normal] Verify filter keyword arguments are passed through to query.filter()."""
        self.base_visualizer._fetch_summary(
            group_by="buildingID", metric="total_units", buildingID="BLD-ADM"
        )
        self.mock_query.filter.assert_called_with(buildingID="BLD-ADM", meterID=None)

    def test_create_canvas_returns_styled_figure_and_axes(self):
        """[Normal] Verify _create_canvas configures Figure dimensions and title."""
        fig, ax = self.base_visualizer._create_canvas(
            title="Test Energy Consumption Analysis", figsize=(8, 4)
        )

        self.assertIsInstance(fig, Figure)
        self.assertIsInstance(ax, Axes)
        self.assertEqual(ax.get_title(), "Test Energy Consumption Analysis")
        self.assertEqual(list(fig.get_size_inches()), [8.0, 4.0])

    def test_render_raises_not_implemented_error(self):
        """[Failure] Verify calling _render() directly on the base class raises NotImplementedError."""
        with self.assertRaises(NotImplementedError):
            self.base_visualizer._render()

    def test_visualize_package_exports_exist(self):
        """[Normal] Verify all public names listed in visualize.__all__ exist on the package."""
        for export_name in visualize_pkg.__all__:
            with self.subTest(export_name=export_name):
                self.assertTrue(
                    hasattr(visualize_pkg, export_name),
                    f"'{export_name}' is listed in visualize.__all__ but does not exist.",
                )


if __name__ == "__main__":
    unittest.main()
