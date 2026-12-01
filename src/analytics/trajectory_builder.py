"""
Global Vessel Intelligence System (GVIS)

Phase 3.3A
Historical vessel trajectory construction.
"""

from pathlib import Path
from datetime import datetime, timezone

import pandas as pd

from src.database.connection import get_connection

from src.analytics.geospatial_utils import (
    haversine_distance_km,
    calculate_implied_speed,
    calculate_initial_bearing,
    KM_PER_NAUTICAL_MILE,
)


PROJECT_ROOT = Path(__file__).resolve().parents[2]

OUTPUT_DIR = (
    PROJECT_ROOT / "data" / "processed" / "trajectories"
)


def fetch_historical_positions():
    """Retrieve historical AIS positions from MySQL."""

    query = """
        SELECT
            p.position_id,
            p.mmsi,
            v.ship_name,
            p.received_at_utc,
            p.latitude,
            p.longitude,
            p.speed_over_ground,
            p.course_over_ground,
            p.true_heading,
            p.navigation_status,
            p.movement_status
        FROM ais_positions p
        LEFT JOIN vessels v
            ON p.mmsi = v.mmsi
        ORDER BY
            p.mmsi,
            p.received_at_utc,
            p.position_id
    """

    connection = get_connection()

    try:
        cursor = connection.cursor(dictionary=True)

        try:
            cursor.execute(query)
            records = cursor.fetchall()
            columns = cursor.column_names

        finally:
            cursor.close()

    finally:
        connection.close()

    df = pd.DataFrame(records, columns=columns)

    if df.empty:
        raise ValueError("No AIS position records found.")

    df["mmsi"] = df["mmsi"].astype(str)

    df["received_at_utc"] = pd.to_datetime(
        df["received_at_utc"],
        utc=True
    )

    numeric_columns = [
        "latitude",
        "longitude",
        "speed_over_ground",
        "course_over_ground",
        "true_heading",
    ]

    for column in numeric_columns:
        df[column] = pd.to_numeric(
            df[column],
            errors="coerce"
        )

    return df


def classify_gap(gap_minutes):
    """Assign preliminary gap-based confidence."""

    if pd.isna(gap_minutes) or gap_minutes <= 0:
        return "Invalid"

    if gap_minutes <= 5:
        return "High"

    if gap_minutes <= 60:
        return "Moderate"

    if gap_minutes <= 360:
        return "Low"

    if gap_minutes <= 1440:
        return "Very Low"

    return "Discontinuous"


def calculate_segment_metrics(row):
    """Calculate movement metrics between two positions."""

    result = {
        "distance_km": None,
        "distance_nm": None,
        "implied_speed_knots": None,
        "initial_bearing": None,
        "calculation_status": "Success",
    }

    try:
        coordinates = (
            row["start_latitude"],
            row["start_longitude"],
            row["end_latitude"],
            row["end_longitude"],
        )

        distance_km = haversine_distance_km(
            *coordinates
        )

        distance_nm = (
            distance_km / KM_PER_NAUTICAL_MILE
        )

        result["distance_km"] = distance_km
        result["distance_nm"] = distance_nm

        result["initial_bearing"] = (
            calculate_initial_bearing(*coordinates)
        )

        if row["elapsed_hours"] <= 0:
            result["calculation_status"] = "Invalid Time"
            return result

        result["implied_speed_knots"] = (
            calculate_implied_speed(
                distance_nm,
                row["elapsed_hours"]
            )
        )

    except (ValueError, TypeError):
        result["calculation_status"] = "Invalid Input"

    return result


def build_trajectories(positions):
    """Construct consecutive vessel trajectory segments."""

    df = positions.copy()

    df = df.sort_values([
        "mmsi",
        "received_at_utc",
        "position_id",
    ]).reset_index(drop=True)

    grouped = df.groupby("mmsi", sort=False)

    previous_columns = {
        "position_id": "start_position_id",
        "received_at_utc": "start_time_utc",
        "latitude": "start_latitude",
        "longitude": "start_longitude",
        "speed_over_ground": "start_reported_speed",
        "course_over_ground": "start_reported_course",
        "movement_status": "start_movement_status",
    }

    for source, target in previous_columns.items():
        df[target] = grouped[source].shift(1)

    df = df[
        df["start_position_id"].notna()
    ].copy()

    if df.empty:
        raise ValueError(
            "No consecutive vessel positions available."
        )

    df = df.rename(columns={
        "position_id": "end_position_id",
        "received_at_utc": "end_time_utc",
        "latitude": "end_latitude",
        "longitude": "end_longitude",
        "speed_over_ground": "end_reported_speed",
        "course_over_ground": "end_reported_course",
        "movement_status": "end_movement_status",
    })

    df["start_position_id"] = (
        df["start_position_id"].astype("int64")
    )

    df["elapsed_seconds"] = (
        df["end_time_utc"] - df["start_time_utc"]
    ).dt.total_seconds()

    df["elapsed_minutes"] = (
        df["elapsed_seconds"] / 60
    )

    df["elapsed_hours"] = (
        df["elapsed_seconds"] / 3600
    )

    df["gap_confidence"] = (
        df["elapsed_minutes"].apply(classify_gap)
    )

    metrics = pd.DataFrame(
        [
            calculate_segment_metrics(row)
            for _, row in df.iterrows()
        ],
        index=df.index
    )

    df = pd.concat([df, metrics], axis=1)

    df["segment_id"] = (
        df["mmsi"]
        + "_"
        + df["start_position_id"].astype(str)
        + "_"
        + df["end_position_id"].astype(str)
    )

    df["average_reported_speed"] = df[
        [
            "start_reported_speed",
            "end_reported_speed",
        ]
    ].mean(axis=1, skipna=False)

    df["speed_difference_knots"] = (
        df["implied_speed_knots"]
        - df["average_reported_speed"]
    ).abs()

    output_columns = [
        "segment_id",
        "mmsi",
        "ship_name",
        "start_position_id",
        "end_position_id",
        "start_time_utc",
        "end_time_utc",
        "start_latitude",
        "start_longitude",
        "end_latitude",
        "end_longitude",
        "elapsed_seconds",
        "elapsed_minutes",
        "elapsed_hours",
        "distance_km",
        "distance_nm",
        "implied_speed_knots",
        "initial_bearing",
        "start_reported_speed",
        "end_reported_speed",
        "average_reported_speed",
        "speed_difference_knots",
        "start_reported_course",
        "end_reported_course",
        "start_movement_status",
        "end_movement_status",
        "gap_confidence",
        "calculation_status",
    ]

    return df[output_columns].reset_index(drop=True)


def validate_trajectories(positions, trajectories):
    """Validate structural integrity of the dataset."""

    expected_segments = (
        len(positions)
        - positions["mmsi"].nunique()
    )

    if len(trajectories) != expected_segments:
        raise ValueError(
            "Trajectory segment count mismatch."
        )

    if trajectories["segment_id"].duplicated().any():
        raise ValueError(
            "Duplicate trajectory segment IDs detected."
        )

    if (trajectories["distance_nm"] < 0).any():
        raise ValueError(
            "Negative trajectory distances detected."
        )

    print("Structural validation: PASSED")


def export_trajectories(trajectories):
    """Export trajectory segments to a local CSV."""

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    timestamp = datetime.now(
        timezone.utc
    ).strftime("%Y%m%d_%H%M%S_%f")

    output_file = (
        OUTPUT_DIR
        / f"vessel_trajectories_{timestamp}.csv"
    )

    trajectories.to_csv(
        output_file,
        index=False
    )

    return output_file


def print_summary(positions, trajectories):
    """Display trajectory construction statistics."""

    print("\n" + "=" * 65)
    print("GVIS VESSEL TRAJECTORY SUMMARY")
    print("=" * 65)

    print(
        f"Historical positions: "
        f"{len(positions):,}"
    )

    print(
        f"Unique tracked vessels: "
        f"{positions['mmsi'].nunique():,}"
    )

    print(
        f"Vessels with trajectories: "
        f"{trajectories['mmsi'].nunique():,}"
    )

    print(
        f"Total trajectory segments: "
        f"{len(trajectories):,}"
    )

    print("\nCALCULATION STATUS")

    print(
        trajectories["calculation_status"]
        .value_counts()
        .to_string()
    )

    print("\nGAP CONFIDENCE DISTRIBUTION")

    print(
        trajectories["gap_confidence"]
        .value_counts()
        .to_string()
    )

    successful = trajectories[
        trajectories["calculation_status"] == "Success"
    ]

    print("\nMOVEMENT STATISTICS")

    print(
        f"Mean segment distance: "
        f"{successful['distance_nm'].mean():.4f} NM"
    )

    print(
        f"Maximum segment distance: "
        f"{successful['distance_nm'].max():.4f} NM"
    )

    print(
        f"Mean implied speed: "
        f"{successful['implied_speed_knots'].mean():.2f} knots"
    )

    print(
        f"Maximum implied speed: "
        f"{successful['implied_speed_knots'].max():.2f} knots"
    )

    print("\nTOP 10 SEGMENTS BY IMPLIED SPEED")

    columns = [
        "mmsi",
        "ship_name",
        "distance_nm",
        "elapsed_minutes",
        "implied_speed_knots",
        "gap_confidence",
    ]

    print(
        successful.nlargest(
            10,
            "implied_speed_knots"
        )[columns].to_string(index=False)
    )

    print("=" * 65)


def main():

    print("Retrieving historical AIS positions...")

    positions = fetch_historical_positions()

    print("Constructing vessel trajectories...")

    trajectories = build_trajectories(positions)

    validate_trajectories(
        positions,
        trajectories
    )

    output_file = export_trajectories(
        trajectories
    )

    print_summary(
        positions,
        trajectories
    )

    print(f"\nOutput saved to:\n{output_file}")


if __name__ == "__main__":
    main()