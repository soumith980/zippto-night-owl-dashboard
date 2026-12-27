# ZIPTO NIGHT OWL

Night Delivery Performance & Unit Economics Dashboard built with Streamlit, Pandas, NumPy, and Plotly.

## Included data

The six required raw inputs are included under `data/raw/`, along with `riders.csv` used by the analysis notebooks. They were copied from the original project without modifying the originals. The app cleans the raw orders in memory when no cleaned order file is present, so no duplicate cleaned exports are needed.

```text
data/raw/
├── orders.csv
├── stores.csv
├── customers.csv
├── experiment_assignment.csv
├── cost_rider_by_hour.csv
├── cost_sheet.json
└── riders.csv                 # used by notebooks; not required by app.py
```

The loader uses paths relative to the repository root and does not access files outside the repository. `.gitignore` allows only the six app inputs plus `riders.csv` under `data/raw/`; other CSV/JSON files and generated exports remain ignored. The notebooks have no saved outputs, use relative paths, and write generated files into the ignored `data/generated/` folder.

The project owner has approved these input files for publication. Treat the GitHub repository as public: anyone can view or download files committed to it. The CFO memo, result workbook, and detailed validation report are not included.

## Run locally

Python 3.11 or later is recommended.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
streamlit run app.py
```

The dashboard reads the repository's `data/raw/` files and does not require MySQL. Notebook outputs are cleared. Set the notebook kernel working directory to the repository root. Run `02_data_cleaning.ipynb` before `03_Unit_conomics.ipynb`; generated files go under the ignored `data/generated/` folder, not over the original source files.

## Deploy on Streamlit Community Cloud

After reviewing and pushing the approved files to GitHub:

1. Sign in to Streamlit Community Cloud with the GitHub account that can access the repository.
2. Choose **Create app** and select `soumith980/zippto-night-owl-dashboard`.
3. Select the `main` branch and set the main file path to `app.py`.
4. Confirm the app requirements file is `requirements.txt` at the repository root, then deploy.
5. When deployment completes, open the app URL Streamlit provides and share that URL.

The deployed app reads data bundled under `data/raw/`. Do not add `.venv`, credentials, unapproved datasets, or confidential reports to the public repository.

## Included folders and files

- `app.py` — Streamlit dashboard entry point and interactive filters.
- `src/` — data loading, calculations, charts, insights, and shared styles.
- `.streamlit/config.toml` — non-secret theme configuration.
- `data/raw/` — the six required dashboard inputs and the rider dimension used by notebooks.
- `notebooks/` — analysis notebooks with outputs removed and file paths made relative.
- `project requirements/` — project overview and business questions.
- `reports/` — validation methodology and check categories; confidential results are omitted.
- `sql/` — reference queries using a private session variable for confidential cost inputs.
- `dashboard/` — retained folder; the Streamlit entry point is `app.py` at the package root.
- `requirements.txt` — required Python packages.
- `.gitignore` — excludes local data, secrets, virtual environments, and generated/binary outputs.

The original test file contains internal benchmark values and remains only in the original project.

## Publish after review

The code-only version is already in the configured GitHub repository. The dataset bundle and README/ignore-rule updates in this working copy have not been committed or pushed. Review the pending changes in VS Code before publishing them to the `main` branch. Keep only the seven listed input files under `data/raw/`; do not add other local data, credentials, or `.venv`.
