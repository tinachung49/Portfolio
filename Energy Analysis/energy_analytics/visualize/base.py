"""Base visualizer class providing shared validation, summarization, and figure helpers."""

import matplotlib.pyplot as plt
from matplotlib.axes import Axes
from matplotlib.figure import Figure
import pandas as pd

from energy_analytics.summarize import EnergySummarizer
from energy_analytics.exceptions import EnergyVisualizationError


class EnergyVisualizer:
    """Base class for building energy consumption visualizations.

    Takes an EnergyQuery instance, wraps it in an EnergySummarizer, and provides
    shared internal helpers (_fetch_summary and _create_canvas) for child chart
    classes.

    Child classes must override _render().
    """
    
    # supported metrics
    VALID_METRICS = ("avg_units", "total_units", "peak_units")
    

    def __init__(self, query) -> None:
        """Initialize the visualizer by wrapping an EnergyQuery in an EnergySummarizer.

        Args:
            query (EnergyQuery): Initialized EnergyQuery object containing loaded
                and validated energy readings.
        """
        self.summarizer = EnergySummarizer(query)

    
    
    def _fetch_summary(
        self, group_by="buildingID", metric: str = "avg_units", **filters,
    ):
        """Validate shared metric and delegate aggregation to EnergySummarizer.summarize().

        Args:
            group_by (str or list[str], optional): Column name or list of columns
                to group by. Defaults to ``"buildingID"``.
            metric (str, optional): ``"avg_units"``, ``"total_units"``, or ``"peak_units"``.
                Defaults to ``"avg_units"``.
            **filters: Optional column=value filter pairs forwarded to
                ``EnergySummarizer.summarize()``.

        Returns:
            pd.DataFrame: Aggregated summary table, or an empty DataFrame if invalid/empty.
        
        Raises:
            EnergyVisualizationError: If ``metric`` is not in ``VALID_METRICS``.
        """

        # validate if the metric is supported or not
        if metric not in self.VALID_METRICS:
            raise EnergyVisualizationError(
                f"[{self.__class__.__name__} Error] Invalid metric='{metric}'. "
                f"Choose from {self.VALID_METRICS}."
            )


        return self.summarizer.summarize(group_by=group_by, **filters)


    def _create_canvas(self, title: str, figsize: tuple[int, int] = (10, 5)):

        """Create a styled Matplotlib Figure and Axes with a consistent bold title.

        Args:
            title (str): Title displayed at the top of the chart.
            figsize (tuple[int, int], optional): Figure width and height in inches.
                Defaults to ``(10, 5)``.

        Returns:
            tuple[Figure, Axes]: Configured Matplotlib Figure and Axes objects.
        """
        
        fig, ax = plt.subplots(figsize=figsize, layout="tight")
        ax.set_title(title, fontsize=13, fontweight="bold", pad=12)
        
        return fig, ax


    def _render(self):
        """Render the visualization. Must be overridden by child visualizer classes.

        Returns:
            Figure or None: Rendered Matplotlib Figure object.
        """
        raise NotImplementedError("Child classes must implement the _render() method.")
