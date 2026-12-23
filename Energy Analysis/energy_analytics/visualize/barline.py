"""Bar and line chart visualization child class and public wrapper function."""

from matplotlib.figure import Figure

from energy_analytics.visualize.base import EnergyVisualizer
from energy_analytics.exceptions import EnergyVisualizationError


class BarLineVisualizer(EnergyVisualizer):

    """Barline Visualizer class that renders bar and line charts."""

    def _render(
            self, group_by: str = "buildingID", metric: str = "total_units", 
            title: str = "Energy Consumption Summary Chart", **filters
        ):
        
        """Fetch summarized data and render a bar and line chart.

        Args:
            group_by (str, optional): Column to plot on the X-axis.
                Defaults to ``"buildingID"``.
            metric (str, optional): ``"total_units"``, ``"avg_units"``, or ``"peak_units"``.
                Defaults to ``"total_units"``.
            title (str, optional): Chart title. Defaults to ``"Energy Consumption Summary Chart"``.
            **filters: Optional column=value filters forwarded to ``_fetch_summary()``.

        Returns:
            Figure or None: Rendered Matplotlib Figure object, or None if invalid/empty.
        
        Raises:
            EnergyVisualizationError: If ``metric`` is not in ``VALID_METRICS``.
        """

        # call summarizer class to fetch data
        summary = self._fetch_summary(group_by=group_by, metric=metric, **filters)
        if summary.empty or group_by not in summary.columns:
            return None

        # plot the barline chart
        fig, ax = self._create_canvas(title=title, figsize=(10, 5))
        x_vals = summary[group_by].astype(str)
        y_vals = summary[metric]


        ax.bar(x_vals, y_vals, color="#2b8cbe", edgecolor="black", alpha=0.8)
        ax.plot(x_vals, y_vals, marker="o", linewidth=2, color="#d95f0e")
        ax.grid(True, linestyle="--", alpha=0.5)

        ax.set_xlabel(group_by.replace("_", " ").title())
        ax.set_ylabel(f"{metric.replace('_', ' ').title()} (kWh)")
        ax.tick_params(axis="x", rotation=30)

        return fig


def plot_barline(
        query, group_by: str = "buildingID", metric: str = "total_units", 
        title: str = "Energy Consumption Summary Chart", **filters
    ) :

    """Create and return a combined bar and line chart.

    Args:
        query (EnergyQuery): Initialized EnergyQuery instance from Step 1.
        group_by (str, optional): Column to plot on the X-axis (e.g., ``"buildingID"``,
            ``"meterID"``, ``"hour"``, ``"day_of_week"``, ``"month"``, ``"season"``, or
            custom ``config.csv`` columns). Defaults to ``"buildingID"``.
        metric (str, optional): ``"total_units"``, ``"avg_units"``, or ``"peak_units"``.
            Defaults to ``"total_units"``.
        title (str, optional): Chart title. Defaults to ``"Energy Consumption Summary Chart"``.
        **filters: Optional column=value filters (e.g., ``buildingID="BLD-ADM"``,
            ``day_of_week="Tuesday"``, or any custom ``config.csv`` column).

    Returns:
        Figure or None: Bar and Line figure, or None if invalid/empty

    Examples:
        >>> query = EnergyQuery("readings.csv", config_filepath="campus_config.csv")
        >>> plot_barline(query, group_by="buildingID")
        >>> plot_barline(query, group_by="month", metric="avg_units", buildingID="BLD-ADM")

    """

    try:
        visualizer = BarLineVisualizer(query)
    
        return visualizer._render(group_by=group_by, metric=metric, title=title, **filters)

    except EnergyVisualizationError as err:
        print(err)
        return None
