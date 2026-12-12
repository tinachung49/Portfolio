import pandas as pd
from energy_analytics.query.query import EnergyQuery

class EnergySummarizer:
    """Aggregates smart-meter energy readings into grouped summary tables.

    Delegates data retrieval and filtering to an ``EnergyQuery`` instance and
    computes grouped summary statistics (total, average, peak) across one or
    more columns.
    """

    SORT_ORDERS = {
        "day_of_week": [
            "Monday", "Tuesday", "Wednesday", "Thursday",
            "Friday", "Saturday", "Sunday",
        ],
        "month": [
            "January", "February", "March", "April", "May", "June",
            "July", "August", "September", "October", "November", "December",
        ],
        "season": ["Winter", "Spring", "Summer", "Fall"],
    }

    def __init__(self, query):
        """Initialize the summarizer with an EnergyQuery instance.

        Args:
            query (EnergyQuery): Configured query object used to load and
                filter energy consumption records.
        """
        self.query = query

    def _sort_summary(self, summary, group_cols):
        """Sort summary rows using natural calendar order when applicable."""
        temp_cols = []
        for i, col in enumerate(group_cols):
            temp_col = f"_sort_{i}"
            if col in self.SORT_ORDERS:
                order_map = {val: idx for idx, val in enumerate(self.SORT_ORDERS[col])}
                summary[temp_col] = summary[col].map(order_map)
            else:
                summary[temp_col] = summary[col]
            temp_cols.append(temp_col)

        return (
            summary.sort_values(by=temp_cols)
            .drop(columns=temp_cols)
            .reset_index(drop=True)
        )

    def summarize(self, group_by="buildingID", buildingID=None, meterID=None, **filters):
        """Compute grouped energy consumption statistics (total, average, peak).

        Args:
            group_by (str or list[str] or tuple[str, str], optional): One or
                more valid column names to group by (e.g., ``"buildingID"``,
                ``"day_of_week"``, ``["day_of_week", "hour"]``, or custom
                ``config.csv`` columns). Defaults to ``"buildingID"``.
            buildingID (str or list[str], optional): Building ID(s) to filter by.
            meterID (str or list[str], optional): Meter ID(s) to filter by.
            **filters: Additional column-value filter pairs forwarded to
                ``self.query.filter()`` (e.g., ``day_of_week="Tuesday"``,
                ``season="Fall"``).

        Returns:
            pandas.DataFrame: A flat summary DataFrame with columns
                ``[*group_by, "total_units", "avg_units", "peak_units"]``
                (computed across 15-minute meter intervals), sorted in natural
                calendar order where applicable and rounded to 2 decimal places.
                Returns an empty DataFrame if no records match or ``group_by``
                is invalid.
        """
        df = self.query.filter(buildingID=buildingID, meterID=meterID, **filters)

        # Guardrail 1: Handle empty query results gracefully
        if df.empty:
            print(
                f"Warning: No energy readings matched the provided filters "
                f"(group_by={group_by!r}). Returning an empty DataFrame."
            )
            return pd.DataFrame()

        # Normalize group_by into a list of column names
        if isinstance(group_by, str):
            group_cols = [group_by]
        elif isinstance(group_by, (list, tuple)) and len(group_by) > 0:
            group_cols = list(group_by)
        else:
            print(f"Warning: Invalid group_by={group_by!r}. Expected a column name or non-empty list/tuple.")
            return pd.DataFrame()

        # Guardrail 2: Validate all grouping columns exist
        valid_columns = [col for col in df.columns if col != "units"]
        invalid_cols = [c for c in group_cols if c not in valid_columns]
        if invalid_cols:
            print(
                f"Warning: Invalid group_by column(s) {invalid_cols}. "
                f"Available columns: {valid_columns}."
            )
            return pd.DataFrame()

        summary = (
            df.groupby(group_cols, as_index=False)["units"]
            .agg(total_units="sum", avg_units="mean", peak_units="max")
            .round(2)
        )

        return self._sort_summary(summary, group_cols)

# wrapper function
def summarize_energy(filepath, group_by="buildingID", config_filepath=None, buildingID=None, meterID=None, **filters):
    """Load smart-meter readings and compute a grouped summary table.

    Convenience wrapper that initializes ``EnergyQuery`` and ``EnergySummarizer``
    in a single call.

    Args:
        filepath (str): Path to the energy readings CSV file.
        group_by (str or list[str] or tuple[str, str], optional): One or more
            valid column names to group by (e.g., ``"buildingID"``,
            ``"day_of_week"``, ``["day_of_week", "hour"]``, or custom
            ``config.csv`` columns). Defaults to ``"buildingID"``.
        config_filepath (str, optional): Path to the optional metadata
            configuration CSV file. Defaults to ``None``.
        buildingID (str or list[str], optional): Building ID(s) to filter by.
        meterID (str or list[str], optional): Meter ID(s) to filter by.
        **filters: Additional column-value filter pairs forwarded to
            ``EnergyQuery.filter()`` (e.g., ``day_of_week="Tuesday"``).

    Returns:
        pandas.DataFrame: A flat summary DataFrame with columns
            ``[*group_by, "total_units", "avg_units", "peak_units"]``
            (computed across 15-minute meter intervals), sorted in natural
            calendar order where applicable and rounded to 2 decimal places.
            Returns an empty DataFrame if no records match or ``group_by``
            is invalid.
    """
    # Step 1: Load and validate the data file (calls Subpackage 1)
    query = EnergyQuery(filepath, config_filepath=config_filepath)

    # Step 2: Initialize the summarizer (calls Subpackage 2)
    summarizer = EnergySummarizer(query)

    # Step 3: Compute and return the summary table
    return summarizer.summarize(
        group_by=group_by,
        buildingID=buildingID,
        meterID=meterID,
        **filters,
    )
