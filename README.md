# ZIPTO NIGHT OWL

Night Delivery Performance & Unit Economics Dashboard built with Streamlit, Pandas, NumPy, and Plotly.

## GitHub upload copy

This folder is a reviewable copy of the application and selected project documentation. It includes sanitized notebooks, project questions, a non-confidential validation summary, and parameterized SQL examples. The original project and datasets were not changed.

Customer/order-level data, duplicate data files, cost assumptions, CFO reports and result workbooks are not included. Notebook outputs were cleared; local absolute paths were changed to relative paths, and notebook-generated files are directed to the ignored `data/generated/` folder. The SQL examples do not contain the internal store-cost rate. Do not commit confidential data or query results.

The app does not generate sample data. It reports the exact required input paths and stops if the local files are absent. This public-source package alone does not contain data to display the dashboard.

## Required local data

Place authorized source files locally at these paths; `.gitignore` excludes data files and folders:

```text
data/
├── raw/
│   ├── orders.csv
│   ├── stores.csv
│   ├── customers.csv
│   ├── experiment_assignment.csv
│   ├── cost_rider_by_hour.csv
│   └── cost_sheet.json
└── cleaned/
    ├── merged_orders.csv   # optional; preferred cleaned order source
    └── fix_orders.csv      # optional fallback cleaned order source
```

For an online deployment, use only data explicitly approved for public release or connect to an authenticated private data source. This package does neither.

## Run locally

Python 3.11 or later is recommended.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
streamlit run app.py
```

The dashboard reads local files and does not require MySQL. Notebooks and SQL examples also require the local source files; they are included without embedded data outputs.

## Included folders and files

- `app.py` — Streamlit dashboard entry point and interactive filters.
- `src/` — data loading, calculations, charts, insights, and shared styles.
- `.streamlit/config.toml` — non-secret theme configuration.
- `notebooks/` — original analysis notebooks with outputs removed and file paths made relative.
- `project requirements/` — sanitized project overview and business questions; source datasets are omitted.
- `reports/` — validation methodology and check categories; confidential results are omitted.
- `sql/` — reference queries using a private session variable for confidential cost inputs.
- `dashboard/` — retained folder; the Streamlit entry point is `app.py` at the package root.
- `requirements.txt` — required Python packages.
- `.gitignore` — excludes local data, secrets, virtual environments, and generated/binary outputs.

The original test file contains internal benchmark values and remains only in the original project.

## Upload using VS Code or GitHub website

Review the contents of this folder before uploading. Create a GitHub repository, then upload the contents of `github_upload` (including the hidden `.gitignore`, `.streamlit/config.toml`, and `src/`). Never upload local data, confidential reports, credentials, or `.venv`. No files have been pushed to GitHub.
