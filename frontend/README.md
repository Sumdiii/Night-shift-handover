# Streamlit NOC dashboard

## Project layout

The dashboard lives in `frontend/` and uses the detection engine in `backend/`:

```text
night-shift-handover/
├── frontend/
│   └── dashboard.py
├── backend/
│   └── detection.py
└── data/
    ├── network.db
    ├── cells.csv
    └── maintenance.csv
```

## Install

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## Run

From the project root:

```powershell
.\.venv\Scripts\streamlit.exe run frontend\dashboard.py
```

Streamlit will print a local URL, usually http://localhost:8501.

## Notes

- The dashboard imports and runs the existing `backend/detection.py`.
- It reads the existing SQLite database and reference CSV files.
- Use the sidebar's **Refresh data** button after updating the database or detection code.
- Detection results are recalculated when the cached data is refreshed.
- Traffic is displayed using decimal GB (1 GB = 1,000,000,000 bytes).
- Sleeping-cell candidates are preliminary and require operator validation.
- The CSV inputs and generated database are ignored by Git and must be provided locally.
