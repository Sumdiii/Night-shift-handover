
from flask import Flask, jsonify, send_from_directory
from flask_cors import CORS
from pathlib import Path

from backend.detection import load_cells, load_readings, run_detection
app = Flask(__name__)
CORS(app)

BASE_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = BASE_DIR / "frontend"

results = run_detection()


@app.route("/")
def home():
    return send_from_directory(FRONTEND_DIR, "index.html")


@app.route("/style.css")
def stylesheet():
    return send_from_directory(FRONTEND_DIR, "style.css")


@app.route("/script.js")
def javascript():
    return send_from_directory(FRONTEND_DIR, "script.js")


@app.route("/api/status")
def status():
    return jsonify({
        "status": "running",
        "message": "Night Shift Handover API"
    })


@app.route("/api/overview")
def overview():
    incidents = results["incidents"]
    sleeping = results["sleeping_cells"]

    total_bytes = sum(
        item["traffic_bytes"] for item in results["traffic"]
    )

    return jsonify({
        "total_cells": len(load_cells()),
        "cells_with_readings": len(load_readings()),
        "total_traffic_gb": round(total_bytes / 1_000_000_000, 3),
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


@app.route("/api/prb")
def prb():
    return jsonify(results["prb_averages"])


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
