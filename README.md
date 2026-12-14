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

## Run the dashboard locally

From the project root in PowerShell, install the dependencies, add the CSV
inputs to `data`, build the database, and start Flask:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe backend\pipeline.py --workers 4
.\.venv\Scripts\python.exe backend\app.py
```

Open the dashboard at [http://127.0.0.1:5000/](http://127.0.0.1:5000/) while
Flask is running. This address is local-only; visitors to GitHub cannot access
your computer through it.

The API calculates detection results at startup and provides these endpoints:

| Endpoint | URL |
| --- | --- |
| Dashboard | http://127.0.0.1:5000/ |
| Status | http://127.0.0.1:5000/api/status |
| Overview | http://127.0.0.1:5000/api/overview |
| Incidents | http://127.0.0.1:5000/api/incidents |
| Sleeping cells | http://127.0.0.1:5000/api/sleeping-cells |
| Traffic | http://127.0.0.1:5000/api/traffic |
| PRB averages | http://127.0.0.1:5000/api/prb |

The CSV inputs and generated database are excluded from Git and must be
provided locally before running the pipeline and dashboard.
