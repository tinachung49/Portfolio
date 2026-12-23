import pandas as pd
from energy_analytics.exceptions import EnergySummarizationError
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

    def _validate_group_by(self, group_by, available_columns):
        """Normalize and validate grouping columns.

        Args:
            group_by (str or list[str] or tuple[str, ...]): Requested grouping
                column name(s).
            available_columns (Iterable[str]): Column names present in the
                filtered readings DataFrame.

        Returns:
            list[str]: Validated list of unique grouping column names.

        Raises:
            EnergySummarizationError: If ``group_by`` is empty, malformed,
                contains duplicate columns, references disallowed metric
                columns (``"units"``), or includes non-existent columns.
        """
        if isinstance(group_by, str):
            if not group_by.strip():
                raise EnergySummarizationError(
                    f"Invalid group_by={group_by!r}. Expected a non-empty column name or non-empty list/tuple."
                )
            group_cols = [group_by]
        elif isinstance(group_by, (list, tuple)) and len(group_by) > 0:
            if not all(isinstance(col, str) and col.strip() for col in group_by):
                raise EnergySummarizationError(
                    f"Invalid group_by={group_by!r}. All grouping column names must be non-empty strings."
                )
            group_cols = list(group_by)
        else:
            raise EnergySummarizationError(
                f"Invalid group_by={group_by!r}. Expected a column name or non-empty list/tuple."
            )

        # Reject duplicate grouping columns
        seen = set()
        duplicate_cols = []
        for col in group_cols:
            if col in seen and col not in duplicate_cols:
                duplicate_cols.append(col)
            seen.add(col)
        if duplicate_cols:
            raise EnergySummarizationError(
                f"Duplicate group_by column(s) {duplicate_cols}. "
                "Each grouping column must be unique."
            )

        # Reject disallowed metric column ('units') and non-existent columns
        valid_columns = [col for col in available_columns if col != "units"]
        if "units" in group_cols:
            raise EnergySummarizationError(
                "Invalid group_by column 'units': metric columns cannot be used for grouping. "
                f"Available columns: {valid_columns}."
            )

        invalid_cols = [c for c in group_cols if c not in valid_columns]
        if invalid_cols:
            raise EnergySummarizationError(
                f"Invalid group_by column(s) {invalid_cols}. "
                f"Available columns: {valid_columns}."
            )

        return group_cols

    def summarize(self, group_by="buildingID", buildingID=None, meterID=None, **filters):
        """Compute grouped energy consumption statistics (total, average, peak).

        Validates ``group_by`` via ``_validate_group_by()`` and catches
        ``EnergySummarizationError`` at the user boundary, printing an
        actionable warning and returning an empty DataFrame cleanly.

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

        # Guardrail 2: Validate grouping columns internally and handle errors at boundary
        try:
            group_cols = self._validate_group_by(group_by, df.columns)
        except EnergySummarizationError as err:
            print(f"Warning: {err}")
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
