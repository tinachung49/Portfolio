# Testing Strategy, Fixtures & Regression Evidence

## 1. Test Architecture & Organization

Our test suite uses Python's built-in **`unittest`** framework (`unittest.TestCase`) and is organized into two layers inside `tests/`:

* **Unit Tests (`tests/unit/`):** Mirror the `energy_analytics/` subpackage structure (`query`, `summarize`, and `visualize`) to test isolated classes, helper methods, chronological calendar sorting, boundary thresholds, and input guardrails using deterministic datasets and `unittest.mock.Mock` doubles.
* **Stored-Data Integration Tests (`tests/integration/test_e2e_energy_analytics.py`):** Exercise the full end-to-end pipeline (`EnergyQuery` CSV loading & `config.csv` enrichment $\rightarrow$ `summarize_energy` / `EnergySummarizer` aggregation $\rightarrow$ `plot_barline` / `plot_heatmap` rendering) against isolated temporary CSV files on disk.

```text
data533_group_2/
├── README.md
├── TEST.md
├── images/
│   ├── summarize_regression_fail.png
│   ├── summarize_regression_traceback.png
│   └── summarize_regression_pass.png
├── energy_analytics/
└── tests/
    ├── __init__.py
    ├── run_test_suite.py
    ├── unit/
    │   ├── __init__.py
    │   ├── test_exceptions.py
    │   ├── query/
    │   │   ├── __init__.py
    │   │   └── test_query.py
    │   ├── summarize/
    │   │   ├── __init__.py
    │   │   └── test_summarize.py
    │   └── visualize/
    │       ├── __init__.py
    │       ├── test_base.py
    │       ├── test_barline.py
    │       └── test_heatmap.py
    └── integration/
        ├── __init__.py
        └── test_e2e_energy_analytics.py
```

---

## 2. Core Operations Test Matrix

### Operation 1: `EnergyQuery` — CSV Storage Loading, Enrichment & Filtering
* **Test Locations:**
  * Unit Tests: `tests/unit/query/test_query.py` (`TestEnergyQuery` — 7 tests)
  * End-to-End Integration: `tests/integration/test_e2e_energy_analytics.py` (`TestEnergyAnalyticsPipeline` — 5 tests)
* **Acceptance Criteria:** Validates CSV paths and required columns (`buildingID`, `meterID`, `timestamp`, `units`), joins optional `config.csv` metadata (`faculty`, `building_name`, `meter_type`, `area_sqm`), applies right-labeled midnight attribution (`00:00:00` $\rightarrow$ previous day `hour=23`), filters accurately, and degrades cleanly on missing or malformed CSVs.
* **Test Cases & Input Conditions:**
  * **Normal Cases:** Load valid readings with and without `config.csv`; filter by single values (`buildingID="BLD-SCI"`) and lists.
  * **Boundary Cases:** Right-labeled midnight reading (`2026-05-27 00:00:00`) attributed to `2026-05-26` (`Tuesday`, `hour=23`, `Spring`); zero consumption (`units=0.0`) accepted as valid.
  * **Failure Cases:** Non-existent file path, non-`.csv` file extension, missing required columns (`units`), negative energy values (`units=-0.1`), config file without join keys, and invalid filter columns/timestamps.
* **Independent Expected Results:**
  * Valid queries return chronologically sorted DataFrames with exact derived calendar columns; invalid files or filters return empty DataFrames without unhandled crashes.

---

### Operation 2: `summarize_energy` & `EnergySummarizer` — Grouped Aggregation
* **Test Locations:**
  * Unit Tests: `tests/unit/summarize/test_summarize.py` (`TestEnergySummarizer` — 8 tests)
  * End-to-End Integration: `tests/integration/test_e2e_energy_analytics.py` (`TestEnergyAnalyticsPipeline`)
* **Acceptance Criteria:** Computes `total_units`, `avg_units`, and `peak_units`, preserves natural chronological calendar order (`day_of_week`, `month`, `season`), rounds outputs to 2 decimal places, raises `EnergySummarizationError` internally in `_validate_group_by()` for invalid or duplicate grouping inputs, and catches it at user boundaries (`summarize()` / `summarize_energy()`) to print an actionable warning and return an empty DataFrame.
* **Test Cases & Input Conditions:**
  * **Normal Cases:** 1D grouping by `buildingID`, 2D grouping by `["day_of_week", "hour"]` with `buildingID` filter, and end-to-end `summarize_energy(filepath, config_filepath=...)` wrapper execution.
  * **Boundary Case:** Unsorted weekday readings verified to sort chronologically (`Monday` before `Friday`) rather than alphabetically.
  * **Failure Cases:** Zero-match building filter (`buildingID="BLD-NOT-EXIST"`), non-existent column (`group_by="invalid_column"`), disallowed metric column (`group_by="units"`), empty/malformed grouping inputs (`group_by=[]`, `()`, `""`, `None`, non-string elements), duplicate grouping columns (`group_by=["buildingID", "buildingID"]`), and malformed CSV path.
* **Independent Expected Results:**
  * Hand-calculated sums, means, and maxima match to 2 decimal places; `_validate_group_by()` raises `EnergySummarizationError` (`assertRaises`); user-facing calls print a `Warning:` message and return an empty `pd.DataFrame()`.

---

### Operation 3: `plot_barline` / `BarLineVisualizer` & `EnergyVisualizer` Base Class
* **Test Locations:**
  * Unit Tests: `tests/unit/visualize/test_base.py` (`TestEnergyVisualizerBase` — 5 tests) & `tests/unit/visualize/test_barline.py` (`TestBarLineVisualizer` — 7 tests)
  * End-to-End Integration: `tests/integration/test_e2e_energy_analytics.py` (`TestEnergyAnalyticsPipeline`)
* **Acceptance Criteria:** `BarLineVisualizer` inherits from `EnergyVisualizer`, validates metrics (`avg_units`, `total_units`, `peak_units`), generates default titles when omitted, renders aligned bar patches and line overlays in chronological order, and returns `None` for invalid inputs or empty data.
* **Test Cases & Input Conditions:**
  * **Normal Cases:** Metric validation (`subTest`), filter kwarg forwarding (`buildingID`, `meterID`), canvas styling, `__all__` package export verification, default title generation, bar/line rendering values, chronological X-axis ordering (`Wednesday` before `Thursday`), and end-to-end `faculty` grouping from `test_config.csv`.
  * **Boundary Case:** Dataset filtered to a single building (`1` X-axis category) renders 1 bar patch and 1 line point cleanly.
  * **Failure Cases:** Direct call to abstract `EnergyVisualizer._render()` raises `NotImplementedError`; unsupported metric (`"median_units"`), invalid `group_by` column, non-existent `buildingID`/`meterID`, and missing/malformed CSVs return `None`.
* **Independent Expected Results:**
  * Valid calls return a `matplotlib.figure.Figure` with `N` bar patches (`len(ax.patches) == N`) and `1` line artist matching exact summary values (`[40.0, 50.0]`; `[15.0, 60.0]` by faculty); invalid calls return `None`.

---

### Operation 4: `plot_heatmap` / `HeatmapVisualizer` — 2D Consumption Heatmap
* **Test Locations:**
  * Unit Tests: `tests/unit/visualize/test_heatmap.py` (`TestHeatmapVisualizer` — 8 tests)
  * End-to-End Integration: `tests/integration/test_e2e_energy_analytics.py` (`TestEnergyAnalyticsPipeline`)
* **Acceptance Criteria:** Validates 2-element `mode` tuples/lists and metrics, pivots grouped summaries preserving chronological axis order, renders cell text annotations only when row count $\le 15$, handles sparse grids with missing intersections, and returns `None` on invalid inputs or empty data.
* **Test Cases & Input Conditions:**
  * **Normal Cases:** Chronological `(day_of_week, hour)` axis order (`Monday` $\rightarrow$ `Friday`, `8` $\rightarrow$ `10`) with cell annotations, list `mode=["day_of_week", "hour"]` support, and end-to-end midnight attribution (`Tuesday`, hours `["0", "23"]`) from stored CSV.
  * **Boundary Cases:** Exact `15`-row grid renders all `15` cell annotations (`len(ax.texts) == 15`); `16`-row grid disables cell annotations (`len(ax.texts) == 0`); sparse `2x2` grid with a missing `(row, col)` pair renders `3` annotations without crashing.
  * **Failure Cases:** String `mode="day_of_week"`, 1-tuple `("day_of_week",)`, 3-tuple `("buildingID", "day_of_week", "hour")`, invalid column `("invalid_column", "hour")`, unsupported metric `"median_units"`, and zero-match filters return `None`.
* **Independent Expected Results:**
  * Valid calls return a `matplotlib.figure.Figure` with exact tick labels and cell annotation counts; invalid inputs return `None`.

**Why These Boundaries Matter:**
- **Midnight right-labeling (`00:00:00` → prior day hour `23`):** Utility meters record interval-ending timestamps; attributing midnight to the next day would distort daily peak and weekday/weekend totals.
- **Zero vs. negative units (`0.0` vs. `-0.1`):** Idle meters legitimately report `0.0` kWh and must be kept, whereas negative values indicate sensor/data corruption and must be rejected.
- **Calendar vs. alphabetical sorting:** Grouping by `day_of_week` must follow calendar order (`Monday` → `Friday`) rather than alphabetical order (`Friday` → `Monday`) to preserve time-series readability.
- **Heatmap 15-row cutoff & sparse grids:** Disabling text annotations above 15 rows prevents illegible overlapping labels on dense campus datasets, while sparse-grid handling ensures real-world meter outages do not crash rendering.
- **Single-group bar-line chart:** Ensures plotting logic and axis scaling remain stable when a filter narrows results to a single building or category.

---

### Operation 5: Custom Exception Hierarchy & Failure Boundaries (`energy_analytics.exceptions`)
* **Test Locations:**
  * Hierarchy & Exports: `tests/unit/test_exceptions.py` (`TestExceptionHierarchy` — 3 tests)
  * Summarizer Raise-vs-Handle Boundaries: `tests/unit/summarize/test_summarize.py`
  * Visualizer Raise-vs-Handle Boundaries: `tests/unit/visualize/test_base.py`, `test_barline.py`, `test_heatmap.py`
* **What Callers Can Distinguish:** All domain errors inherit from `EnergyAnalyticsError(Exception)` and split into `EnergyDataError` (CSV file/schema issues), `EnergyQueryError` (invalid query filters), `EnergySummarizationError` (invalid or duplicate grouping columns), and `EnergyVisualizationError` (unsupported chart metrics or `mode` pairs).
* **Where Failures Are Raised vs. Handled:**
  * **Raised Internally:** `EnergySummarizer._validate_group_by()` raises `EnergySummarizationError` for non-existent columns, disallowed metric columns (`"units"`), empty/malformed grouping inputs, or duplicate grouping columns; `EnergyVisualizer._fetch_summary()` and `HeatmapVisualizer._render()` raise `EnergyVisualizationError` when invalid metrics or non-2-element `mode` arguments are supplied (all verified with `assertRaises`).
  * **Caught & Handled at User Boundaries:** `EnergySummarizer.summarize()` and `summarize_energy()` catch `EnergySummarizationError`, print an actionable warning message, and return an empty `pd.DataFrame()`; top-level visualization wrappers (`plot_barline()` and `plot_heatmap()`) catch `EnergyVisualizationError`, print a clear diagnostic message, and return `None` so scripts and notebooks never crash on invalid inputs.

---

## 3. Fixture Strategy & Stored-Data Isolation

* **Per-Test Fixtures (`setUp` & `tearDown`) vs. Class-Level Fixtures (`setUpClass` & `tearDownClass`):**
  * All 6 test classes use per-test **`setUp()` and `tearDown()`** rather than `setUpClass()` / `tearDownClass()`.
  * Because Matplotlib maintains global figure state (`pyplot`) and individual tests filter datasets or write temporary files, creating fresh DataFrames/temporary directories in `setUp()` and calling `plt.close("all")` + `TemporaryDirectory.cleanup()` in `tearDown()` guarantees strict test isolation and prevents leaked file handles or cross-test figure state.
* **Independent CSV Storage Testing (`tests/integration/test_e2e_energy_analytics.py`):**
  * Uses `tempfile.TemporaryDirectory()` to create an isolated directory on disk and writes small, known `test_readings.csv` and `test_config.csv` files inside `with open(...)` blocks so file handles close immediately before `EnergyQuery` opens them.
  * Passes the temporary file paths into `EnergyQuery` and `summarize_energy` without reading or overwriting the shared files in `data/`.
  * Removes all temporary files and folders automatically in `tearDown()`, ensuring tests run identically on any teammate's machine without hardcoded paths.

---

## 4. Running the Suite & Regression Evidence

### Commands (Run from `data533_group_2/`)
* **Test Discovery:** `python -m unittest discover -s tests -v`
* **Explicit `unittest.TestSuite` Runner:** `python -m tests.run_test_suite`
  * Explicitly loads all 7 test classes (`TestEnergyQuery`, `TestEnergySummarizer`, `TestEnergyVisualizerBase`, `TestBarLineVisualizer`, `TestHeatmapVisualizer`, `TestExceptionHierarchy` and `TestEnergyAnalyticsPipeline`) via `unittest.TestLoader.loadTestsFromTestCase()` and prints a per-class pass/fail summary table.

### Verified Suite Summary (`Ran 43 tests — OK`)

| Layer | Test Module | Test Class | Tests |
| :--- | :--- | :--- | :---: |
| Unit (`query`) | `tests/unit/query/test_query.py` | `TestEnergyQuery` | 7 |
| Unit (`summarize`) | `tests/unit/summarize/test_summarize.py` | `TestEnergySummarizer` | 8 |
| Unit (`visualize`) | `tests/unit/visualize/test_base.py` | `TestEnergyVisualizerBase` | 5 |
| Unit (`visualize`) | `tests/unit/visualize/test_barline.py` | `TestBarLineVisualizer` | 7 |
| Unit (`visualize`) | `tests/unit/visualize/test_heatmap.py` | `TestHeatmapVisualizer` | 8 |
| Unit (`exceptions`) | `tests/unit/test_exceptions.py` | `TestExceptionHierarchy` | 3 |
| Integration (E2E) | `tests/integration/test_e2e_energy_analytics.py` | `TestEnergyAnalyticsPipeline` | 5 |
| **Total** | | | **43** |

### Clean-Checkout Verification
* Verified on a clean local checkout from `data533_group_2/`: both `python -m unittest discover -s tests -v` and `python -m tests.run_test_suite` discover and pass all **43 tests** (`0` failures), and `energy_demo.ipynb` runs end-to-end without errors.

### Regression Evidence

#### 1. Interface Contract Regression Caught During Subpackage Integration
* **Test Cases:** `TestEnergyVisualizerBase.test_fetch_summary_forwards_filter_kwargs` & `TestBarLineVisualizer.test_barline_returns_none_for_invalid_metric_or_empty_summary`
* **Observed Failure:** When `EnergySummarizer.summarize()` was updated to explicitly forward `meterID=None` alongside `buildingID`, existing visualizer tests expecting `filter(buildingID='BLD-NOT-EXIST')` failed with:

```text
  AssertionError: expected call not found.
  Expected: filter(buildingID='BLD-NOT-EXIST')
  Actual: filter(buildingID='BLD-NOT-EXIST', meterID=None)
```

* **Expected Result:** EnergyVisualizer._fetch_summary() and plot_barline() should consistently forward both buildingID and meterID filter arguments to EnergyQuery.filter() without dropping parameters, matching the shared subpackage interface contract.

* **Cause:** During subpackage integration, EnergySummarizer.summarize() was updated to explicitly pass meterID=None alongside buildingID when calling query.filter(). The existing visualizer mock assertions still checked for the previous single-argument signature (filter(buildingID=...)), immediately exposing the interface mismatch.

* **Resolution & Passing Result:** Confirmed that explicitly forwarding both buildingID and meterID is the intended contract across query, summarize, and visualize, and updated the mock assertions in test_base.py, test_barline.py, and test_heatmap.py to assert filter(buildingID=..., meterID=None) and filter(buildingID=None, meterID=...). Rerunning both test commands after the fix passed cleanly:

```text
Ran 32 tests — OK
```
#### 2. Summarizer Metric Calculation Regression (`TestEnergySummarizer`)
- **Test Case:** `TestEnergySummarizer.test_1d_asset_benchmarking_metrics`
- **Observed Failure:** Introducing a defect in the `avg_units` calculation inside `EnergySummarizer.summarize()` caused the unit test to fail immediately with `AssertionError: np.float64(10.0) != 20.0`:

![Summarizer regression failure output](images/summarize_regression_fail.png)
![Summarizer regression traceback](images/summarize_regression_traceback.png)

- **Expected Result:** `summarize()` should compute the exact arithmetic mean (`20.0`) for `avg_units` grouped by `buildingID`.
- **Resolution & Passing Result:** Restoring the mean aggregation logic resolved the defect and passed all 5 summarizer tests (`Ran 5 tests in 0.051s — OK`):

![Summarizer regression passing output](images/summarize_regression_pass.png)
