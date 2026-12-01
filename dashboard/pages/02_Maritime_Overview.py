"""
Global Vessel Intelligence System (GVIS)

Phase 3.8C
Maritime Overview Dashboard
"""

import json
from pathlib import Path

import pandas as pd
import plotly.express as px
import pydeck as pdk
import streamlit as st


# =====================================================
# 1. Configuration
# =====================================================

st.set_page_config(
    page_title="GVIS | Maritime Overview",
    page_icon="🌏",
    layout="wide"
)

PROJECT_ROOT = Path(__file__).resolve().parents[2]

LOCAL_DATA = PROJECT_ROOT / "data" / "processed"
DEMO_DATA = PROJECT_ROOT / "demo_data"

DEMO_MODE = not (
    LOCAL_DATA / "dashboard" / "latest.json"
).exists()

DATA_DIR = (
    DEMO_DATA if DEMO_MODE else LOCAL_DATA
) / "dashboard"

if DEMO_MODE:
    st.warning(
        "PUBLIC DEMONSTRATION | Synthetic vessel data. "
        "Not actual AIS observations or live maritime traffic."
    )

CATEGORY_COLORS = {
    "Cargo": "#38BDF8",
    "Tanker": "#EF4444",
    "Passenger": "#A78BFA",
    "Tug": "#F59E0B",
    "Fishing": "#22C55E",
    "High Speed": "#EC4899",
    "Pilot": "#14B8A6",
    "Pleasure": "#818CF8",
    "Other": "#94A3B8",
    "Unknown": "#64748B"
}

MOVEMENT_COLORS = {
    "Stationary": "#F59E0B",
    "Slow Moving": "#14B8A6",
    "Cruising": "#38BDF8",
    "High Speed": "#818CF8",
    "Unknown": "#64748B"
}

FRESHNESS_COLORS = {
    "Within 1 hour": "#22C55E",
    "1-6 hours": "#38BDF8",
    "6-24 hours": "#F59E0B",
    "Over 24 hours": "#64748B",
    "Unknown": "#94A3B8"
}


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
# 3. Load Latest Snapshot
# =====================================================

@st.cache_data(ttl=60)
def read_csv(file_path, modified_time):

    return pd.read_csv(
        file_path,
        dtype={"mmsi": str}
    )


def load_snapshot():

    with open(
        DATA_DIR / "latest.json",
        encoding="utf-8"
    ) as file:

        metadata = json.load(file)

    snapshot_dir = (
        DATA_DIR / metadata["snapshot_id"]
    )

    datasets = {}

    for name in [
        "vessel_profiles",
        "latest_vessel_positions",
        "database_summary"
    ]:

        path = snapshot_dir / f"{name}.csv"

        datasets[name] = read_csv(
            str(path),
            path.stat().st_mtime_ns
        )

    return metadata, datasets


try:

    metadata, datasets = load_snapshot()

    profiles = datasets["vessel_profiles"]

    positions = datasets[
        "latest_vessel_positions"
    ]

    summary = datasets[
        "database_summary"
    ].iloc[0]

    snapshot_time = pd.to_datetime(
        metadata["generated_at_utc"],
        utc=True
    )

except Exception as exc:

    st.error(f"Unable to load snapshot: {exc}")

    st.info(
        "Run the dashboard exporter before "
        "opening this page."
    )

    st.stop()


# =====================================================
# 4. Prepare Vessel Data
# =====================================================

profile_columns = [
    "mmsi",
    "ship_name",
    "vessel_category",
    "vessel_description",
    "is_commercial_cargo",
    "destination",
    "vessel_length_m",
    "vessel_beam_m",
    "draught_m"
]

fleet = positions.merge(
    profiles[profile_columns],
    on="mmsi",
    how="left",
    validate="one_to_one"
)

fleet["received_at_utc"] = pd.to_datetime(
    fleet["received_at_utc"],
    utc=True,
    errors="coerce"
)

for column in [
    "latitude",
    "longitude",
    "speed_over_ground",
    "course_over_ground",
    "true_heading"
]:

    fleet[column] = pd.to_numeric(
        fleet[column],
        errors="coerce"
    )

fleet = fleet[
    fleet["latitude"].between(-90, 90)
    &
    fleet["longitude"].between(-180, 180)
].copy()

for column in [
    "ship_name",
    "vessel_category",
    "movement_status",
    "destination"
]:

    fleet[column] = (
        fleet[column]
        .fillna("Unknown")
        .astype(str)
    )

fleet["age_hours"] = (
    snapshot_time - fleet["received_at_utc"]
).dt.total_seconds() / 3600


def classify_freshness(hours):

    if pd.isna(hours) or hours < 0:
        return "Unknown"

    if hours <= 1:
        return "Within 1 hour"

    if hours <= 6:
        return "1-6 hours"

    if hours <= 24:
        return "6-24 hours"

    return "Over 24 hours"


fleet["freshness"] = (
    fleet["age_hours"]
    .apply(classify_freshness)
)


# =====================================================
# 5. Vessel Category Colours
# =====================================================

def category_color(category):

    category = str(category).lower()

    for name, color in CATEGORY_COLORS.items():

        if name.lower() in category:

            return color

    return CATEGORY_COLORS["Other"]


def hex_to_rgba(color):

    color = color.lstrip("#")

    return [
        int(color[0:2], 16),
        int(color[2:4], 16),
        int(color[4:6], 16),
        220
    ]


# =====================================================
# 6. Sidebar Filters
# =====================================================

st.sidebar.title("Maritime Filters")

category_options = sorted(
    fleet["vessel_category"].unique()
)

selected_categories = st.sidebar.multiselect(
    "Vessel categories",
    options=category_options,
    default=category_options
)

movement_options = sorted(
    fleet["movement_status"].unique()
)

selected_movements = st.sidebar.multiselect(
    "Movement status",
    options=movement_options,
    default=movement_options
)

freshness_options = [
    "Within 1 hour",
    "1-6 hours",
    "6-24 hours",
    "Over 24 hours",
    "Unknown"
]

selected_freshness = st.sidebar.multiselect(
    "Observation freshness",
    options=freshness_options,
    default=freshness_options
)

commercial_only = st.sidebar.checkbox(
    "Commercial vessels only",
    value=False
)

search = st.sidebar.text_input(
    "Search vessel name or MMSI"
)

color_by = st.sidebar.radio(
    "Map colour by",
    [
        "Vessel category",
        "Movement status",
        "Observation freshness"
    ]
)

if st.sidebar.button(
    "Refresh snapshot",
    use_container_width=True
):

    st.cache_data.clear()

    st.rerun()

st.sidebar.divider()

st.sidebar.caption(
    f"Snapshot: {metadata['snapshot_id']}"
)


# =====================================================
# 7. Apply Filters
# =====================================================

filtered = fleet[
    fleet["vessel_category"].isin(
        selected_categories
    )
    &
    fleet["movement_status"].isin(
        selected_movements
    )
    &
    fleet["freshness"].isin(
        selected_freshness
    )
].copy()

if commercial_only:

    filtered = filtered[
        filtered["is_commercial_cargo"] == 1
    ]

if search:

    filtered = filtered[
        filtered["ship_name"].str.contains(
            search,
            case=False,
            regex=False
        )
        |
        filtered["mmsi"].str.contains(
            search,
            regex=False
        )
    ]


# =====================================================
# 8. Dashboard Header
# =====================================================

st.title("GVIS Maritime Overview")

st.caption(
    "Singapore Strait | Maritime Traffic Intelligence"
)

snapshot_sgt = snapshot_time.tz_convert(
    "Asia/Singapore"
)

st.info(
    "Snapshot generated: "
    + snapshot_sgt.strftime(
        "%d %B %Y, %H:%M SGT"
    )
    + " | "
    + (
        "Synthetic demonstration data, "
        if DEMO_MODE
        else "Historical AIS observations, "
    )
    + "not live vessel positions."
)


# =====================================================
# 9. KPI Cards
# =====================================================

k1, k2, k3, k4 = st.columns(4)

k1.metric(
    "Registered Vessels",
    f"{int(summary['total_vessels']):,}"
)

k2.metric(
    "Historical Positions",
    f"{int(summary['total_positions']):,}"
)

k3.metric(
    "Vessels with Positions",
    f"{len(fleet):,}"
)

k4.metric(
    "Recently Observed",
    f"{(fleet['freshness'] == 'Within 1 hour').sum():,}"
)

k5, k6, k7, k8 = st.columns(4)

k5.metric(
    "Commercial Profiles",
    f"{(profiles['is_commercial_cargo'] == 1).sum():,}"
)

k6.metric(
    "Static Records",
    f"{int(summary['total_static_records']):,}"
)

k7.metric(
    "Displayed Vessels",
    f"{len(filtered):,}"
)

k8.metric(
    "Position Availability",
    f"{len(fleet) / max(len(profiles), 1) * 100:.1f}%"
)

st.caption(
    "Fleet-wide KPIs describe the exported "
    "snapshot. Displayed vessels reflects "
    "your selected filters."
)

st.divider()

if filtered.empty:

    st.warning(
        "No vessels match the selected filters."
    )

    st.stop()


# =====================================================
# 10. Map Colour Configuration
# =====================================================

if color_by == "Vessel category":

    filtered["map_color"] = (
        filtered["vessel_category"]
        .apply(category_color)
    )

    legend_column = "vessel_category"

elif color_by == "Movement status":

    filtered["map_color"] = (
        filtered["movement_status"]
        .map(MOVEMENT_COLORS)
        .fillna("#94A3B8")
    )

    legend_column = "movement_status"

else:

    filtered["map_color"] = (
        filtered["freshness"]
        .map(FRESHNESS_COLORS)
        .fillna("#94A3B8")
    )

    legend_column = "freshness"

filtered["rgba"] = (
    filtered["map_color"]
    .apply(hex_to_rgba)
)


# =====================================================
# 11. Prepare Map Tooltip
# =====================================================

filtered["observation_time"] = (
    filtered["received_at_utc"]
    .dt.strftime("%Y-%m-%d %H:%M:%S UTC")
    .fillna("Unknown")
)

filtered["speed_label"] = (
    filtered["speed_over_ground"]
    .apply(
        lambda x:
        f"{x:.2f} kn"
        if pd.notna(x)
        else "Unknown"
    )
)

filtered["age_label"] = (
    filtered["age_hours"]
    .apply(
        lambda x:
        f"{x:.2f} hours"
        if pd.notna(x) and x >= 0
        else "Unknown"
    )
)

map_columns = [
    "mmsi",
    "ship_name",
    "vessel_category",
    "latitude",
    "longitude",
    "rgba",
    "movement_status",
    "destination",
    "observation_time",
    "speed_label",
    "age_label"
]

map_records = filtered[
    map_columns
].to_dict("records")


# =====================================================
# 12. Interactive Maritime Map
# =====================================================

st.subheader("Maritime Traffic Map")

st.caption(
    f"Displaying {len(filtered):,} latest "
    "recorded vessel positions."
)

vessel_layer = pdk.Layer(
    "ScatterplotLayer",
    data=map_records,
    get_position=["longitude", "latitude"],
    get_fill_color="rgba",
    get_radius=35,
    radius_min_pixels=3,
    radius_max_pixels=7,
    stroked=True,
    get_line_color=[255, 255, 255, 120],
    line_width_min_pixels=1,
    pickable=True,
    auto_highlight=True
)

if len(filtered) == 1:

    center_latitude = float(
        filtered["latitude"].iloc[0]
    )

    center_longitude = float(
        filtered["longitude"].iloc[0]
    )

    zoom = 12

else:

    center_latitude = 1.2
    center_longitude = 103.9
    zoom = 9

view_state = pdk.ViewState(
    latitude=center_latitude,
    longitude=center_longitude,
    zoom=zoom,
    pitch=0,
    bearing=0
)

tooltip = {
    "text": (
        "{ship_name}\n"
        "MMSI: {mmsi}\n"
        "Category: {vessel_category}\n"
        "Speed: {speed_label}\n"
        "Movement: {movement_status}\n"
        "Destination: {destination}\n"
        "Observed: {observation_time}\n"
        "Age at export: {age_label}"
    ),
    "style": {
        "backgroundColor": "#172235",
        "color": "#F1F5F9",
        "fontSize": "13px"
    }
}

deck = pdk.Deck(
    layers=[vessel_layer],
    initial_view_state=view_state,
    map_provider="carto",
    map_style="dark",
    tooltip=tooltip
)

st.pydeck_chart(
    deck,
    use_container_width=True,
    height=650
)


# =====================================================
# 13. Dynamic Map Legend
# =====================================================

legend = filtered[
    [legend_column, "map_color"]
].drop_duplicates()

legend_items = []

for _, row in legend.iterrows():

    label = str(row[legend_column])
    color = row["map_color"]

    legend_items.append(
        f":{color_name(color)}[{label}]"
        if False
        else f"{label}"
    )

st.caption(
    "Map colour mode: " + color_by
)

legend_table = (
    filtered.groupby(legend_column)
    .size()
    .reset_index(name="Vessels")
)

with st.expander("Map category counts"):

    st.dataframe(
        legend_table,
        hide_index=True,
        use_container_width=True
    )


# =====================================================
# 14. Chart Styling
# =====================================================

def style_chart(fig, height=400):

    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="#0E1117",
        plot_bgcolor="#0E1117",
        height=height,
        margin=dict(
            l=15,
            r=15,
            t=25,
            b=15
        ),
        legend_title_text="",
        font=dict(size=13)
    )

    return fig


# =====================================================
# 15. Fleet Composition
# =====================================================

st.divider()

left, right = st.columns(2)

with left:

    st.subheader("Fleet Composition")

    composition = (
        filtered["vessel_category"]
        .value_counts()
        .rename_axis("Category")
        .reset_index(name="Vessels")
    )

    composition_colors = {
        category: category_color(category)
        for category in composition["Category"]
    }

    fig = px.pie(
        composition,
        names="Category",
        values="Vessels",
        hole=0.65,
        color="Category",
        color_discrete_map=composition_colors
    )

    fig.add_annotation(
        text=f"{len(filtered):,}",
        x=0.5,
        y=0.5,
        font_size=25,
        showarrow=False
    )

    st.plotly_chart(
        style_chart(fig),
        use_container_width=True
    )


# =====================================================
# 16. Movement Status Distribution
# =====================================================

with right:

    st.subheader("Movement Status")

    movement_counts = (
        filtered["movement_status"]
        .value_counts()
        .rename_axis("Movement")
        .reset_index(name="Vessels")
    )

    fig = px.bar(
        movement_counts,
        x="Vessels",
        y="Movement",
        orientation="h",
        color="Movement",
        color_discrete_map=MOVEMENT_COLORS,
        text="Vessels"
    )

    fig.update_layout(
        showlegend=False,
        yaxis={
            "categoryorder": "total ascending"
        }
    )

    st.plotly_chart(
        style_chart(fig),
        use_container_width=True
    )


# =====================================================
# 17. Freshness and Speed Analysis
# =====================================================

left, right = st.columns(2)

with left:

    st.subheader("Observation Freshness")

    freshness_counts = (
        filtered["freshness"]
        .value_counts()
        .reindex(
            freshness_options,
            fill_value=0
        )
        .rename_axis("Freshness")
        .reset_index(name="Vessels")
    )

    fig = px.bar(
        freshness_counts,
        x="Freshness",
        y="Vessels",
        color="Freshness",
        color_discrete_map=FRESHNESS_COLORS,
        text="Vessels"
    )

    fig.update_layout(
        showlegend=False
    )

    st.plotly_chart(
        style_chart(fig),
        use_container_width=True
    )

    st.caption(
        "Observation age is measured relative "
        "to the exported snapshot time."
    )


with right:

    st.subheader("Vessel Speed Distribution")

    speed_data = filtered[
        filtered["speed_over_ground"].between(
            0, 102.2
        )
    ]

    fig = px.histogram(
        speed_data,
        x="speed_over_ground",
        nbins=30,
        color_discrete_sequence=["#38BDF8"],
        labels={
            "speed_over_ground":
                "Reported Speed (knots)"
        }
    )

    fig.update_layout(
        yaxis_title="Vessels"
    )

    st.plotly_chart(
        style_chart(fig),
        use_container_width=True
    )


# =====================================================
# 18. Top Vessel Categories
# =====================================================

st.subheader("Vessel Category Breakdown")

fig = px.bar(
    composition,
    x="Vessels",
    y="Category",
    orientation="h",
    color="Category",
    color_discrete_map=composition_colors,
    text="Vessels"
)

fig.update_layout(
    showlegend=False,
    yaxis={
        "categoryorder": "total ascending"
    }
)

st.plotly_chart(
    style_chart(fig, height=500),
    use_container_width=True
)


# =====================================================
# 19. Fleet Intelligence Explorer
# =====================================================

st.divider()

st.subheader("Fleet Intelligence Explorer")

display_columns = [
    "mmsi",
    "ship_name",
    "vessel_category",
    "movement_status",
    "speed_over_ground",
    "destination",
    "vessel_length_m",
    "vessel_beam_m",
    "draught_m",
    "freshness",
    "age_hours",
    "observation_time"
]

display_data = filtered[
    display_columns
].sort_values(
    "age_hours"
).round(2)

st.dataframe(
    display_data,
    use_container_width=True,
    hide_index=True,
    height=450
)

st.download_button(
    label="Download Filtered Fleet Data",
    data=display_data.to_csv(
        index=False
    ).encode("utf-8"),
    file_name="gvis_fleet_intelligence.csv",
    mime="text/csv"
)


# =====================================================
# 20. Footer
# =====================================================

st.divider()

st.caption(
    "GVIS | Global Vessel Intelligence System "
    "| Maritime Traffic Analytics"
)