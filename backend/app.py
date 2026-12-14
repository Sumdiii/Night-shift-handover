
from collections import defaultdict
from pathlib import Path

from flask import Flask, jsonify
from flask_cors import CORS

from detection import load_cells, load_readings, run_detection

ROOT = Path(__file__).resolve().parents[1]
FRONTEND_DIR = ROOT / "frontend"

app = Flask(
    __name__,
    static_folder=str(FRONTEND_DIR),
    static_url_path=""
)
CORS(app)

# Load detection results when Flask starts
results = run_detection()


@app.route("/")
def home():
    return app.send_static_file("index.html")


@app.route("/api/health")
def health():
    return jsonify({
        "message": "Night Shift Handover API",
        "status": "running"
    })


@app.route("/api/overview")
def overview():
    incidents = results["incidents"]
    sleeping = results["sleeping_cells"]

    total_traffic_bytes = sum(
        item["traffic_bytes"] for item in results["traffic"]
    )

    return jsonify({
        "total_cells": len(load_cells()),
        "cells_with_readings": len(load_readings()),

        # Assignment specifies 1 GB = 1,000,000,000 bytes
        "total_traffic_gb": round(
            total_traffic_bytes / 1_000_000_000, 3
        ),

        "total_incidents": len(incidents),

        "planned_incidents": sum(
            item["classification"] == "Planned"
            for item in incidents
        ),

        "unplanned_incidents": sum(
            item["classification"] == "Unplanned"
            for item in incidents
        ),

        "sleeping_cell_suspects": len(sleeping),
        "prb_averages": results["prb_averages"]
    })


@app.route("/api/incidents")
def incidents():
    return jsonify(results["incidents"])


@app.route("/api/sleeping-cells")
def sleeping_cells():
    return jsonify(results["sleeping_cells"])


@app.route("/api/traffic")
def traffic():
    return jsonify([
        {
            "cell_id": item["cell_id"],
            "time": item["time"].isoformat(),
            "traffic_bytes": item["traffic_bytes"]
        }
        for item in results["traffic"]
    ])


@app.route("/api/traffic-summary")
def traffic_summary():
    buckets = defaultdict(int)

    for item in results["traffic"]:
        timestamp = item["time"]
        bucket_time = timestamp.replace(
            minute=(timestamp.minute // 30) * 30,
            second=0,
            microsecond=0
        )
        buckets[bucket_time] += item["traffic_bytes"]

    return jsonify([
        {
            "time": timestamp.isoformat(),
            "traffic_bytes": traffic_bytes
        }
        for timestamp, traffic_bytes in sorted(buckets.items())
    ])


@app.route("/api/prb")
def prb():
    return jsonify(results["prb_averages"])


if __name__ == "__main__":
    app.run(port=5000)
