# Last edited on 2026/11/27 23:27
from pathlib import Path
import pandas as pd

from energy_analytics.exceptions import EnergyDataError, EnergyQueryError


class EnergyQuery:
    """Loads, validates, enriches, and filters smart-meter energy readings from CSV files.

    Assumptions:
        - Meter readings represent 15-minute intervals with right-labeled end timestamps.
          To attribute midnight readings (00:00:00) to the previous day's final hour
          (hour 23), 1 second is subtracted before deriving calendar attributes.
        - Required columns in the readings CSV are:
          'buildingID', 'meterID', 'timestamp', and 'units'.
        - Energy values in 'units' must be numeric and non-negative.
    """

    REQUIRED_COLUMNS = {"buildingID", "meterID", "timestamp", "units"}
    SEASON_MAP = {
        12: "Winter", 1: "Winter", 2: "Winter",
        3: "Spring", 4: "Spring", 5: "Spring",
        6: "Summer", 7: "Summer", 8: "Summer",
        9: "Fall", 10: "Fall", 11: "Fall",
    }

    def __init__(self, filepath, config_filepath=None):
        """Initialize EnergyQuery by loading, validating, and enriching meter data.

        Validation helpers raise EnergyDataError for missing, unreadable, or malformed
        CSV files. This initialization boundary catches EnergyDataError, prints a clear
        user-facing error message, and falls back to an empty DataFrame.

        Args:
            filepath (str or Path): Path to the local readings CSV file.
            config_filepath (str or Path, optional): Path to a user-defined metadata
                CSV containing 'buildingID' and/or 'meterID' join keys. Defaults to None.
        """
        self.df = pd.DataFrame()
        load_success = False

        try:
            # 1. Validate and load readings.csv
            df = self._load_and_validate_readings(filepath)

            # 2. Enrich with right-labeled (timestamp - 1s) calendar attributes
            df = self._enrich_calendar_attributes(df)

            # 3. Optional "Bring Your Own Data Model" merge with config.csv
            if config_filepath is not None:
                config_df, join_keys = self._load_and_validate_config(config_filepath)
                config_df = config_df.drop_duplicates(subset=join_keys)
                df = pd.merge(df, config_df, on=join_keys, how="left")

            self.df = df
            load_success = True

        except EnergyDataError as err:
            print(f"[EnergyQuery Error] {err}")
        except Exception as err:
            print(f"[EnergyQuery Error] Unexpected error while loading data: {err}")
        finally:
            if not load_success:
                self.df = pd.DataFrame()

    def _validate_csv_path(self, filepath, label="File"):
        """Verify that a given file path exists and has a .csv extension.

        Raises:
            EnergyDataError: If the path does not exist, is not a file, or is not a .csv file.
        """
        path = Path(filepath)
        if not path.exists() or not path.is_file():
            raise EnergyDataError(
                f"{label} not found at '{filepath}'. Please check the file path."
            )
        if path.suffix.lower() != ".csv":
            raise EnergyDataError(
                f"{label} '{filepath}' must be a .csv file "
                f"(got '{path.suffix or 'no extension'}')."
            )
        return path

    def _load_and_validate_readings(self, filepath):
        """Load readings CSV and validate schema, timestamps, and non-negative units.

        Raises:
            EnergyDataError: If the file is unreadable, empty, malformed, missing required
                columns, or contains invalid timestamps or negative/non-numeric units.
        """
        path = self._validate_csv_path(filepath, label="Readings file")
        try:
            df = pd.read_csv(path)
        except (pd.errors.EmptyDataError, pd.errors.ParserError, OSError) as err:
            raise EnergyDataError(
                f"Readings file '{filepath}' could not be read as a valid CSV: {err}"
            ) from err

        if df.empty:
            raise EnergyDataError(f"Readings file '{filepath}' is empty.")

        missing_cols = self.REQUIRED_COLUMNS - set(df.columns)
        if missing_cols:
            raise EnergyDataError(
                f"Readings file is missing required columns: {sorted(missing_cols)}. "
                f"Expected: {sorted(self.REQUIRED_COLUMNS)}."
            )

        # Validate timestamps
        parsed_ts = pd.to_datetime(df["timestamp"], errors="coerce")
        if parsed_ts.isna().any():
            raise EnergyDataError(
                "Column 'timestamp' contains invalid or unparseable datetime values."
            )
        df["timestamp"] = parsed_ts

        # Validate numeric, non-negative energy values
        parsed_units = pd.to_numeric(df["units"], errors="coerce")
        if parsed_units.isna().any():
            raise EnergyDataError("Column 'units' contains non-numeric or missing values.")
        if (parsed_units < 0).any():
            raise EnergyDataError("Column 'units' contains negative energy values.")
        df["units"] = parsed_units

        return df

    def _load_and_validate_config(self, config_filepath):
        """Load config CSV and verify it contains at least one valid join key.

        Raises:
            EnergyDataError: If the config file is unreadable, empty, malformed,
                or lacks both 'buildingID' and 'meterID' join keys.
        """
        path = self._validate_csv_path(config_filepath, label="Config file")
        try:
            config_df = pd.read_csv(path)
        except (pd.errors.EmptyDataError, pd.errors.ParserError, OSError) as err:
            raise EnergyDataError(
                f"Config file '{config_filepath}' could not be read as a valid CSV: {err}"
            ) from err

        if config_df.empty:
            raise EnergyDataError(f"Config file '{config_filepath}' is empty.")

        join_keys = [k for k in ["buildingID", "meterID"] if k in config_df.columns]
        if not join_keys:
            raise EnergyDataError(
                "Config file must contain at least one valid join key: "
                "'buildingID' or 'meterID'."
            )

        return config_df, join_keys

    def _enrich_calendar_attributes(self, df):
        """Derive calendar attributes using right-labeled (timestamp - 1s) attribution."""
        interval_start = df["timestamp"] - pd.Timedelta(seconds=1)
        df["hour"] = interval_start.dt.hour
        df["day_of_week"] = interval_start.dt.day_name()
        df["date"] = interval_start.dt.strftime("%Y-%m-%d")
        df["month"] = interval_start.dt.month_name()
        df["season"] = interval_start.dt.month.map(self.SEASON_MAP)
        return df

    def filter(self, buildingID=None, meterID=None, **filters):
        """Filter meter readings by asset IDs, exact timestamps, or any enriched/config column.

        Args:
            buildingID (str or iterable of str, optional): Building ID(s) to include.
            meterID (str or iterable of str, optional): Meter ID(s) to include.
            **filters: Additional column=value (or column=[values]) filters, such as
                day_of_week="Tuesday", season="Summer", date="2026-07-01",
                timestamp="2026-07-01 00:15:00", or custom columns from config.csv.

        Raises:
            EnergyQueryError: If an invalid filter column or unparseable timestamp
                is supplied.

        Returns:
            pd.DataFrame: Filtered meter readings sorted chronologically by 'timestamp'.
                Returns an empty DataFrame if no data is loaded.
        """
        if self.df.empty:
            print("[EnergyQuery Warning] No data loaded. Returning an empty DataFrame.")
            return pd.DataFrame()

        df = self.df.copy()
        all_filters = {"buildingID": buildingID, "meterID": meterID, **filters}

        for col, val in all_filters.items():
            if val is None:
                continue

            if col not in df.columns:
                raise EnergyQueryError(
                    f"Invalid filter column '{col}'. "
                    f"Available columns: {list(df.columns)}"
                )

            # Support exact timestamp filtering from strings or datetime objects
            if col == "timestamp":
                try:
                    val = (
                        [pd.to_datetime(v) for v in val]
                        if isinstance(val, (list, tuple, set))
                        else pd.to_datetime(val)
                    )
                except (ValueError, TypeError) as err:
                    raise EnergyQueryError(
                        f"Invalid timestamp filter value '{val}'. "
                        "Use a valid datetime string (e.g., '2026-07-01 00:15:00')."
                    ) from err

            if isinstance(val, (list, tuple, set)):
                df = df[df[col].isin(val)]
            else:
                df = df[df[col] == val]

        return df.sort_values("timestamp").reset_index(drop=True)