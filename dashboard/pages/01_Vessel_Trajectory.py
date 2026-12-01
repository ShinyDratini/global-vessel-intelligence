"""
Global Vessel Intelligence System (GVIS)

Phase 3.7B
Interactive Vessel Trajectory Explorer
"""

from pathlib import Path

import pandas as pd
import numpy as np
import pydeck as pdk
import streamlit as st
import plotly.express as px
import plotly.graph_objects as go


# =====================================================
# 1. Page Configuration
# =====================================================

st.set_page_config(
    page_title="GVIS | Vessel Trajectories",
    page_icon="🚢",
    layout="wide"
)

PROJECT_ROOT = Path(__file__).resolve().parents[2]

LOCAL_DATA = PROJECT_ROOT / "data" / "processed"
DEMO_DATA = PROJECT_ROOT / "demo_data"

DEMO_MODE = not (
    LOCAL_DATA / "dashboard" / "latest.json"
).exists()

DATA_DIR = DEMO_DATA if DEMO_MODE else LOCAL_DATA

if DEMO_MODE:
    st.warning(
        "PUBLIC DEMONSTRATION | Synthetic vessel data. "
        "Not actual AIS observations or live maritime traffic."
    )

COLORS = {
    "Stationary": [245, 158, 11, 220],
    "Slow Moving": [20, 184, 166, 220],
    "Cruising": [56, 189, 248, 220],
    "High Speed": [129, 140, 248, 220],
    "Tracking Gap": [100, 116, 139, 150],
    "Discontinuous": [239, 68, 68, 150],
    "Uncertain": [192, 132, 252, 180],
    "Invalid": [220, 38, 38, 150]
}

USABLE_CLASSES = [
    "Stationary",
    "Slow Moving",
    "Cruising",
    "High Speed"
]


# =====================================================
# 2. Dashboard Styling
# =====================================================

st.markdown(
    """
    <style>

    [data-testid="stMetric"] {
        background-color: #172235;
        border: 1px solid #334155;
        padding: 18px;
        border-radius: 12px;
    }

    [data-testid="stMetricValue"] {
        color: #38BDF8;
    }

    .block-container {
        padding-top: 2rem;
    }

    </style>
    """,
    unsafe_allow_html=True
)


# =====================================================
# 3. Data Loading
# =====================================================

def find_latest_file(folder, pattern):

    files = sorted(folder.glob(pattern))

    if not files:

        raise FileNotFoundError(
            f"No files found: {folder / pattern}"
        )

    return files[-1]


@st.cache_data(ttl=60)
def read_csv(file_path, modified_time):

    return pd.read_csv(
        file_path,
        dtype={"mmsi": str}
    )


def load_dataset(folder, pattern):

    file_path = find_latest_file(
        DATA_DIR / folder,
        pattern
    )

    df = read_csv(
        str(file_path),
        file_path.stat().st_mtime_ns
    )

    return df, file_path


try:

    segments, segment_file = load_dataset(
        "voyages",
        "voyage_segments_*.csv"
    )

    profiles, profile_file = load_dataset(
        "movement_behaviour",
        "vessel_movement_profiles_*.csv"
    )

except Exception as exc:

    st.error(f"Unable to load datasets: {exc}")

    st.stop()


# =====================================================
# 4. Prepare Data
# =====================================================

segments["start_time_utc"] = pd.to_datetime(
    segments["start_time_utc"],
    utc=True,
    errors="coerce"
)

segments["end_time_utc"] = pd.to_datetime(
    segments["end_time_utc"],
    utc=True,
    errors="coerce"
)

coordinate_columns = [
    "start_latitude",
    "start_longitude",
    "end_latitude",
    "end_longitude"
]

for column in coordinate_columns:

    segments[column] = pd.to_numeric(
        segments[column],
        errors="coerce"
    )

segments = segments.dropna(
    subset=[
        "mmsi",
        "start_time_utc",
        "end_time_utc"
    ] + coordinate_columns
)

segments = segments[
    segments["start_latitude"].between(-90, 90)
    &
    segments["end_latitude"].between(-90, 90)
    &
    segments["start_longitude"].between(-180, 180)
    &
    segments["end_longitude"].between(-180, 180)
].copy()

profiles["ship_name"] = (
    profiles["ship_name"]
    .fillna("UNKNOWN")
)

profiles = profiles[
    profiles["mmsi"].isin(segments["mmsi"])
].copy()

profiles["vessel_label"] = (
    profiles["ship_name"]
    + " | "
    + profiles["mmsi"]
)

profiles = profiles.sort_values(
    "vessel_label"
).reset_index(drop=True)


# =====================================================
# 5. Page Header
# =====================================================

st.title("Vessel Trajectory Explorer")

st.caption(
    "Singapore Strait | Historical Vessel Tracking"
)

st.info(
    "Trajectories connect recorded AIS observations. "
    "They represent estimated displacement, "
    "not the vessel's exact travelled route."
)


# =====================================================
# 6. Sidebar Filters
# =====================================================

st.sidebar.title("Trajectory Filters")

qualified_only = st.sidebar.checkbox(
    "Qualified vessels only",
    value=True
)

available_profiles = profiles.copy()

if qualified_only:

    available_profiles = available_profiles[
        ~available_profiles[
            "behaviour_classification"
        ].isin([
            "Insufficient Evidence",
            "Low Tracking Reliability"
        ])
    ]

if available_profiles.empty:

    st.warning(
        "No vessels match the selected filters."
    )

    st.stop()


vessel_options = available_profiles[
    "vessel_label"
].tolist()

default_index = 0

for index, label in enumerate(vessel_options):

    if "477369900" in label:

        default_index = index
        break


selected_vessel = st.sidebar.selectbox(
    "Select vessel",
    options=vessel_options,
    index=default_index
)

show_gaps = st.sidebar.checkbox(
    "Show unreliable interval connections",
    value=False
)

show_points = st.sidebar.checkbox(
    "Show AIS observation points",
    value=True
)

show_endpoints = st.sidebar.checkbox(
    "Show start and end markers",
    value=True
)

if st.sidebar.button("Refresh data"):

    st.cache_data.clear()
    st.rerun()

st.sidebar.divider()

st.sidebar.caption(
    f"Trajectory snapshot: {segment_file.name}"
)

st.sidebar.caption(
    f"Profile snapshot: {profile_file.name}"
)


# =====================================================
# 7. Select Vessel Data
# =====================================================

profile = available_profiles[
    available_profiles["vessel_label"]
    == selected_vessel
].iloc[0]

selected_mmsi = profile["mmsi"]

vessel_segments = segments[
    segments["mmsi"] == selected_mmsi
].sort_values(
    "start_time_utc"
).copy()

if vessel_segments.empty:

    st.warning(
        "No trajectory data available."
    )

    st.stop()


# =====================================================
# 8. Vessel Information
# =====================================================

st.subheader(profile["ship_name"])

st.caption(
    f"MMSI: {selected_mmsi} | "
    f"{profile['behaviour_classification']}"
)

def format_metric(value, suffix="", decimals=2):

    if pd.isna(value):

        return "N/A"

    return f"{value:,.{decimals}f}{suffix}"


k1, k2, k3, k4 = st.columns(4)

k1.metric(
    "Moving Displacement",
    format_metric(
        profile["moving_displacement_nm"],
        " NM"
    )
)

k2.metric(
    "Average Moving Speed",
    format_metric(
        profile["average_moving_speed_knots"],
        " kn"
    )
)

k3.metric(
    "Usable Segments",
    f"{int(profile['usable_segments']):,}"
)

k4.metric(
    "Tracking Reliability",
    format_metric(
        profile["tracking_reliability_pct"],
        "%"
    )
)

st.divider()


# =====================================================
# 9. Prepare Map Segments
# =====================================================

if show_gaps:

    map_segments = vessel_segments.copy()

else:

    map_segments = vessel_segments[
        vessel_segments[
            "movement_classification"
        ].isin(USABLE_CLASSES)
    ].copy()

map_records = []

for _, row in map_segments.iterrows():

    classification = row[
        "movement_classification"
    ]

    map_records.append({

        "path": [
            [
                float(row["start_longitude"]),
                float(row["start_latitude"])
            ],
            [
                float(row["end_longitude"]),
                float(row["end_latitude"])
            ]
        ],

        "color": COLORS.get(
            classification,
            [148, 163, 184, 200]
        ),

        "movement": classification,

        "name": str(profile["ship_name"]),

        "mmsi": str(selected_mmsi),

        "speed": format_metric(
            row["implied_speed_knots"],
            " kn"
        ),

        "distance": format_metric(
            row["distance_nm"],
            " NM"
        ),

        "duration": format_metric(
            row["elapsed_minutes"],
            " min"
        ),

        "start_time": row[
            "start_time_utc"
        ].strftime("%Y-%m-%d %H:%M:%S UTC"),

        "end_time": row[
            "end_time_utc"
        ].strftime("%Y-%m-%d %H:%M:%S UTC")

    })


# =====================================================
# 10. Prepare Observation Points
# =====================================================

start_points = vessel_segments[[
    "start_longitude",
    "start_latitude",
    "start_time_utc"
]].rename(columns={
    "start_longitude": "longitude",
    "start_latitude": "latitude",
    "start_time_utc": "timestamp"
})

end_points = vessel_segments[[
    "end_longitude",
    "end_latitude",
    "end_time_utc"
]].rename(columns={
    "end_longitude": "longitude",
    "end_latitude": "latitude",
    "end_time_utc": "timestamp"
})

points = pd.concat(
    [start_points, end_points],
    ignore_index=True
)

points = points.drop_duplicates(
    subset=[
        "longitude",
        "latitude",
        "timestamp"
    ]
).sort_values(
    "timestamp"
).reset_index(drop=True)

point_records = []

for _, row in points.iterrows():

    point_records.append({

        "longitude": float(row["longitude"]),

        "latitude": float(row["latitude"]),

        "name": str(profile["ship_name"]),

        "mmsi": str(selected_mmsi),

        "movement": "AIS observation",

        "speed": "N/A",

        "distance": "N/A",

        "duration": "N/A",

        "start_time": row[
            "timestamp"
        ].strftime("%Y-%m-%d %H:%M:%S UTC"),

        "end_time": "N/A"

    })


# =====================================================
# 11. Prepare Start and End Markers
# =====================================================

endpoint_records = []

if len(point_records) > 0:

    start_marker = point_records[0].copy()

    start_marker["movement"] = (
        "First recorded observation"
    )

    start_marker["color"] = [
        34, 197, 94, 255
    ]

    end_marker = point_records[-1].copy()

    end_marker["movement"] = (
        "Last recorded observation"
    )

    end_marker["color"] = [
        239, 68, 68, 255
    ]

    endpoint_records = [
        start_marker,
        end_marker
    ]


# =====================================================
# 12. Create Map Layers
# =====================================================

layers = []

if map_records:

    trajectory_layer = pdk.Layer(
        "PathLayer",
        data=map_records,
        get_path="path",
        get_color="color",
        get_width=4,
        width_min_pixels=2,
        width_max_pixels=6,
        pickable=True,
        auto_highlight=True
    )

    layers.append(trajectory_layer)


if show_points and point_records:

    point_layer = pdk.Layer(
        "ScatterplotLayer",
        data=point_records,
        get_position=["longitude", "latitude"],
        get_fill_color=[226, 232, 240, 200],
        get_radius=20,
        radius_min_pixels=3,
        radius_max_pixels=5,
        pickable=True
    )

    layers.append(point_layer)


if show_endpoints and endpoint_records:

    endpoint_layer = pdk.Layer(
        "ScatterplotLayer",
        data=endpoint_records,
        get_position=["longitude", "latitude"],
        get_fill_color="color",
        get_radius=40,
        radius_min_pixels=6,
        radius_max_pixels=9,
        stroked=True,
        get_line_color=[255, 255, 255, 255],
        line_width_min_pixels=1,
        pickable=True
    )

    layers.append(endpoint_layer)

# =====================================================
# 13. Calculate Map View
# =====================================================

center_latitude = float(
    points["latitude"].mean()
)

center_longitude = float(
    points["longitude"].mean()
)

latitude_range = (
    points["latitude"].max()
    - points["latitude"].min()
)

longitude_range = (
    points["longitude"].max()
    - points["longitude"].min()
)

coordinate_range = max(
    latitude_range,
    longitude_range
)

if coordinate_range < 0.005:

    zoom = 14

elif coordinate_range < 0.05:

    zoom = 12

elif coordinate_range < 0.2:

    zoom = 10

else:

    zoom = 9


view_state = pdk.ViewState(
    latitude=center_latitude,
    longitude=center_longitude,
    zoom=zoom,
    pitch=0,
    bearing=0
)


# =====================================================
# 14. Interactive Map
# =====================================================

st.subheader("Historical Vessel Trajectory")

if map_segments.empty:

    st.warning(
        "No usable movement segments are available. "
        "Enable unreliable interval connections "
        "to inspect tracking gaps."
    )

if show_gaps:

    st.warning(
        "Unreliable connections are straight lines "
        "between observations, not verified routes."
    )


tooltip = {

    "text": (
        "{name}\n"
        "MMSI: {mmsi}\n"
        "Activity: {movement}\n"
        "Implied speed: {speed}\n"
        "Displacement: {distance}\n"
        "Interval: {duration}\n"
        "From: {start_time}\n"
        "To: {end_time}"
    ),

    "style": {

        "backgroundColor": "#172235",

        "color": "#F1F5F9",

        "fontSize": "13px"

    }

}


deck = pdk.Deck(

    layers=layers,

    initial_view_state=view_state,

    map_provider="carto",

    map_style="dark",

    tooltip=tooltip

)

st.pydeck_chart(
    deck,
    use_container_width=True,
    height=600
)


# =====================================================
# 15. Map Legend
# =====================================================

st.markdown(
    """
    **Map legend**

    🟠 Stationary &nbsp;
    🔵 Cruising &nbsp;
    🟢 Slow moving &nbsp;
    🟣 High speed

    ⚪ AIS observation &nbsp;
    🟢 First observation &nbsp;
    🔴 Last observation
    """
)

if show_gaps:

    st.caption(
        "Grey: tracking gap | "
        "Red: discontinuous interval | "
        "Purple: uncertain movement"
    )


# =====================================================
# 16. Observation Summary
# =====================================================

st.divider()

st.subheader("Observation Summary")

s1, s2, s3, s4 = st.columns(4)

s1.metric(
    "AIS Observations",
    f"{len(points):,}"
)

s2.metric(
    "Total Segments",
    f"{len(vessel_segments):,}"
)

s3.metric(
    "Usable Hours",
    format_metric(
        profile["usable_hours"],
        " h"
    )
)

s4.metric(
    "Temporal Coverage",
    format_metric(
        profile["temporal_coverage_pct"],
        "%"
    )
)

st.write(
    "**First observation:**",
    points["timestamp"].min()
    .strftime("%Y-%m-%d %H:%M:%S UTC")
)

st.write(
    "**Last observation:**",
    points["timestamp"].max()
    .strftime("%Y-%m-%d %H:%M:%S UTC")
)

# =====================================================
# 16B. Interactive Movement Analytics
# =====================================================

st.divider()

st.header("Vessel Movement Analytics")

st.caption(
    "Speed, movement activity, displacement "
    "and tracking quality over time."
)

chart_data = vessel_segments.copy()

chart_data = chart_data.sort_values(
    "start_time_utc"
).reset_index(drop=True)

chart_data["segment_number"] = (
    chart_data.index + 1
)

chart_data["midpoint_utc"] = (
    chart_data["start_time_utc"]
    +
    (
        chart_data["end_time_utc"]
        - chart_data["start_time_utc"]
    ) / 2
)

chart_data["is_usable"] = (
    chart_data["movement_classification"]
    .isin(USABLE_CLASSES)
)

CHART_COLORS = {
    "Stationary": "#F59E0B",
    "Slow Moving": "#14B8A6",
    "Cruising": "#38BDF8",
    "High Speed": "#818CF8",
    "Tracking Gap": "#64748B",
    "Discontinuous": "#EF4444",
    "Uncertain": "#C084FC",
    "Invalid": "#DC2626"
}


def style_analytics_chart(fig, height=380):

    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="#0E1117",
        plot_bgcolor="#0E1117",
        height=height,
        margin=dict(
            l=15,
            r=15,
            t=30,
            b=15
        ),
        legend_title_text="",
        hovermode="closest",
        font=dict(size=13)
    )

    return fig


# =====================================================
# Chart 1. Vessel Speed Analysis
# =====================================================

st.subheader("Vessel Speed Analysis")

speed_data = chart_data[
    chart_data["is_usable"]
].copy()

if not speed_data.empty:

    fig = go.Figure()

    fig.add_trace(
        go.Scatter(
            x=speed_data["midpoint_utc"],
            y=speed_data["average_reported_speed"],
            mode="markers",
            name="Average reported speed",
            marker=dict(
                color="#38BDF8",
                size=9
            )
        )
    )

    fig.add_trace(
        go.Scatter(
            x=speed_data["midpoint_utc"],
            y=speed_data["implied_speed_knots"],
            mode="markers",
            name="Calculated speed",
            marker=dict(
                color="#F59E0B",
                size=9,
                symbol="diamond"
            )
        )
    )

    fig.update_layout(
        xaxis_title="Observation Time (UTC)",
        yaxis_title="Speed (knots)"
    )

    fig.update_yaxes(rangemode="tozero")

    st.plotly_chart(
        style_analytics_chart(fig),
        use_container_width=True
    )

    st.caption(
        "Reported speed is the average of "
        "the endpoint AIS speed readings. "
        "Calculated speed is displacement "
        "divided by elapsed time. "
        "Markers avoid implying continuous "
        "speed measurements between observations."
    )

else:

    st.info("No usable speed observations.")


# =====================================================
# Chart 2. Movement Activity Timeline
# =====================================================

st.subheader("Movement Activity Timeline")

timeline_data = chart_data.copy()

timeline_data["Vessel"] = (
    str(profile["ship_name"])
)

fig = px.timeline(
    timeline_data,
    x_start="start_time_utc",
    x_end="end_time_utc",
    y="Vessel",
    color="movement_classification",
    color_discrete_map=CHART_COLORS,
    hover_data=[
        "segment_number",
        "elapsed_minutes",
        "distance_nm",
        "implied_speed_knots"
    ]
)

fig.update_layout(
    xaxis_title="Observation Time (UTC)",
    yaxis_title=""
)

st.plotly_chart(
    style_analytics_chart(fig, height=280),
    use_container_width=True
)

st.caption(
    "Grey and red intervals indicate tracking "
    "gaps or discontinuous observations, "
    "not confirmed vessel activity."
)


# =====================================================
# Chart 3. Cumulative Observed Displacement
# =====================================================

left, right = st.columns(2)

with left:

    st.subheader(
        "Cumulative Observed Displacement"
    )

    chart_data["usable_distance_nm"] = (
        chart_data["distance_nm"]
        .where(chart_data["is_usable"], 0)
        .fillna(0)
    )

    chart_data["cumulative_distance_nm"] = (
        chart_data["usable_distance_nm"]
        .cumsum()
    )

    fig = px.line(
        chart_data,
        x="end_time_utc",
        y="cumulative_distance_nm",
        markers=True,
        line_shape="hv",
        color_discrete_sequence=["#38BDF8"],
        labels={
            "end_time_utc":
                "Observation Time (UTC)",
            "cumulative_distance_nm":
                "Cumulative Displacement (NM)"
        },
        hover_data=[
            "movement_classification",
            "usable_distance_nm"
        ]
    )

    fig.update_traces(
        fill="tozeroy",
        fillcolor="rgba(56,189,248,0.12)",
        line=dict(width=3)
    )

    st.plotly_chart(
        style_analytics_chart(fig),
        use_container_width=True
    )

    st.caption(
        "Accumulated displacement from usable "
        "segments only. Flat periods do not "
        "necessarily mean the vessel stopped."
    )


# =====================================================
# Chart 4. Trajectory Quality Analysis
# =====================================================

with right:

    st.subheader("Trajectory Quality Analysis")

    fig = px.bar(
        chart_data,
        x="segment_number",
        y="trajectory_quality_score",
        color="movement_classification",
        color_discrete_map=CHART_COLORS,
        labels={
            "segment_number":
                "Trajectory Segment",
            "trajectory_quality_score":
                "Quality Score"
        },
        hover_data=[
            "start_time_utc",
            "end_time_utc",
            "elapsed_minutes"
        ]
    )

    fig.add_hline(
        y=75,
        line_dash="dash",
        line_color="#94A3B8",
        annotation_text="Quality threshold"
    )

    fig.update_yaxes(
        range=[0, 105]
    )

    fig.update_xaxes(
        dtick=1
    )

    st.plotly_chart(
        style_analytics_chart(fig),
        use_container_width=True
    )

    st.caption(
        "Quality scores reflect observation "
        "continuity, speed plausibility and "
        "movement consistency. A score of 75 "
        "alone does not guarantee usability."
    )

# =====================================================
# 17. Historical Segment Explorer
# =====================================================

st.divider()

st.subheader("Historical Trajectory Records")

display_columns = [
    "start_time_utc",
    "end_time_utc",
    "movement_classification",
    "elapsed_minutes",
    "distance_nm",
    "implied_speed_knots",
    "trajectory_quality_score"
]

display_data = vessel_segments[
    display_columns
].copy()

st.dataframe(
    display_data.round(2),
    use_container_width=True,
    hide_index=True,
    height=350
)

st.download_button(

    label="Download Vessel Trajectory",

    data=display_data.to_csv(
        index=False
    ).encode("utf-8"),

    file_name=(
        f"gvis_trajectory_{selected_mmsi}.csv"
    ),

    mime="text/csv"

)


# =====================================================
# 18. Footer
# =====================================================

st.divider()

st.caption(
    "GVIS | Vessel Trajectory Intelligence "
    "| Historical AIS Observations"
)