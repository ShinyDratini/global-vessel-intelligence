"""
Global Vessel Intelligence System (GVIS)

Phase 3.5A
Vessel movement episode segmentation.
"""

from pathlib import Path
from datetime import datetime, timezone

import numpy as np
import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[2]

INPUT_DIR = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "trajectory_quality"
)

OUTPUT_DIR = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "voyages"
)

SEGMENTATION_VERSION = "1.0"

MOVEMENT_STATES = [
    "Stationary",
    "Slow Moving",
    "Cruising",
    "High Speed",
]


def load_latest_quality_file():

    files = sorted(
        INPUT_DIR.glob("trajectory_quality_*.csv")
    )

    if not files:
        raise FileNotFoundError(
            "No trajectory quality files found."
        )

    latest_file = files[-1]

    df = pd.read_csv(
        latest_file,
        dtype={
            "mmsi": str,
            "segment_id": str,
        }
    )

    for column in [
        "start_time_utc",
        "end_time_utc",
    ]:
        df[column] = pd.to_datetime(
            df[column],
            utc=True,
            errors="raise"
        )

    if df.empty:
        raise ValueError("Quality dataset is empty.")

    if df["segment_id"].duplicated().any():
        raise ValueError("Duplicate segment IDs.")

    print(f"Loaded file: {latest_file.name}")

    return df


def classify_movement(row):
    """Classify movement using quality screening."""

    gap = row["elapsed_minutes"]
    speed = row["implied_speed_knots"]

    flags = set(
        str(row["quality_flags"]).split("|")
    )

    if (
        row["calculation_status"] != "Success"
        or row["analytical_eligibility"] == "Excluded"
        or not np.isfinite(gap)
        or not np.isfinite(speed)
        or gap <= 0
        or speed < 0
    ):
        return "Invalid"

    if gap > 1440:
        return "Discontinuous"

    if gap > 60:
        return "Tracking Gap"

    if (
        "SPEED_INCONSISTENCY" in flags
        or "MISSING_REPORTED_SPEED" in flags
        or row["analytical_eligibility"] != "Eligible"
    ):
        return "Uncertain"

    if speed < 0.5:
        return "Stationary"

    if speed < 5:
        return "Slow Moving"

    if speed < 15:
        return "Cruising"

    return "High Speed"


def assign_episode_type(movement_state):

    if movement_state == "Stationary":
        return "Stationary"

    if movement_state in [
        "Slow Moving",
        "Cruising",
        "High Speed",
    ]:
        return "Moving"

    return movement_state


def segment_voyages(trajectories):
    """Group consecutive segments into episodes."""

    df = trajectories.copy()

    df = df.sort_values([
        "mmsi",
        "start_time_utc",
        "start_position_id",
        "end_position_id",
    ]).reset_index(drop=True)

    df["movement_classification"] = df.apply(
        classify_movement,
        axis=1
    )

    df["episode_type"] = (
        df["movement_classification"]
        .apply(assign_episode_type)
    )

    grouped = df.groupby("mmsi", sort=False)

    previous_type = grouped["episode_type"].shift(1)

    previous_end_id = grouped[
        "end_position_id"
    ].shift(1)

    previous_end_time = grouped[
        "end_time_utc"
    ].shift(1)

    df["new_episode"] = (
        previous_type.isna()
        | df["episode_type"].ne(previous_type)
        | df["start_position_id"].ne(previous_end_id)
        | df["start_time_utc"].ne(previous_end_time)
        | ~df["episode_type"].isin([
            "Moving",
            "Stationary",
        ])
    )

    df["episode_number"] = (
        df.groupby("mmsi")["new_episode"]
        .cumsum()
        .astype(int)
    )

    df["episode_id"] = (
        df["mmsi"]
        + "_"
        + df["episode_number"].astype(str)
    )

    df["segmentation_version"] = (
        SEGMENTATION_VERSION
    )

    return df


def build_episode_summary(segments):

    records = []

    for episode_id, group in segments.groupby(
        "episode_id",
        sort=False
    ):

        first = group.iloc[0]
        last = group.iloc[-1]

        episode_type = first["episode_type"]

        duration_hours = (
            group["elapsed_hours"].sum()
        )

        displacement_nm = (
            group["distance_nm"].sum(min_count=1)
        )

        usable = episode_type in [
            "Moving",
            "Stationary",
        ]

        average_speed = (
            displacement_nm / duration_hours
            if usable and duration_hours > 0
            else np.nan
        )

        records.append({
            "episode_id": episode_id,
            "mmsi": first["mmsi"],
            "ship_name": first["ship_name"],
            "episode_type": episode_type,
            "start_time_utc": first["start_time_utc"],
            "end_time_utc": last["end_time_utc"],
            "start_position_id": first["start_position_id"],
            "end_position_id": last["end_position_id"],
            "start_latitude": first["start_latitude"],
            "start_longitude": first["start_longitude"],
            "end_latitude": last["end_latitude"],
            "end_longitude": last["end_longitude"],
            "segment_count": len(group),
            "observation_count": len(group) + 1,
            "duration_hours": duration_hours,
            "observed_displacement_nm": displacement_nm,
            "average_implied_speed_knots": average_speed,
            "maximum_implied_speed_knots": (
                group["implied_speed_knots"].max()
                if usable else np.nan
            ),
            "average_quality_score": (
                group["trajectory_quality_score"].mean()
            ),
            "minimum_quality_score": (
                group["trajectory_quality_score"].min()
            ),
            "analytically_usable": usable,
            "segmentation_version": SEGMENTATION_VERSION,
        })

    return pd.DataFrame(records)


def validate_episodes(segments, episodes):

    if episodes["episode_id"].duplicated().any():
        raise ValueError("Duplicate episode IDs.")

    if episodes["segment_count"].sum() != len(segments):
        raise ValueError("Segment count mismatch.")

    if segments["episode_id"].isna().any():
        raise ValueError("Unassigned trajectory segments.")

    if (episodes["duration_hours"] <= 0).any():
        raise ValueError("Invalid episode duration.")

    if (
        episodes["observed_displacement_nm"] < 0
    ).any():
        raise ValueError("Negative episode displacement.")

    type_counts = (
        segments.groupby("episode_id")["episode_type"]
        .nunique()
    )

    if (type_counts > 1).any():
        raise ValueError("Mixed episode types detected.")

    expected_duration = (
        episodes["end_time_utc"]
        - episodes["start_time_utc"]
    ).dt.total_seconds() / 3600

    if not np.allclose(
        episodes["duration_hours"],
        expected_duration,
        rtol=1e-7,
        atol=1e-8
    ):
        raise ValueError("Episode duration mismatch.")

    print("Episode validation: PASSED")


def export_results(segments, episodes):

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    timestamp = datetime.now(
        timezone.utc
    ).strftime("%Y%m%d_%H%M%S_%f")

    segment_file = (
        OUTPUT_DIR
        / f"voyage_segments_{timestamp}.csv"
    )

    episode_file = (
        OUTPUT_DIR
        / f"voyage_episodes_{timestamp}.csv"
    )

    segments.to_csv(
        segment_file,
        index=False
    )

    episodes.to_csv(
        episode_file,
        index=False
    )

    return segment_file, episode_file


def print_summary(segments, episodes):

    print("\n" + "=" * 70)
    print("GVIS VOYAGE SEGMENTATION SUMMARY")
    print("=" * 70)

    print(f"Total segments: {len(segments):,}")
    print(f"Total episodes: {len(episodes):,}")
    print(f"Unique vessels: {episodes['mmsi'].nunique():,}")

    print("\nMOVEMENT CLASSIFICATION")

    print(
        segments["movement_classification"]
        .value_counts()
        .to_string()
    )

    print("\nEPISODE TYPE DISTRIBUTION")

    print(
        episodes["episode_type"]
        .value_counts()
        .to_string()
    )

    print("\nEPISODE STATISTICS BY TYPE")

    summary = episodes.groupby(
        "episode_type"
    ).agg(
        episodes=("episode_id", "count"),
        segments=("segment_count", "sum"),
        duration_hours=("duration_hours", "sum"),
        displacement_nm=(
            "observed_displacement_nm", "sum"
        ),
        average_quality=(
            "average_quality_score", "mean"
        ),
    )

    print(summary.round(2).to_string())

    moving = episodes[
        episodes["episode_type"] == "Moving"
    ]

    stationary = episodes[
        episodes["episode_type"] == "Stationary"
    ]

    print("\nUSABLE MOVEMENT EPISODES")

    print(f"Moving episodes: {len(moving):,}")
    print(f"Stationary episodes: {len(stationary):,}")

    print(
        f"Usable segments: "
        f"{episodes.loc[episodes['analytically_usable'], 'segment_count'].sum():,}"
    )

    print("\nTOP 10 MOVING EPISODES BY DISPLACEMENT")

    columns = [
        "mmsi",
        "ship_name",
        "segment_count",
        "duration_hours",
        "observed_displacement_nm",
        "average_implied_speed_knots",
        "average_quality_score",
    ]

    print(
        moving.nlargest(
            10,
            "observed_displacement_nm"
        )[columns].round(4).to_string(index=False)
    )

    print("\nTOP 10 STATIONARY EPISODES BY DURATION")

    columns = [
        "mmsi",
        "ship_name",
        "segment_count",
        "duration_hours",
        "observed_displacement_nm",
        "average_quality_score",
    ]

    print(
        stationary.nlargest(
            10,
            "duration_hours"
        )[columns].round(4).to_string(index=False)
    )

    print("=" * 70)


def main():

    trajectories = load_latest_quality_file()

    segments = segment_voyages(trajectories)

    episodes = build_episode_summary(segments)

    validate_episodes(segments, episodes)

    segment_file, episode_file = export_results(
        segments,
        episodes
    )

    print_summary(segments, episodes)

    print(f"\nSegment file:\n{segment_file}")
    print(f"\nEpisode file:\n{episode_file}")


if __name__ == "__main__":
    main()