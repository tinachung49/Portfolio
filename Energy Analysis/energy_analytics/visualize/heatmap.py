"""Heatmap visualization child class and public wrapper function."""

from matplotlib.figure import Figure
import seaborn as sns

from energy_analytics.visualize.base import EnergyVisualizer
from energy_analytics.exceptions import EnergyVisualizationError


class HeatmapVisualizer(EnergyVisualizer):

    """Heatmap Visualizer class that renders 2D Seaborn heatmaps for row column values"""

    def _render(
        self, mode: tuple[str, str] | list[str] = ("day_of_week", "hour"), 
        metric: str = "avg_units", title: str = "Energy Usage Heatmap", **filters
    ):
        """Fetch a 2D grouped summary and render a Seaborn heatmap.

        Args:
            mode (tuple[str, str] | list[str], optional): 2-column tuple or lists ``(row, column)``.
                Defaults to ``("day_of_week", "hour")``.
            metric (str, optional): ``"avg_units"``, ``"total_units"``, or ``"peak_units"``.
                Defaults to ``"avg_units"``.
            title (str, optional): Chart title. 
                Defaults to ``"Energy Consumption Heatmap"``.
            **filters: Optional column filters``.

        Returns:
            Figure or None: Rendered Matplotlib Figure object, or None if invalid/empty.

        Raises:
            EnergyVisualizationError: If ``mode`` is not a 2-element tuple/list or ``metric`` is not in ``VALID_METRICS``.
        """
        
        # validate mode is either a tuple or lists including length check = 2
        if not isinstance(mode, (tuple, list)) or len(mode) != 2:
            raise EnergyVisualizationError(
                "[HeatmapVisualizer Error] 'mode' must be a 2-column tuple/list, e.g., ('day_of_week', 'hour'). "
                "Run help(plot_heatmap) to see all supported modes and examples."
            )

        row, column = mode
        
        # call summary to get the heatmap details
        summary = self._fetch_summary(group_by=[row, column], metric=metric, **filters)

        if summary.empty:
            return None

        # Pivot flat summary into a 2D numeric matrix while preserving natural calendar order
        row_order = summary[row].unique()
        col_order = summary[column].unique()
        
        pivot = summary.pivot(index=row, columns=column, values=metric).reindex(index=row_order, columns=col_order)

        fig, ax = self._create_canvas(title=title, figsize=(12, 5))

        # plot the heatmap
        sns.heatmap(pivot, cmap="YlOrRd", annot=len(pivot) <= 15, fmt=".1f",
            cbar_kws={"label": f"{metric.replace('_', ' ').title()} (kWh)"}, ax=ax,
        )

        ax.set_xlabel(column.replace("_", " ").title())
        ax.set_ylabel(row.replace("_", " ").title())

        return fig


def plot_heatmap(
    query, mode: tuple[str, str] = ("day_of_week", "hour"), metric: str = "avg_units",
    title: str = "Energy Consumption Heatmap", **filters,
):
    """Plot a energy consumption heatmap across any two columns.

    Pass any 2 valid column names as ``mode=(row, column)``.

    Default Modes (if only readings file is passed):
        - ``("day_of_week", "hour")`` (default): 7x24 weekly operating profile.
        - ``("date", "hour")``: daily carpet plot for spotting one-off anomalies.
        - ``("meterID", "hour")``: meter and hourly load comparison.
        - ``("buildingID", "season")``: seasonal comparison across buildings.
        - ``("month", "hour")``: average hourly load shift for the month.

    Custom Modes (if config file is being passed):
        any column from config file can be passed to ``mode``
        for example:
        - ``("faculty", "season")``
        - ``("meter_type", "hour")``
        - ``("building_name", "day_of_week")``

    Args:
        query: Initialized EnergyQuery instance
        mode (tuple[str, str], optional): 2-column tuple ``(row, column)``.
            Defaults to ``("day_of_week", "hour")``.
        metric (str, optional): ``"avg_units"``, ``"total_units"``, or ``"peak_units"``.
            Defaults to ``"avg_units"``.
        title (str, optional): Chart title. 
            Defaults to ``"Energy Consumption Heatmap"``.
        **filters: Optional column filters 
            (e.g., ``buildingID="BLD-ADM"``, ``season="Summer"``, or any config file column).

    Returns:
        Figure or None: Heatmap figure, or None if invalid/empty.

    Examples:
        >>> query = EnergyQuery("readings.csv", config_filepath="campus_config.csv")
        >>> plot_heatmap(query, buildingID="BLD-ADM")
        >>> plot_heatmap(query, mode=("buildingID", "season"))
        >>> plot_heatmap(query, mode=("meter_type", "hour"), metric="peak_units")

    """

    try:
        visualizer = HeatmapVisualizer(query)
    
        return visualizer._render(mode=mode, metric=metric, title=title, **filters)

    except EnergyVisualizationError as err:
        print(err)
        return None
