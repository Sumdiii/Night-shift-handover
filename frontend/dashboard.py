from pathlib import Path
import sys
from datetime import datetime

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

# ---------------------------------------------------------
# PATHS AND PROJECT IMPORTS
# ---------------------------------------------------------

ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

try:
    from detection import (
        load_cells,
        load_readings,
        run_detection,
    )
except Exception as exc:
    st.error(
        "Could not import backend/detection.py. "
        "Make sure frontend/dashboard.py and backend/detection.py "
        "are both present in the project."
    )
    st.exception(exc)
    st.stop()

# ---------------------------------------------------------
# PAGE CONFIG AND THEME
# ---------------------------------------------------------

st.set_page_config(
    page_title="NOC | Night Shift Handover",
    page_icon="📡",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=Space+Grotesk:wght@500;600;700&display=swap');

    :root {
        --bg: #0b1220;
        --panel: #111c2e;
        --panel2: #142137;
        --line: #26364d;
        --text: #edf3fc;
        --muted: #91a3bb;
        --blue: #55a6ff;
        --purple: #a78bfa;
        --orange: #f6a64b;
        --red: #f07178;
        --green: #42d6a4;
    }

    .stApp {
        background: var(--bg);
        color: var(--text);
        font-family: 'DM Sans', sans-serif;
    }
    [data-testid="stHeader"] { background: rgba(11,18,32,0.92); }
    [data-testid="stSidebar"] {
        background: #0e192a;
        border-right: 1px solid var(--line);
    }
    [data-testid="stSidebar"] * { color: #dbe7f5; }
    .block-container { padding-top: 2rem; padding-bottom: 2rem; max-width: 1600px; }
    h1, h2, h3 { font-family: 'Space Grotesk', sans-serif; color: var(--text); }
    h1 { letter-spacing: -1px; font-size: 2.15rem; }
    h2 { font-size: 1.25rem; }
    p, label, .stCaption { color: var(--muted); }

    .eyebrow {
        color: #7f93ad;
        letter-spacing: 2px;
        font-size: 0.68rem;
        font-weight: 700;
        margin-bottom: 0.45rem;
    }
    .subtext { color: var(--muted); margin-top: -0.55rem; }
    .metric-card {
        background: linear-gradient(145deg, #142239, #101b2d);
        border: 1px solid var(--line);
        border-radius: 14px;
        padding: 17px 19px;
        min-height: 132px;
    }
    .metric-label {
        color: #a9bad0;
        font-size: 0.78rem;
        font-weight: 600;
    }
    .metric-value {
        color: #f4f7fc;
        font-family: 'Space Grotesk', sans-serif;
        font-size: 2rem;
        font-weight: 700;
        margin-top: 11px;
        line-height: 1.1;
    }
    .metric-note { color: #8295ae; font-size: 0.72rem; margin-top: 8px; }
    .panel {
        background: var(--panel);
        border: 1px solid var(--line);
        border-radius: 14px;
        padding: 16px 18px 10px 18px;
    }
    .status-pill {
        display: inline-block;
        background: #15392f;
        color: #65dfb4;
        border: 1px solid #28624f;
        border-radius: 30px;
        padding: 5px 11px;
        font-size: 0.72rem;
        font-weight: 700;
    }
    div[data-testid="stDataFrame"] {
        border: 1px solid var(--line);
        border-radius: 10px;
        overflow: hidden;
    }
    .small-muted { color: #8295ae; font-size: 0.76rem; }
    div.stButton > button {
        border-radius: 9px;
        border: 1px solid #34506f;
        background: #172942;
        color: #eaf3ff;
    }
    div.stButton > button:hover {
        border-color: var(--blue);
        color: white;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# ---------------------------------------------------------
# DATA LOADING
# ---------------------------------------------------------

@st.cache_data(show_spinner="Loading network data and running detection...")
def load_dashboard_data():
    result = run_detection()
    cells = load_cells()
    readings = load_readings()

    traffic_df = pd.DataFrame(result["traffic"])
    incidents_df = pd.DataFrame(result["incidents"])
    sleeping_df = pd.DataFrame(result["sleeping_cells"])

    if not traffic_df.empty:
        traffic_df["time"] = pd.to_datetime(traffic_df["time"], utc=True)
        traffic_df["traffic_gb"] = traffic_df["traffic_bytes"] / 1_000_000_000

    if not incidents_df.empty:
        incidents_df["start"] = pd.to_datetime(incidents_df["start"], utc=True)
        incidents_df["end"] = pd.to_datetime(incidents_df["end"], utc=True)

    total_bytes = (
        float(traffic_df["traffic_bytes"].sum())
        if not traffic_df.empty else 0.0
    )

    overview = {
        "total_cells": len(cells),
        "cells_with_readings": len(readings),
        "traffic_intervals": len(traffic_df),
        "total_traffic_gb": total_bytes / 1_000_000_000,
        "total_incidents": len(incidents_df),
        "planned_incidents": (
            int((incidents_df["classification"] == "Planned").sum())
            if not incidents_df.empty else 0
        ),
        "unplanned_incidents": (
            int((incidents_df["classification"] == "Unplanned").sum())
            if not incidents_df.empty else 0
        ),
        "sleeping_cell_suspects": len(sleeping_df),
        "prb_averages": result["prb_averages"],
    }

    return overview, traffic_df, incidents_df, sleeping_df


# ---------------------------------------------------------
# SIDEBAR
# ---------------------------------------------------------

with st.sidebar:
    st.markdown("## 📡 NETOPS")
    st.caption("NETWORK OPERATIONS CENTER")
    st.divider()
    page = st.radio(
        "WORKSPACE",
        [
            "Overview",
            "Incident Monitor",
            "Sleeping Cells",
            "Performance",
            "Handover Summary",
        ],
        label_visibility="visible",
    )
    st.divider()
    st.markdown("**SHIFT STATUS**")
    st.markdown('<span class="status-pill">● NIGHT SHIFT</span>', unsafe_allow_html=True)
    st.caption("Local monitoring environment")
    st.divider()
    if st.button("↻ Refresh data", use_container_width=True):
        load_dashboard_data.clear()
        st.rerun()
    st.caption("Detection runs when data is refreshed.")

# ---------------------------------------------------------
# LOAD AND HANDLE ERRORS
# ---------------------------------------------------------

try:
    overview, traffic_df, incidents_df, sleeping_df = load_dashboard_data()
except Exception as exc:
    st.error("Dashboard could not load the detection results.")
    st.exception(exc)
    st.info(
        "Check that data/network.db, data/cells.csv, data/maintenance.csv "
        "and backend/detection.py are present."
    )
    st.stop()

# ---------------------------------------------------------
# HEADER
# ---------------------------------------------------------

st.markdown('<div class="eyebrow">NETWORK OPERATIONS / SHIFT REPORT</div>', unsafe_allow_html=True)
st.title("Night Shift Handover")
st.markdown(
    '<p class="subtext">Network health, incidents and performance at a glance.</p>',
    unsafe_allow_html=True,
)
st.markdown(
    f'<span class="status-pill">● DATA LOADED</span> '
    f'<span class="small-muted">Last refreshed: {datetime.now().strftime("%d %b %Y, %H:%M:%S")}</span>',
    unsafe_allow_html=True,
)

# ---------------------------------------------------------
# KPI CARDS
# ---------------------------------------------------------

def metric_card(label, value, note):
    st.markdown(
        f"""
        <div class="metric-card">
            <div class="metric-label">{label}</div>
            <div class="metric-value">{value}</div>
            <div class="metric-note">{note}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

st.markdown("## Network overview")
c1, c2, c3, c4 = st.columns(4)
with c1:
    metric_card(
        "TOTAL CELLS",
        f'{overview["total_cells"]:,}',
        f'{overview["cells_with_readings"]:,} cells reporting',
    )
with c2:
    metric_card(
        "TOTAL TRAFFIC",
        f'{overview["total_traffic_gb"]:,.3f}',
        "GB transferred · decimal units",
    )
with c3:
    metric_card(
        "TOTAL INCIDENTS",
        f'{overview["total_incidents"]:,}',
        f'{overview["unplanned_incidents"]:,} unplanned incidents',
    )
with c4:
    metric_card(
        "SLEEPING-CELL SUSPECTS",
        f'{overview["sleeping_cell_suspects"]:,}',
        "Require operator validation",
    )

# ---------------------------------------------------------
# PAGE: OVERVIEW
# ---------------------------------------------------------

if page == "Overview":
    st.markdown("## Network analytics")
    left, right = st.columns([1.65, 1])

    with left:
        st.markdown('<div class="panel">', unsafe_allow_html=True)
        st.subheader("Traffic trend")
        st.caption("Aggregated traffic in 30-minute intervals")
        if traffic_df.empty:
            st.info("No traffic data is available.")
        else:
            trend = traffic_df.copy()
            trend["bucket"] = trend["time"].dt.floor("30min")
            grouped = (
                trend.groupby("bucket", as_index=False)["traffic_gb"]
                .sum()
                .sort_values("bucket")
            )
            fig = px.area(
                grouped,
                x="bucket",
                y="traffic_gb",
                labels={"bucket": "Time (UTC)", "traffic_gb": "Traffic (GB)"},
            )
            fig.update_traces(
                line_color="#55a6ff",
                fillcolor="rgba(85,166,255,0.15)",
            )
            fig.update_layout(
                template="plotly_dark",
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
                margin=dict(l=10, r=10, t=10, b=10),
                height=320,
            )
            st.plotly_chart(fig, use_container_width=True)
        st.markdown("</div>", unsafe_allow_html=True)

    with right:
        st.markdown('<div class="panel">', unsafe_allow_html=True)
        st.subheader("Vendor PRB utilisation")
        st.caption("Average resource-block usage")
        prb = overview["prb_averages"]
        if prb:
            prb_df = pd.DataFrame(
                {"Vendor": list(prb.keys()), "Average PRB (%)": list(prb.values())}
            )
            fig = px.pie(
                prb_df,
                names="Vendor",
                values="Average PRB (%)",
                hole=0.68,
                color_discrete_sequence=["#55a6ff", "#a78bfa", "#f6a64b"],
            )
            fig.update_layout(
                template="plotly_dark",
                paper_bgcolor="rgba(0,0,0,0)",
                margin=dict(l=5, r=5, t=5, b=5),
                height=260,
                legend=dict(orientation="h", y=-0.1),
            )
            st.plotly_chart(fig, use_container_width=True)
            for vendor, value in prb.items():
                st.write(f"**{vendor}** — {value:.2f}%")
        else:
            st.info("No PRB values available.")
        st.markdown("</div>", unsafe_allow_html=True)

    st.markdown("## Incident snapshot")
    m1, m2, m3 = st.columns(3)
    m1.metric("All incidents", f'{overview["total_incidents"]:,}')
    m2.metric("Planned", f'{overview["planned_incidents"]:,}')
    m3.metric("Unplanned", f'{overview["unplanned_incidents"]:,}')

    st.markdown("## Latest incidents")
    if incidents_df.empty:
        st.info("No incidents detected.")
    else:
        display = incidents_df.copy()
        display["start"] = display["start"].dt.strftime("%Y-%m-%d %H:%M UTC")
        display["end"] = display["end"].dt.strftime("%Y-%m-%d %H:%M UTC")
        cols = [
            c for c in [
                "site_id", "cell_id", "cell_ids", "start", "end",
                "duration_minutes", "classification"
            ] if c in display.columns
        ]
        st.dataframe(
            display[cols].sort_values("start", ascending=False).head(10),
            use_container_width=True,
            hide_index=True,
        )

# ---------------------------------------------------------
# PAGE: INCIDENT MONITOR
# ---------------------------------------------------------

elif page == "Incident Monitor":
    st.subheader("Incident monitor")
    st.caption("Incidents detected from consecutive unavailable intervals.")

    if incidents_df.empty:
        st.success("No incidents detected.")
    else:
        f1, f2 = st.columns(2)
        with f1:
            classification_options = ["All"] + sorted(
                incidents_df["classification"].dropna().unique().tolist()
            )
            selected_class = st.selectbox("Classification", classification_options)
        with f2:
            sites = ["All"] + sorted(
                incidents_df["site_id"].dropna().astype(str).unique().tolist()
            )
            selected_site = st.selectbox("Site", sites)

        filtered = incidents_df.copy()
        if selected_class != "All":
            filtered = filtered[filtered["classification"] == selected_class]
        if selected_site != "All":
            filtered = filtered[filtered["site_id"].astype(str) == selected_site]

        st.metric("Matching incidents", len(filtered))
        chart_data = (
            filtered.groupby("classification")
            .size()
            .reset_index(name="Incidents")
        )
        if not chart_data.empty:
            fig = px.bar(
                chart_data,
                x="classification",
                y="Incidents",
                color="classification",
                color_discrete_map={"Planned": "#42d6a4", "Unplanned": "#f07178"},
            )
            fig.update_layout(
                template="plotly_dark",
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
                showlegend=False,
                height=260,
            )
            st.plotly_chart(fig, use_container_width=True)

        view = filtered.copy()
        view["start"] = view["start"].dt.strftime("%Y-%m-%d %H:%M UTC")
        view["end"] = view["end"].dt.strftime("%Y-%m-%d %H:%M UTC")
        st.dataframe(view, use_container_width=True, hide_index=True)

        csv_data = filtered.to_csv(index=False).encode("utf-8")
        st.download_button(
            "Download incident report CSV",
            csv_data,
            "incident_report.csv",
            "text/csv",
        )

# ---------------------------------------------------------
# PAGE: SLEEPING CELLS
# ---------------------------------------------------------

elif page == "Sleeping Cells":
    st.subheader("Sleeping-cell watchlist")
    st.caption(
        "Candidates are based on low recent traffic relative to historical "
        "median while availability remains high. These require human validation."
    )

    if sleeping_df.empty:
        st.success("No sleeping-cell candidates found.")
    else:
        st.metric("Candidates", len(sleeping_df))
        if "vendor" in sleeping_df.columns:
            vendor_filter = st.multiselect(
                "Filter vendors",
                sorted(sleeping_df["vendor"].dropna().unique().tolist()),
                default=sorted(sleeping_df["vendor"].dropna().unique().tolist()),
            )
            filtered_sleeping = sleeping_df[
                sleeping_df["vendor"].isin(vendor_filter)
            ]
        else:
            filtered_sleeping = sleeping_df

        if "traffic_ratio_percent" in filtered_sleeping.columns:
            fig = px.bar(
                filtered_sleeping.sort_values("traffic_ratio_percent"),
                x="cell_id",
                y="traffic_ratio_percent",
                color="vendor" if "vendor" in filtered_sleeping.columns else None,
                labels={"traffic_ratio_percent": "Recent traffic (% of baseline)"},
            )
            fig.update_layout(
                template="plotly_dark",
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
                height=300,
            )
            st.plotly_chart(fig, use_container_width=True)

        st.dataframe(filtered_sleeping, use_container_width=True, hide_index=True)
        st.download_button(
            "Download sleeping-cell report CSV",
            filtered_sleeping.to_csv(index=False).encode("utf-8"),
            "sleeping_cell_report.csv",
            "text/csv",
        )

# ---------------------------------------------------------
# PAGE: PERFORMANCE
# ---------------------------------------------------------

elif page == "Performance":
    st.subheader("Network performance")
    if traffic_df.empty:
        st.info("No traffic intervals available.")
    else:
        cell_options = sorted(traffic_df["cell_id"].dropna().unique().tolist())
        selected_cells = st.multiselect(
            "Select cells",
            cell_options,
            default=cell_options[: min(5, len(cell_options))],
        )

        selected_traffic = traffic_df[
            traffic_df["cell_id"].isin(selected_cells)
        ]

        if selected_traffic.empty:
            st.info("Select at least one cell to display its traffic.")
        else:
            fig = px.line(
                selected_traffic,
                x="time",
                y="traffic_gb",
                color="cell_id",
                labels={
                    "time": "Time (UTC)",
                    "traffic_gb": "Traffic (GB)",
                    "cell_id": "Cell",
                },
            )
            fig.update_layout(
                template="plotly_dark",
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
                height=420,
            )
            st.plotly_chart(fig, use_container_width=True)

    st.markdown("### Vendor PRB averages")
    prb = overview["prb_averages"]
    if prb:
        st.dataframe(
            pd.DataFrame(
                [{"Vendor": k, "Average PRB (%)": v} for k, v in prb.items()]
            ),
            use_container_width=True,
            hide_index=True,
        )

# ---------------------------------------------------------
# PAGE: HANDOVER SUMMARY
# ---------------------------------------------------------

elif page == "Handover Summary":
    st.subheader("Night shift handover summary")
    st.caption("A concise report generated from the current detection output.")

    summary = f"""# Night Shift Handover Summary

## Network overview
- Total cells: {overview['total_cells']}
- Cells with readings: {overview['cells_with_readings']}
- Traffic intervals: {overview['traffic_intervals']}
- Total traffic: {overview['total_traffic_gb']:.3f} GB (decimal GB)

## Incidents
- Total incidents: {overview['total_incidents']}
- Planned incidents: {overview['planned_incidents']}
- Unplanned incidents: {overview['unplanned_incidents']}

## Sleeping cells
- Sleeping-cell suspects: {overview['sleeping_cell_suspects']}

## Vendor PRB averages
""" + "\n".join(
        f"- {vendor}: {value:.2f}%"
        for vendor, value in overview["prb_averages"].items()
    )

    st.text_area("Generated report", summary, height=330)
    st.download_button(
        "Download handover report",
        summary.encode("utf-8"),
        "night_shift_handover.md",
        "text/markdown",
    )

st.divider()
st.caption(
    "NOC Night Shift Handover · Flask/SQLite detection engine · "
    "Traffic displayed using decimal GB (1 GB = 1,000,000,000 bytes)."
)
