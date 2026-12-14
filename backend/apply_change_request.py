
import csv
import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
CSV_FILE = BASE_DIR / "data" / "kpi_late.csv"
DB_FILE = BASE_DIR / "data" / "network.db"

if not CSV_FILE.exists():
    raise FileNotFoundError(f"Missing file: {CSV_FILE}")

conn = sqlite3.connect(DB_FILE)
cursor = conn.cursor()

inserted_or_updated = 0
unchanged = 0

try:
    with open(CSV_FILE, "r", newline="", encoding="utf-8") as file:
        reader = csv.DictReader(file)

        for row in reader:
            cursor.execute("""
                INSERT INTO readings (
                    ingest_seq, ts, cell_id, dl_bytes_total,
                    prb_util, rrc_conn, drop_calls,
                    call_attempts, avail_sec
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(ts, cell_id) DO UPDATE SET
                    ingest_seq = excluded.ingest_seq,
                    dl_bytes_total = excluded.dl_bytes_total,
                    prb_util = excluded.prb_util,
                    rrc_conn = excluded.rrc_conn,
                    drop_calls = excluded.drop_calls,
                    call_attempts = excluded.call_attempts,
                    avail_sec = excluded.avail_sec
                WHERE excluded.ingest_seq > readings.ingest_seq
            """, (
                int(row["ingest_seq"]),
                row["ts"],
                row["cell_id"],
                int(row["dl_bytes_total"]),
                float(row["prb_util"]) if row["prb_util"] else None,
                int(row["rrc_conn"]) if row["rrc_conn"] else None,
                int(row["drop_calls"]) if row["drop_calls"] else None,
                int(row["call_attempts"]) if row["call_attempts"] else None,
                int(row["avail_sec"]) if row["avail_sec"] else 0
            ))

            if cursor.rowcount:
                inserted_or_updated += 1
            else:
                unchanged += 1

    conn.commit()

    print("CHANGE REQUEST: LATE ROWS APPLIED")
    print("Rows inserted or replaced:", inserted_or_updated)
    print("Rows unchanged:", unchanged)

except Exception:
    conn.rollback()
    raise

finally:
    conn.close()
    