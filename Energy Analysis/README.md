# Energy Consumption Analysis

### Problem
Help building managers make sense of energy consumption patterns over time

##### Intended users
- building managers

### Package Overview
A lightweight package that provides query results, summarizes and visualizes energy consumption patterns

### Initial Scope
* Read and query records
* Summarize by input (building ID, meter ID etc.)
* Visualize data

### Out of Scope
* Data wrangling
* Data Storage 
* Dashboards
* Billing

### Core public operations
1. Query by parameter
2. Summarize by parameter
3. Heat map visualization 
4. Bar and Line chart visualization

### Sub Packages

  **Query** retrieves the data filtered by building\_id, meter\_id and time frame
  
  **Summarize** calls **Query** to retrieve matching records and provides aggregated usage based on inputs
  
  **Visualize** calls **Summarize** to plot usage patterns

### Storage Choice and why it suits the problem
CSV files keep the package portable, and easy to inspect. It fits the tabular energy data without complex database setup

* **Storage Format:** Read-only flat **CSV files** stored under the `data/` directory.
  
* **Sample Data Files:**
  * `data/readings.csv` *(Required)*: Time-series meter logs containing columns `buildingID`, `meterID`, `timestamp`, and `units` (kWh).
  * `data/campus_config.csv` *(Optional — "Bring Your Own Data Model")*: Metadata lookup table keyed on `(buildingID, meterID)` adding custom attributes such as `building_name`, `meter_scope` (e.g., HVAC, Lighting), `zone_type`, and `room_name`.

* **How to pass readings file**
  Pass the relative or absolute file path when instantiating `EnergyQuery` (or directly into `query_energy` / `summarize_energy`):

  ```python
  from energy_analytics.query.query import EnergyQuery

  # With readings.csv only:
  query = EnergyQuery("data/readings.csv")

  # With optional metadata enrichment:
  query = EnergyQuery("data/readings.csv", config_filepath="data/campus_config.csv")
  ```

### Package Architecture & Module Responsibilities

```text
energy-analytics-pkg/
├── README.md                          # Package documentation, setup, and usage guide
├── TEST.md                            # Testing strategy, coverage breakdown, and regression evidence
├── images/
│   ├── summarize_regression_fail.png
│   ├── summarize_regression_traceback.png
│   └── summarize_regression_pass.png
├── requirements.txt                   # Third-party package dependencies (pandas, matplotlib, seaborn)
├── data/
│   ├── readings.csv                   # Required smart-meter time-series readings
│   └── campus_config.csv              # Optional facility/meter metadata lookup table
├── energy_analytics/
│   ├── __init__.py                    # Top-level package exports
│   ├── exceptions.py
│   ├── query/                         # Subpackage 1: Ingestion, calendar enrichment & filtering
│   │   ├── __init__.py
│   │   └── query.py
│   ├── summarize/                     # Subpackage 2: 1D aggregations & 2D pivot tables
│   │   ├── __init__.py
│   │   └── summary.py
│   └── visualize/                     # Subpackage 3: Inheritance-based visualizations
│       ├── __init__.py
│       ├── base.py
│       ├── heatmap.py
│       └── barline.py
├── tests/                             # Automated unittest suite (32 tests across 6 classes)
│   ├── __init__.py
│   ├── run_test_suite.py              # Central TestSuite runner with per-class summary
│   ├── unit/                          # Isolated subpackage unit tests
│   │   ├── __init__.py
        ├── test_exceptions.py
│   │   ├── query/
│   │   │   ├── __init__.py
│   │   │   └── test_query.py
│   │   ├── summarize/
│   │   │   ├── __init__.py
│   │   │   └── test_summarize.py
│   │   └── visualize/
│   │       ├── __init__.py
│   │       ├── test_base.py
│   │       ├── test_barline.py
│   │       └── test_heatmap.py
│   └── integration/                   # End-to-end stored-data pipeline tests
│       ├── __init__.py
│       └── test_e2e_energy_analytics.py
└── energy_demo.ipynb                  # Notebook to run the demo
```

### Installation & PyPI Release

- **PyPI Project:** [mds2026-energy-analytics-g2 on PyPI](https://pypi.org/project/mds2026-energy-analytics-g2/)
- **Released Version:** `0.1.0`
- **Distribution Name:** `mds2026-energy-analytics-g2`
- **Import Package Name:** `energy_analytics`

Install directly from PyPI:

```bash
pip install mds2026-energy-analytics-g2
```

Quick verification example:

```python
from energy_analytics import EnergyQuery, summarize_energy

query = EnergyQuery("data/readings.csv")
filtered_df = query.filter()
summary_df = summarize_energy("data/readings.csv", group_by="buildingID")
```

### Environment Setup, Demo & Running the Tests

1. **Clone the repository and navigate to the project root:**
   ```bash
   git clone https://github.com/ubco-mds-2026-labs/data533_group_2.git
cd data533_group_2
   ```

2. **Install required third-party packages:**
   *(If using Google Colab, Anaconda, or a pre-configured Jupyter environment, these packages may already be installed.)*
   ```bash
   pip install -r requirements.txt
   ```

3. **Launch the demo notebook and run all cells:**
   ```bash
   jupyter notebook energy_demo.ipynb
   ```
   *(To verify fresh-session persistence, click **Kernel → Restart & Run All** inside the notebook.)*

4. **Run the automated test suite** *(from the repository root `data533_group_2/`)*:
   Our suite uses Python's standard library `unittest` framework (**32 tests** across unit and stored-data integration layers). For the full test strategy, coverage summary, and regression evidence, see [TEST.md](TEST.md).

   - **Option 1 — Automatic Test Discovery (discovers all unit & integration tests):**
     ```bash
     python -m unittest discover -s tests -v
     ```

   - **Option 2 — Explicit `unittest.TestSuite` Runner (`tests/run_test_suite.py`):**
     ```bash
     python -m tests.run_test_suite
     ```
     *(Named `run_test_suite.py` without a `test_` prefix so `unittest discover` does not execute tests twice. Prints a per-class pass/fail summary table at the end of the run.)*

### Expected Results for Verification
* **Operation 1 (`query_energy`):** Returns a `pandas.DataFrame` containing only rows matching the provided columns.
* **Operation 2 (`summarize_energy`):** Returns a 1D `pandas.DataFrame` for the provided row and columns
* **Operation 3 (`plot_heatmap`):** Returns a `matplotlib.figure.Figure` displaying a heat map visualization
* **Operation 4 (`plot_barline`):** Returns a `matplotlib.figure.Figure` displaying vertical bars overlaid with an orange marker trend line.


### Known Limitations
* **Read-Only Dataset:** The package does not write or mutate records back to readings file; all filtering and enrichment occur in memory.
* **In-Memory Processing:** Designed for campus-scale CSV logs; very large multi-year high-resolution datasets (>10M rows) may require chunked loading or a database backend.

### AI Assistance Disclosure
* AI coding assistants were used during development to refine docstrings, coding assistance, and draft documentation. All code was reviewed, tested, and validated by the package authors


## Development, Testing & Collaborative Review
- **Project Board:** [Team Project Board](https://github.com/orgs/ubco-mds-2026-labs/projects/6)

## Contributions
For detailed team member PRs, regression evidence, and AI-assisted review evaluations, please see [contributions.md](contributions.md).

### CI Verification Evidence
- **Failed CI Run (temporary failing test):** <[Failed CI Run](https://github.com/ubco-mds-2026-labs/data533_group_2/actions/runs/48620654037/job/149417677139?pr=38)>
- **Passing CI Run (after removing temporary failing test):** <[Passing CI Run](https://github.com/ubco-mds-2026-labs/data533_group_2/actions/runs/48622882235/job/149425656155?pr=38)>

