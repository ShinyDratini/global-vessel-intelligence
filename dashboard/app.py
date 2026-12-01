"""
Global Vessel Intelligence System (GVIS)

Interactive Maritime Intelligence Dashboard
Phase 3.7A
"""

from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st


# =====================================================
# 1. Dashboard Configuration
# =====================================================

st.set_page_config(
    page_title="GVIS Maritime Intelligence",
    page_icon="🚢",
    layout="wide",
    initial_sidebar_state="expanded"
)

PROJECT_ROOT = Path(__file__).resolve().parents[1]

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

CHART_TEMPLATE = "plotly_dark"

COLORS = {
    "Moving": "#38BDF8",
    "Stationary": "#F59E0B",
    "Tracking Gap": "#64748B",
    "Discontinuous": "#EF4444",
    "Uncertain": "#C084FC",
    "Invalid": "#DC2626",
    "Cruising": "#38BDF8",
    "Slow Moving": "#14B8A6",
    "High Speed": "#818CF8"
}


# =====================================================
# 2. Data Loading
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

    profiles, profile_file = load_dataset(
        "movement_behaviour",
        "vessel_movement_profiles_*.csv"
    )

    segments, segment_file = load_dataset(
        "voyages",
        "voyage_segments_*.csv"
    )

    episode_file = segment_file.with_name(
        segment_file.name.replace(
            "voyage_segments_",
            "voyage_episodes_",
            1
        )
    )

    episodes = read_csv(
        str(episode_file),
        episode_file.stat().st_mtime_ns
    )

except Exception as exc:

    st.error(f"Unable to load GVIS data: {exc}")

    st.stop()


# =====================================================
# 3. Dashboard Styling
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
# 4. Sidebar
# =====================================================

st.sidebar.title("🚢 GVIS")

st.sidebar.caption(
    "Global Vessel Intelligence System"
)

st.sidebar.divider()

st.sidebar.subheader("Dashboard Filters")

classification_options = sorted(
    profiles["behaviour_classification"]
    .dropna()
    .unique()
    .tolist()
)

selected_classifications = st.sidebar.multiselect(
    "Behaviour classification",
    options=classification_options,
    default=classification_options
)

minimum_reliability = st.sidebar.slider(
    "Minimum tracking reliability (%)",
    min_value=0,
    max_value=100,
    value=0
)

qualified_only = st.sidebar.checkbox(
    "Qualified vessels only",
    value=False
)

if st.sidebar.button(
    "Refresh data",
    use_container_width=True
):

    st.cache_data.clear()

    st.rerun()

st.sidebar.divider()

st.sidebar.caption("Data source: Processed AIS analytics")

st.sidebar.caption(
    f"Profile snapshot: {profile_file.name}"
)


# =====================================================
# 5. Apply Filters
# =====================================================

filtered_profiles = profiles[
    profiles["behaviour_classification"].isin(
        selected_classifications
    )
    &
    (
        profiles["tracking_reliability_pct"]
        >= minimum_reliability
    )
].copy()

if qualified_only:

    filtered_profiles = filtered_profiles[
        ~filtered_profiles[
            "behaviour_classification"
        ].isin([
            "Insufficient Evidence",
            "Low Tracking Reliability"
        ])
    ]

selected_mmsi = set(
    filtered_profiles["mmsi"]
)

filtered_segments = segments[
    segments["mmsi"].isin(selected_mmsi)
].copy()

filtered_episodes = episodes[
    episodes["mmsi"].isin(selected_mmsi)
].copy()


# =====================================================
# 6. Helper Functions
# =====================================================

def percentage(numerator, denominator):

    if denominator <= 0:
        return 0.0

    return numerator / denominator * 100


def style_chart(fig):

    fig.update_layout(
        template=CHART_TEMPLATE,
        paper_bgcolor="#0E1117",
        plot_bgcolor="#0E1117",
        margin=dict(
            l=15,
            r=15,
            t=40,
            b=15
        ),
        font=dict(size=13),
        legend_title_text=""
    )

    return fig


# =====================================================
# 7. Dashboard Header
# =====================================================

st.title("GVIS Maritime Intelligence")

st.caption(
    "Singapore Strait | Vessel Movement "
    "and Trajectory Analytics"
)

st.info(
    "Historical AIS observations. "
    "Movement statistics are based on "
    "available tracking intervals, "
    "not continuous vessel operating time."
)

if filtered_profiles.empty:

    st.warning(
        "No vessels match the selected filters."
    )

    st.stop()


# =====================================================
# 8. KPI Calculations
# =====================================================

total_vessels = len(filtered_profiles)

total_segments = len(filtered_segments)

total_episodes = len(filtered_episodes)

qualified_profiles = filtered_profiles[
    ~filtered_profiles[
        "behaviour_classification"
    ].isin([
        "Insufficient Evidence",
        "Low Tracking Reliability"
    ])
]

usable_segments = (
    filtered_profiles["usable_segments"].sum()
)

usable_hours = (
    filtered_profiles["usable_hours"].sum()
)

moving_hours = (
    filtered_profiles["moving_hours"].sum()
)

stationary_hours = (
    filtered_profiles["stationary_hours"].sum()
)

total_hours = (
    filtered_profiles["total_interval_hours"].sum()
)

tracking_reliability = percentage(
    usable_segments,
    total_segments
)

temporal_coverage = percentage(
    usable_hours,
    total_hours
)

stationary_ratio = percentage(
    stationary_hours,
    usable_hours
)


# =====================================================
# 9. KPI Cards
# =====================================================

k1, k2, k3, k4 = st.columns(4)

k1.metric(
    "Vessel Profiles",
    f"{total_vessels:,}"
)

k2.metric(
    "Trajectory Segments",
    f"{total_segments:,}"
)

k3.metric(
    "Movement Episodes",
    f"{total_episodes:,}"
)

k4.metric(
    "Qualified Vessels",
    f"{len(qualified_profiles):,}"
)

st.divider()


# =====================================================
# 10. Movement Classification
# =====================================================

left, right = st.columns([1.4, 1])

with left:

    st.subheader("Movement Classification")

    movement_counts = (
        filtered_segments[
            "movement_classification"
        ]
        .value_counts()
        .rename_axis("Movement")
        .reset_index(name="Segments")
    )

    fig = px.bar(
        movement_counts,
        x="Segments",
        y="Movement",
        orientation="h",
        color="Movement",
        color_discrete_map=COLORS,
        text="Segments"
    )

    fig.update_traces(
        textposition="outside"
    )

    fig.update_layout(
        showlegend=False,
        yaxis={
            "categoryorder": "total ascending"
        },
        height=400
    )

    st.plotly_chart(
        style_chart(fig),
        use_container_width=True
    )


# =====================================================
# 11. Observed Vessel Activity
# =====================================================

with right:

    st.subheader("Observed Vessel Activity")

    activity = pd.DataFrame({
        "Activity": [
            "Moving",
            "Stationary"
        ],
        "Hours": [
            moving_hours,
            stationary_hours
        ]
    })

    if usable_hours > 0:

        fig = px.pie(
            activity,
            names="Activity",
            values="Hours",
            hole=0.68,
            color="Activity",
            color_discrete_map=COLORS
        )

        fig.add_annotation(
            text=f"{stationary_ratio:.1f}%",
            x=0.5,
            y=0.5,
            font_size=25,
            showarrow=False
        )

        fig.update_layout(height=400)

        st.plotly_chart(
            style_chart(fig),
            use_container_width=True
        )

        st.caption(
            "Stationary share of usable "
            "observed vessel-hours."
        )

    else:

        st.info("No usable activity intervals.")


# =====================================================
# 12. Behaviour Classification
# =====================================================

left, right = st.columns(2)

with left:

    st.subheader("Vessel Behaviour Profiles")

    behaviour_counts = (
        filtered_profiles[
            "behaviour_classification"
        ]
        .value_counts()
        .rename_axis("Behaviour")
        .reset_index(name="Vessels")
    )

    fig = px.bar(
        behaviour_counts,
        x="Vessels",
        y="Behaviour",
        orientation="h",
        color="Behaviour",
        text="Vessels"
    )

    fig.update_layout(
        showlegend=False,
        height=400,
        yaxis={
            "categoryorder": "total ascending"
        }
    )

    st.plotly_chart(
        style_chart(fig),
        use_container_width=True
    )


# =====================================================
# 13. Trajectory Quality Distribution
# =====================================================

with right:

    st.subheader("Trajectory Quality Distribution")

    fig = px.histogram(
        filtered_segments,
        x="trajectory_quality_score",
        nbins=20,
        color_discrete_sequence=["#38BDF8"],
        labels={
            "trajectory_quality_score":
            "Trajectory Quality Score"
        }
    )

    fig.update_layout(
        height=400,
        yaxis_title="Segments"
    )

    st.plotly_chart(
        style_chart(fig),
        use_container_width=True
    )


# =====================================================
# 14. Vessel Rankings
# =====================================================

left, right = st.columns(2)

with left:

    st.subheader("Top Moving Vessels")

    top_moving = qualified_profiles[
        qualified_profiles[
            "moving_displacement_nm"
        ] > 0
    ].nlargest(
        10,
        "moving_displacement_nm"
    ).copy()

    top_moving["Vessel"] = (
        top_moving["ship_name"].fillna("UNKNOWN")
        + " ("
        + top_moving["mmsi"]
        + ")"
    )

    fig = px.bar(
        top_moving,
        x="moving_displacement_nm",
        y="Vessel",
        orientation="h",
        color_discrete_sequence=["#38BDF8"],
        labels={
            "moving_displacement_nm":
            "Observed Displacement (NM)"
        },
        hover_data=[
            "average_moving_speed_knots",
            "tracking_reliability_pct",
            "usable_segments"
        ]
    )

    fig.update_layout(
        height=450,
        yaxis={
            "categoryorder": "total ascending"
        }
    )

    st.plotly_chart(
        style_chart(fig),
        use_container_width=True
    )


with right:

    st.subheader("Top Stationary Vessels")

    top_stationary = qualified_profiles[
        qualified_profiles[
            "stationary_hours"
        ] > 0
    ].nlargest(
        10,
        "stationary_hours"
    ).copy()

    top_stationary["Vessel"] = (
        top_stationary["ship_name"].fillna("UNKNOWN")
        + " ("
        + top_stationary["mmsi"]
        + ")"
    )

    fig = px.bar(
        top_stationary,
        x="stationary_hours",
        y="Vessel",
        orientation="h",
        color_discrete_sequence=["#F59E0B"],
        labels={
            "stationary_hours":
            "Observed Stationary Hours"
        },
        hover_data=[
            "stationary_ratio_pct",
            "tracking_reliability_pct"
        ]
    )

    fig.update_layout(
        height=450,
        yaxis={
            "categoryorder": "total ascending"
        }
    )

    st.plotly_chart(
        style_chart(fig),
        use_container_width=True
    )


# =====================================================
# 15. Data Quality Monitoring
# =====================================================

st.divider()

st.subheader("Data Quality Monitoring")

q1, q2, q3 = st.columns(3)

q1.metric(
    "Segment Usability",
    f"{tracking_reliability:.2f}%"
)

q2.metric(
    "Temporal Coverage",
    f"{temporal_coverage:.2f}%"
)

q3.metric(
    "Qualified Profiles",
    f"{percentage(len(qualified_profiles), total_vessels):.2f}%"
)

st.caption(
    "Temporal coverage measures usable "
    "interval duration divided by total "
    "observed interval duration."
)


# =====================================================
# 16. Vessel Intelligence Explorer
# =====================================================

st.divider()

st.subheader("Vessel Intelligence Explorer")

search = st.text_input(
    "Search by vessel name or MMSI",
    placeholder="Example: SITC CEBU"
)

explorer = filtered_profiles.copy()

if search:

    explorer = explorer[
        explorer["ship_name"]
        .fillna("")
        .str.contains(
            search,
            case=False,
            regex=False
        )
        |
        explorer["mmsi"]
        .str.contains(
            search,
            regex=False
        )
    ]

display_columns = [
    "mmsi",
    "ship_name",
    "behaviour_classification",
    "total_segments",
    "usable_segments",
    "tracking_reliability_pct",
    "temporal_coverage_pct",
    "stationary_ratio_pct",
    "moving_displacement_nm",
    "average_moving_speed_knots",
    "average_trajectory_quality"
]

display_data = explorer[
    display_columns
].round(2)

st.dataframe(
    display_data,
    use_container_width=True,
    hide_index=True,
    height=400
)

st.download_button(
    label="Download Filtered Vessel Profiles",
    data=display_data.to_csv(
        index=False
    ).encode("utf-8"),
    file_name="gvis_vessel_intelligence.csv",
    mime="text/csv"
)


# =====================================================
# 17. Footer
# =====================================================

st.divider()

st.caption(
    "GVIS | Global Vessel Intelligence System "
    "| Python • Plotly • Streamlit • AIS"
)