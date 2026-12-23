import unittest
from unittest.mock import Mock
import matplotlib.pyplot as plt
from matplotlib.figure import Figure
import pandas as pd

from energy_analytics.visualize.heatmap import HeatmapVisualizer, plot_heatmap
from energy_analytics.visualize.base import EnergyVisualizer
from energy_analytics.exceptions import EnergyVisualizationError


class TestHeatmapVisualizer(unittest.TestCase):
    """Unit tests for HeatmapVisualizer and plot_heatmap()."""

    def setUp(self):
        """Prepare deterministic in-memory readings with unsorted days and hours."""
        self.sample_df = pd.DataFrame({
            "buildingID": ["BLD-ADM", "BLD-ADM", "BLD-ADM", "BLD-ADM"],
            "meterID": ["MTR-ADM-01"] * 4,
            "day_of_week": ["Friday", "Monday", "Friday", "Monday"],
            "hour":[10, 8, 8, 10],
            "units": [40.0, 10.0, 20.0, 30.0],
        })
        self.mock_query = Mock()
        self.mock_query.filter.return_value = self.sample_df.copy()

    def tearDown(self):
        """Close all Matplotlib figures after each test."""
        plt.close("all")

    def test_heatmap_preserves_calendar_order_and_annotates_compact_grid(self):
        """[Normal] Verify natural calendar axis order and cell annotations when rows <= 15."""
        visualizer = HeatmapVisualizer(self.mock_query)
        self.assertIsInstance(visualizer, EnergyVisualizer)

        fig = plot_heatmap(
            self.mock_query,
            mode=("day_of_week", "hour"),
            metric="avg_units",
            title="BLD-ADM Weekly Heatmap",
        )

        self.assertIsInstance(fig, Figure)
        ax = fig.axes[0]
        self.assertEqual(ax.get_title(), "BLD-ADM Weekly Heatmap")
        self.assertEqual([t.get_text() for t in ax.get_yticklabels()], ["Monday", "Friday"])
        self.assertEqual([t.get_text() for t in ax.get_xticklabels()], ["8", "10"])
        # 2x2 grid (<= 15 rows) renders 4 cell text annotations
        self.assertEqual(len(ax.texts), 4)

    def test_heatmap_accepts_list_mode(self):
        """[Normal] Verify mode can also be passed as a 2-element list."""
        fig = plot_heatmap(self.mock_query, mode=["day_of_week", "hour"])
        self.assertIsInstance(fig, Figure)

    def test_heatmap_keeps_annotations_at_exact_15_row_boundary(self):
        """[Boundary] Verify exact 15-row threshold still renders cell text annotations."""
        boundary_df = pd.DataFrame({
            "meterID": [f"MTR-{i:02d}" for i in range(15)],
            "hour": [8] * 15,
            "units": [15.0] * 15,
        })
        self.mock_query.filter.return_value = boundary_df

        fig = plot_heatmap(self.mock_query, mode=("meterID", "hour"))

        self.assertIsInstance(fig, Figure)
        ax = fig.axes[0]
        self.assertEqual(len(ax.texts), 15)

    def test_heatmap_disables_annotations_above_15_rows_boundary(self):
        """[Boundary] Verify boundary condition where >15 rows disables cell text annotations."""
        large_df = pd.DataFrame({
            "meterID": [f"MTR-{i:02d}" for i in range(16)],
            "hour": [8] * 16,
            "units": [15.0] * 16,
        })
        self.mock_query.filter.return_value = large_df

        fig = plot_heatmap(self.mock_query, mode=("meterID", "hour"))

        self.assertIsInstance(fig, Figure)
        ax = fig.axes[0]
        self.assertEqual(len(ax.texts), 0)

    def test_heatmap_returns_none_for_invalid_mode_column_or_metric(self):
        """[Failure] Verify guardrails return None when mode, columns, or metric are invalid."""
        invalid_cases = [
            {"mode": "day_of_week"},
            {"mode": ("day_of_week",)},
            {"mode": ("buildingID", "day_of_week", "hour")},
            {"mode": ("invalid_column", "hour")},
            {"metric": "median_units"},
        ]
        for kwargs in invalid_cases:
            with self.subTest(**kwargs):
                self.assertIsNone(plot_heatmap(self.mock_query, **kwargs))

    def test_heatmap_returns_none_when_filter_matches_no_data(self):
        """[Failure] Verify guardrail returns None when filter yields an empty DataFrame."""
        self.mock_query.filter.return_value = pd.DataFrame()
        self.assertIsNone(plot_heatmap(self.mock_query, buildingID="BLD-NOT-EXIST"))
        self.mock_query.filter.assert_called_with(buildingID="BLD-NOT-EXIST", meterID=None)

        self.assertIsNone(plot_heatmap(self.mock_query, meterID="MTR-NOT-EXIST"))
        self.mock_query.filter.assert_called_with(buildingID=None, meterID="MTR-NOT-EXIST")

    def test_heatmap_handles_sparse_grid_with_missing_intersections(self):
        """[Boundary] Verify missing (row, col) combinations render cleanly without crashing."""
        sparse_df = self.sample_df.iloc[:3].copy()  # Drops ("Monday", 10) cell
        self.mock_query.filter.return_value = sparse_df

        fig = plot_heatmap(self.mock_query, mode=("day_of_week", "hour"), metric="avg_units")
        self.assertIsInstance(fig, Figure)
        ax = fig.axes[0]
        self.assertEqual([t.get_text() for t in ax.get_yticklabels()], ["Monday", "Friday"])
        self.assertEqual(len(ax.texts), 3)

    def test_heatmap_raises_visualization_error_internally_and_handles_in_wrapper(self):
        """[Failure] Verify HeatmapVisualizer._render raises EnergyVisualizationError and plot_heatmap catches it."""
        visualizer = HeatmapVisualizer(self.mock_query)
        with self.subTest(case="invalid_mode"):
            with self.assertRaises(EnergyVisualizationError):
                visualizer._render(mode=("day_of_week",))

        with self.subTest(case="invalid_metric"):
            with self.assertRaises(EnergyVisualizationError):
                visualizer._render(metric="median_units")

        self.assertIsNone(plot_heatmap(self.mock_query, mode=("day_of_week",)))
        self.assertIsNone(plot_heatmap(self.mock_query, metric="median_units"))


if __name__ == "__main__":
    unittest.main()
