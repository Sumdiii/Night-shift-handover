import csv
import sqlite3
import statistics
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

ROOT = Path(__file__).resolve().parents[1]

DB_PATH = ROOT / "data" / "network.db"
CELLS_PATH = ROOT / "data" / "cells.csv"
MAINTENANCE_PATH = ROOT / "data" / "maintenance.csv"

INTERVAL = timedelta(minutes=5)
MIN_DOWN_INTERVALS = 3
BYTES_PER_GB = 1_000_000_000


# --------------------------------------------------
# TIMESTAMP HANDLING
# --------------------------------------------------

def parse_utc(value):
    return datetime.fromisoformat(
        value.replace("Z", "+00:00")
    ).astimezone(timezone.utc)


# --------------------------------------------------
# LOAD CELL INFORMATION
# --------------------------------------------------

def load_cells():
    with open(CELLS_PATH, newline="", encoding="utf-8-sig") as file:
        return {
            row["cell_id"]: row
            for row in csv.DictReader(file)
        }


# --------------------------------------------------
# LOAD MAINTENANCE WINDOWS
# --------------------------------------------------

def load_maintenance():
    windows = defaultdict(list)

    with open(
        MAINTENANCE_PATH,
        newline="",
        encoding="utf-8-sig"
    ) as file:

        for row in csv.DictReader(file):

            start = datetime.strptime(
                row["start_ist"],
                "%Y-%m-%d %H:%M"
            ).replace(
                tzinfo=timezone(timedelta(hours=5, minutes=30))
            )

            end = datetime.strptime(
                row["end_ist"],
                "%Y-%m-%d %H:%M"
            ).replace(
                tzinfo=timezone(timedelta(hours=5, minutes=30))
            )

            windows[row["site_id"]].append((
                start.astimezone(timezone.utc),
                end.astimezone(timezone.utc)
            ))

    return windows


# --------------------------------------------------
# LOAD KPI READINGS FROM SQLITE
# --------------------------------------------------

def load_readings():

    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row

    try:
        rows = connection.execute("""
            SELECT
                ingest_seq,
                ts,
                cell_id,
                dl_bytes_total,
                prb_util,
                rrc_conn,
                drop_calls,
                call_attempts,
                avail_sec
            FROM readings
            ORDER BY cell_id, ts
        """).fetchall()

    finally:
        connection.close()

    readings = defaultdict(list)

    for row in rows:
        item = dict(row)
        item["time"] = parse_utc(item["ts"])
        readings[item["cell_id"]].append(item)

    return readings


# --------------------------------------------------
# TRAFFIC CALCULATION
# --------------------------------------------------

def calculate_traffic(readings):

    traffic = []

    for cell_id, rows in readings.items():

        previous_counter = None

        for row in rows:

            current = row["dl_bytes_total"]

            if previous_counter is None:
                delta = 0

            elif current < previous_counter:
                delta = current

            else:
                delta = current - previous_counter

            traffic.append({
                "cell_id": cell_id,
                "time": row["time"],
                "traffic_bytes": delta,
                "avail_sec": row["avail_sec"]
            })

            previous_counter = current

    return traffic


# --------------------------------------------------
# INCIDENT DETECTION
# --------------------------------------------------

def detect_incidents(readings, cells, maintenance):

    cell_incidents = []

    # Detect incidents for individual cells
    for cell_id, rows in readings.items():

        cell = cells.get(cell_id, {})
        site_id = cell.get("site_id")

        down_run = []

        def save_run(run):

            if len(run) < MIN_DOWN_INTERVALS:
                return

            start = run[0]["time"]
            end = run[-1]["time"] + INTERVAL

            cell_incidents.append({
                "cell_id": cell_id,
                "site_id": site_id,
                "start_dt": start,
                "end_dt": end,
                "intervals": len(run)
            })

        for row in rows:

            is_down = row["avail_sec"] == 0

            if is_down:

                if (
                    down_run
                    and row["time"] != down_run[-1]["time"] + INTERVAL
                ):
                    save_run(down_run)
                    down_run = []

                down_run.append(row)

            else:
                save_run(down_run)
                down_run = []

        save_run(down_run)

    # Group incidents by site
    by_site = defaultdict(list)

    for incident in cell_incidents:
        by_site[incident["site_id"]].append(incident)

    merged_incidents = []

    # Merge overlapping incidents at the same site
    for site_id, events in by_site.items():

        events.sort(
            key=lambda item: (item["start_dt"], item["end_dt"])
        )

        merged = []

        for event in events:

            if (
                not merged
                or event["start_dt"] >= merged[-1]["end_dt"]
            ):

                merged.append({
                    "site_id": site_id,
                    "start_dt": event["start_dt"],
                    "end_dt": event["end_dt"],
                    "cell_ids": [event["cell_id"]],
                    "intervals": event["intervals"]
                })

            else:

                current = merged[-1]

                current["end_dt"] = max(
                    current["end_dt"],
                    event["end_dt"]
                )

                if event["cell_id"] not in current["cell_ids"]:
                    current["cell_ids"].append(event["cell_id"])

                current["intervals"] += event["intervals"]

        # Classify merged incidents
        for event in merged:

            start = event["start_dt"]
            end = event["end_dt"]

            planned = any(
                start >= window_start
                and end <= window_end
                for window_start, window_end
                in maintenance.get(site_id, [])
            )

            cell_ids = sorted(event["cell_ids"])

            merged_incidents.append({
                "cell_id": cell_ids[0],
                "cell_ids": cell_ids,
                "site_id": site_id,
                "start": start.isoformat(),
                "end": end.isoformat(),
                "duration_minutes": int(
                    (end - start).total_seconds() / 60
                ),
                "intervals": event["intervals"],
                "classification": (
                    "Planned" if planned else "Unplanned"
                )
            })

    return sorted(
        merged_incidents,
        key=lambda item: (item["start"], item["site_id"] or "")
    )


# --------------------------------------------------
# PRB UTILISATION
# --------------------------------------------------

def calculate_prb_averages(readings, cells):

    vendor_values = defaultdict(list)

    for cell_id, rows in readings.items():

        vendor = cells.get(cell_id, {}).get(
            "vendor", ""
        ).upper()

        for row in rows:

            value = row["prb_util"]

            if value is None:
                continue

            value = float(value)

            # CHARLIE sends ratios; convert to percentage
            if vendor == "CHARLIE":
                value *= 100

            vendor_values[vendor].append(value)

    return {
        vendor: round(statistics.mean(values), 2)
        for vendor, values in vendor_values.items()
        if values
    }


# --------------------------------------------------
# SLEEPING CELL DETECTION
# --------------------------------------------------

def detect_sleeping_cells(readings, cells):

    suspects = []

    for cell_id, rows in readings.items():

        cell = cells.get(cell_id, {})

        if cell.get("status", "").strip().lower() != "active":
            continue

        if len(rows) < 12:
            continue

        recent = rows[-12:]
        history = rows[:-12]

        historical_traffic = []
        previous = None

        for row in history:

            current = row["dl_bytes_total"]

            if previous is not None:

                if current < previous:
                    delta = current
                else:
                    delta = current - previous

                if delta > 0:
                    historical_traffic.append(delta)

            previous = current

        if len(historical_traffic) < 6:
            continue

        baseline = statistics.median(historical_traffic)

        if baseline <= 0:
            continue

        recent_deltas = []
        previous = None

        for row in recent:

            current = row["dl_bytes_total"]

            if previous is not None:

                if current < previous:
                    delta = current
                else:
                    delta = current - previous

                recent_deltas.append(delta)

            previous = current

        if not recent_deltas:
            continue

        recent_average = statistics.mean(recent_deltas)

        available_intervals = sum(
            row["avail_sec"] > 0
            for row in recent
        )

        if (
            available_intervals >= 10
            and recent_average < baseline * 0.10
        ):

            suspects.append({
                "cell_id": cell_id,
                "site_id": cell.get("site_id"),
                "vendor": cell.get("vendor"),
                "historical_median_bytes": round(baseline, 2),
                "recent_average_bytes": round(recent_average, 2),
                "traffic_ratio_percent": round(
                    recent_average / baseline * 100, 2
                ),
                "available_intervals": available_intervals,
                "reason": (
                    "Recent traffic is below 10% "
                    "of historical median"
                )
            })

    return suspects


# --------------------------------------------------
# RUN COMPLETE DETECTION ENGINE
# --------------------------------------------------

def run_detection():

    print("Loading data...")

    cells = load_cells()
    maintenance = load_maintenance()
    readings = load_readings()

    print("Calculating traffic...")

    traffic = calculate_traffic(readings)

    print("Detecting incidents...")

    incidents = detect_incidents(
        readings,
        cells,
        maintenance
    )

    print("Calculating PRB averages...")

    prb = calculate_prb_averages(
        readings,
        cells
    )

    print("Detecting sleeping-cell suspects...")

    sleeping = detect_sleeping_cells(
        readings,
        cells
    )

    total_traffic = sum(
        item["traffic_bytes"]
        for item in traffic
    )

    planned_count = sum(
        item["classification"] == "Planned"
        for item in incidents
    )

    unplanned_count = sum(
        item["classification"] == "Unplanned"
        for item in incidents
    )

    print("\n========== DETECTION SUMMARY ==========")

    print("Total cells:", len(cells))
    print("Cells with readings:", len(readings))
    print("Traffic intervals:", len(traffic))

    print(
        "Total traffic (GB):",
        round(total_traffic / BYTES_PER_GB, 3)
    )

    print("Incidents:", len(incidents))
    print("Planned incidents:", planned_count)
    print("Unplanned incidents:", unplanned_count)

    print("Sleeping-cell suspects:", len(sleeping))

    print("PRB averages by vendor:", prb)

    if sleeping:

        print("\nSLEEPING CELL DETAILS")

        for suspect in sleeping:
            print(suspect)

    return {
        "traffic": traffic,
        "incidents": incidents,
        "prb_averages": prb,
        "sleeping_cells": sleeping
    }


# --------------------------------------------------
# MAIN
# --------------------------------------------------

if __name__ == "__main__":
    run_detection()