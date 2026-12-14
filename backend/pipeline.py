import csv
import sqlite3
import argparse
import time

from datetime import datetime, timezone
from concurrent.futures import ProcessPoolExecutor
from collections import deque

DB_SCHEMA = """
CREATE TABLE IF NOT EXISTS readings (
    ingest_seq INTEGER,
    ts TEXT,
    cell_id TEXT,
    dl_bytes_total INTEGER,
    prb_util REAL,
    rrc_conn INTEGER,
    drop_calls INTEGER,
    call_attempts INTEGER,
    avail_sec INTEGER,
    PRIMARY KEY (cell_id, ts)
);
"""

def process_batch(rows):
    """Process a batch in a separate worker."""
    result = []

    for row in rows:
        result.append((
            int(row["ingest_seq"]),
            row["ts"],
            row["cell_id"],
            int(row["dl_bytes_total"]),
            float(row["prb_util"]) if row["prb_util"] else None,
            int(row["rrc_conn"]),
            int(row["drop_calls"]),
            int(row["call_attempts"]),
            int(row["avail_sec"])
        ))

    return result

def save_batch(connection, rows):
    """Save readings and retain the highest ingest_seq."""

    connection.executemany("""
        INSERT INTO readings VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(cell_id, ts)
        DO UPDATE SET
            ingest_seq = excluded.ingest_seq,
            dl_bytes_total = excluded.dl_bytes_total,
            prb_util = excluded.prb_util,
            rrc_conn = excluded.rrc_conn,
            drop_calls = excluded.drop_calls,
            call_attempts = excluded.call_attempts,
            avail_sec = excluded.avail_sec
        WHERE excluded.ingest_seq > readings.ingest_seq
    """, rows)

    connection.commit()

def run_pipeline(file_path, db_path, workers, batch_size):

    start_time = time.perf_counter()

    connection = sqlite3.connect(db_path)
    connection.execute(DB_SCHEMA)

    total_read = 0
    total_late = 0
    total_submitted = 0

    latest_timestamp = None
    pending = deque()

    def save_completed(future):
        save_batch(connection, future.result())

    with ProcessPoolExecutor(max_workers=workers) as executor:

        batch = []

        with open(file_path, "r", newline="", encoding="utf-8-sig") as file:

            reader = csv.DictReader(file)

            required = {
                "ingest_seq", "ts", "cell_id",
                "dl_bytes_total", "prb_util",
                "rrc_conn", "drop_calls",
                "call_attempts", "avail_sec"
            }

            missing = required - set(reader.fieldnames or [])

            if missing:
                raise ValueError(f"Missing columns: {missing}")

            for row in reader:

                total_read += 1

                current_ts = datetime.strptime(
                    row["ts"], "%Y-%m-%dT%H:%M:%SZ"
                ).replace(tzinfo=timezone.utc)

                # Track the newest interval observed in arrival order.
                if latest_timestamp is None or current_ts > latest_timestamp:
                    latest_timestamp = current_ts

                # Reject rows arriving more than 2 hours late.
                if (latest_timestamp - current_ts).total_seconds() > 7200:
                    total_late += 1
                    continue

                batch.append(row)

                if len(batch) >= batch_size:
                    pending.append(
                        executor.submit(process_batch, batch)
                    )
                    total_submitted += len(batch)
                    batch = []

                # Bound the number of queued batches to control memory.
                if len(pending) >= workers * 2:
                    save_completed(pending.popleft())

            if batch:
                pending.append(
                    executor.submit(process_batch, batch)
                )
                total_submitted += len(batch)

            while pending:
                save_completed(pending.popleft())

    unique_rows = connection.execute(
        "SELECT COUNT(*) FROM readings"
    ).fetchone()[0]

    connection.close()

    elapsed = time.perf_counter() - start_time

    print("\n========== PIPELINE RESULTS ==========")
    print("Workers:", workers)
    print("Rows read:", total_read)
    print("Rows accepted:", total_submitted)
    print("Rows rejected as too late:", total_late)
    print("Unique cell intervals:", unique_rows)
    print("Processing time:", round(elapsed, 2), "seconds")
    print(
        "Processing speed:",
        round(total_read / elapsed, 2),
        "rows/second"
    )
    print("======================================")

if __name__ == "__main__":

    parser = argparse.ArgumentParser()

    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--batch-size", type=int, default=1000)
    parser.add_argument("--input", default="data/kpi_5min.csv")
    parser.add_argument("--database", default="data/network.db")

    args = parser.parse_args()

    run_pipeline(
        args.input,
        args.database,
        args.workers,
        args.batch_size
    )
