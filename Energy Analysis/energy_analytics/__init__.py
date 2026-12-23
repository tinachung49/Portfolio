"""Top-level public interface for energy_analytics."""

from .exceptions import (
    EnergyAnalyticsError,
    EnergyDataError,
    EnergyQueryError,
    EnergySummarizationError,
    EnergyVisualizationError,
)
from .query import EnergyQuery
from .summarize import EnergySummarizer, summarize_energy
from .visualize.base import EnergyVisualizer
from .visualize.heatmap import HeatmapVisualizer, plot_heatmap
from .visualize.barline import BarLineVisualizer, plot_barline

__all__ = [
    "EnergyAnalyticsError",
    "EnergyDataError",
    "EnergyQueryError",
    "EnergySummarizationError",
    "EnergyVisualizationError",
    "EnergyQuery",
    "EnergySummarizer",
    "summarize_energy",
    "EnergyVisualizer",
    "HeatmapVisualizer",
    "BarLineVisualizer",
    "plot_heatmap",
    "plot_barline",
]
