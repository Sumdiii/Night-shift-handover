# Night-shift handover

## KPI pipeline

Run the four-worker pipeline from the project root in PowerShell:

```powershell
.\.venv\Scripts\python.exe backend\pipeline.py --workers 4
```

Compare one and four workers using separate databases:

```powershell
.\.venv\Scripts\python.exe backend\pipeline.py --workers 1 --database data\network_1.db
.\.venv\Scripts\python.exe backend\pipeline.py --workers 4 --database data\network_4.db
```

Observed benchmark on this machine (279,062 rows):

| Workers | Processing time | Processing speed |
| ---: | ---: | ---: |
| 1 | 46.23 seconds | 6,036.77 rows/second |
| 4 | 63.98 seconds | 4,361.92 rows/second |

These are machine- and run-specific measurements; four workers were slower in
this run.

## Flask API

Install the API dependencies and start the backend from the project root in
PowerShell:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe backend\app.py
```

The server calculates detection results once when it starts and serves the NOC
dashboard at http://127.0.0.1:5000/. Open these endpoints while it is running:

| Endpoint | URL |
| --- | --- |
| Dashboard | http://127.0.0.1:5000/ |
| Health | http://127.0.0.1:5000/api/health |
| Overview | http://127.0.0.1:5000/api/overview |
| Incidents | http://127.0.0.1:5000/api/incidents |
| Sleeping cells | http://127.0.0.1:5000/api/sleeping-cells |
| Traffic | http://127.0.0.1:5000/api/traffic |
| PRB averages | http://127.0.0.1:5000/api/prb |

The dashboard uses `/api/traffic-summary` for its chart, which aggregates
readings into 30-minute buckets. Raw per-cell intervals remain available from
`/api/traffic`.

## Streamlit dashboard

The interactive dashboard is in `frontend/dashboard.py`. From the project root
in PowerShell, install the dependencies and run it with:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\streamlit.exe run frontend\dashboard.py
```

The dashboard opens at http://localhost:8501. Before running it, place
`kpi_5min.csv`, `cells.csv`, and `maintenance.csv` in the `data` folder and
build `data\network.db` using the KPI pipeline above. Data files and generated
databases are excluded from Git; they are not included in the repository.
