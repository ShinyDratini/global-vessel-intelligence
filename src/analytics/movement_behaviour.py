"""
Global Vessel Intelligence System (GVIS)

Phase 3.6A
Vessel-level movement behaviour analytics.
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
    / "voyages"
)

OUTPUT_DIR = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "movement_behaviour"
)

ANALYTICS_VERSION = "1.0"

MIN_USABLE_SEGMENTS = 3
MIN_USABLE_HOURS = 10 / 60
MIN_TRACKING_RELIABILITY = 50


def safe_divide(numerator, denominator):

    if pd.isna(denominator) or denominator <= 0:
        return np.nan

    return numerator / denominator


def load_latest_voyage_files():

    files = sorted(
        INPUT_DIR.glob("voyage_segments_*.csv")
    )

    if not files:
        raise FileNotFoundError(
            "No voyage segment files found."
        )

    segment_file = files[-1]

    timestamp = segment_file.stem.removeprefix(
        "voyage_segments_"
    )

    episode_file = (
        INPUT_DIR
        / f"voyage_episodes_{timestamp}.csv"
    )

    if not episode_file.exists():
        raise FileNotFoundError(
            "Matching voyage episode file not found."
        )

    dtype = {
        "mmsi": str,
        "episode_id": str,
    }

    segments = pd.read_csv(
        segment_file,
        dtype=dtype
    )

    episodes = pd.read_csv(
        episode_file,
        dtype=dtype
    )

    for df in [segments, episodes]:

        for column in [
            "start_time_utc",
            "end_time_utc",
        ]:

            df[column] = pd.to_datetime(
                df[column],
                utc=True,
                errors="raise"
            )

    if segments.empty or episodes.empty:
        raise ValueError("Empty voyage dataset.")

    if segments["segment_id"].duplicated().any():
        raise ValueError("Duplicate segment IDs.")

    if episodes["episode_id"].duplicated().any():
        raise ValueError("Duplicate episode IDs.")

    if episodes["segment_count"].sum() != len(segments):
        raise ValueError("Voyage segment count mismatch.")

    if set(segments["episode_id"]) != set(
        episodes["episode_id"]
    ):
        raise ValueError("Episode identifier mismatch.")

    print(f"Segment file: {segment_file.name}")
    print(f"Episode file: {episode_file.name}")

    return segments, episodes


def classify_behaviour(row):

    if (
        row["usable_segments"] < MIN_USABLE_SEGMENTS
        or row["usable_hours"] < MIN_USABLE_HOURS
    ):
        return "Insufficient Evidence"

    if (
        row["tracking_reliability_pct"]
        < MIN_TRACKING_RELIABILITY
    ):
        return "Low Tracking Reliability"

    stationary_ratio = row["stationary_ratio_pct"]

    if stationary_ratio >= 80:
        return "Predominantly Stationary"

    if stationary_ratio <= 20:
        return "Predominantly Moving"

    if stationary_ratio >= 60:
        return "Stationary Dominant"

    return "Mixed Movement"


def build_vessel_profiles(segments, episodes):

    records = []

    episode_groups = {
        mmsi: group
        for mmsi, group in episodes.groupby("mmsi")
    }

    for mmsi, group in segments.groupby("mmsi"):

        vessel_episodes = episode_groups[mmsi]

        moving = group[
            group["episode_type"] == "Moving"
        ]

        stationary = group[
            group["episode_type"] == "Stationary"
        ]

        usable = group[
            group["episode_type"].isin([
                "Moving",
                "Stationary",
            ])
        ]

        gaps = group[
            group["episode_type"].isin([
                "Tracking Gap",
                "Discontinuous",
            ])
        ]

        uncertain = group[
            group["episode_type"] == "Uncertain"
        ]

        moving_episodes = vessel_episodes[
            vessel_episodes["episode_type"] == "Moving"
        ]

        stationary_episodes = vessel_episodes[
            vessel_episodes["episode_type"] == "Stationary"
        ]

        total_segments = len(group)
        usable_segments = len(usable)

        total_hours = group["elapsed_hours"].sum()

        moving_hours = moving["elapsed_hours"].sum()

        stationary_hours = (
            stationary["elapsed_hours"].sum()
        )

        usable_hours = (
            moving_hours + stationary_hours
        )

        moving_distance = moving["distance_nm"].sum()

        stationary_distance = (
            stationary["distance_nm"].sum()
        )

        usable_distance = (
            moving_distance + stationary_distance
        )

        first_observation = (
            group["start_time_utc"].min()
        )

        last_observation = (
            group["end_time_utc"].max()
        )

        observation_span_hours = (
            last_observation - first_observation
        ).total_seconds() / 3600

        ship_names = group["ship_name"].dropna()

        ship_name = (
            ship_names.iloc[-1]
            if not ship_names.empty
            else "UNKNOWN"
        )

        records.append({

            "mmsi": mmsi,
            "ship_name": ship_name,

            "first_observation_utc": first_observation,
            "last_observation_utc": last_observation,
            "observation_span_hours": observation_span_hours,

            "total_segments": total_segments,
            "usable_segments": usable_segments,
            "moving_segments": len(moving),
            "stationary_segments": len(stationary),
            "gap_segments": len(gaps),
            "uncertain_segments": len(uncertain),

            "total_episodes": len(vessel_episodes),
            "moving_episodes": len(moving_episodes),
            "stationary_episodes": len(stationary_episodes),

            "total_interval_hours": total_hours,
            "usable_hours": usable_hours,
            "moving_hours": moving_hours,
            "stationary_hours": stationary_hours,
            "gap_hours": gaps["elapsed_hours"].sum(),

            "moving_displacement_nm": moving_distance,
            "stationary_displacement_nm": stationary_distance,
            "usable_displacement_nm": usable_distance,

            "tracking_reliability_pct": (
                safe_divide(
                    usable_segments,
                    total_segments
                ) * 100
            ),

            "temporal_coverage_pct": (
                safe_divide(
                    usable_hours,
                    total_hours
                ) * 100
            ),

            "stationary_ratio_pct": (
                safe_divide(
                    stationary_hours,
                    usable_hours
                ) * 100
            ),

            "movement_ratio_pct": (
                safe_divide(
                    moving_hours,
                    usable_hours
                ) * 100
            ),

            "tracking_interruption_pct": (
                safe_divide(
                    len(gaps),
                    total_segments
                ) * 100
            ),

            "average_moving_speed_knots": (
                safe_divide(
                    moving_distance,
                    moving_hours
                )
            ),

            "movement_intensity_knots": (
                safe_divide(
                    usable_distance,
                    usable_hours
                )
            ),

            "maximum_usable_speed_knots": (
                usable["implied_speed_knots"].max()
            ),

            "longest_moving_episode_hours": (
                moving_episodes["duration_hours"].max()
            ),

            "longest_stationary_episode_hours": (
                stationary_episodes["duration_hours"].max()
            ),

            "average_trajectory_quality": (
                group["trajectory_quality_score"].mean()
            ),

            "average_usable_quality": (
                usable["trajectory_quality_score"].mean()
            ),

        })

    profiles = pd.DataFrame(records)

    profiles["behaviour_classification"] = (
        profiles.apply(
            classify_behaviour,
            axis=1
        )
    )

    profiles["analytics_version"] = (
        ANALYTICS_VERSION
    )

    profiles["generated_at_utc"] = (
        datetime.now(timezone.utc).isoformat()
    )

    return profiles


def validate_profiles(profiles, segments, episodes):

    if profiles["mmsi"].duplicated().any():
        raise ValueError("Duplicate vessel profiles.")

    if len(profiles) != segments["mmsi"].nunique():
        raise ValueError("Vessel count mismatch.")

    if profiles["total_segments"].sum() != len(segments):
        raise ValueError("Segment count mismatch.")

    if profiles["total_episodes"].sum() != len(episodes):
        raise ValueError("Episode count mismatch.")

    expected_usable = segments[
        segments["episode_type"].isin([
            "Moving",
            "Stationary",
        ])
    ]

    if profiles["usable_segments"].sum() != len(
        expected_usable
    ):
        raise ValueError("Usable segment count mismatch.")

    if not np.allclose(
        profiles["usable_hours"],
        profiles["moving_hours"]
        + profiles["stationary_hours"]
    ):
        raise ValueError("Usable duration mismatch.")

    if not np.isclose(
        profiles["usable_displacement_nm"].sum(),
        expected_usable["distance_nm"].sum()
    ):
        raise ValueError("Displacement mismatch.")

    percentage_columns = [
        "tracking_reliability_pct",
        "temporal_coverage_pct",
        "stationary_ratio_pct",
        "movement_ratio_pct",
        "tracking_interruption_pct",
    ]

    for column in percentage_columns:

        values = profiles[column].dropna()

        if not values.between(
            -1e-8, 100 + 1e-8
        ).all():

            raise ValueError(
                f"Invalid percentage: {column}"
            )

    assessed = profiles[
        profiles["usable_hours"] > 0
    ]

    if not np.allclose(
        assessed["stationary_ratio_pct"]
        + assessed["movement_ratio_pct"],
        100
    ):
        raise ValueError("Movement ratio mismatch.")

    if (
        profiles["usable_hours"]
        > profiles["total_interval_hours"] + 1e-8
    ).any():
        raise ValueError("Invalid usable duration.")

    print("Movement profile validation: PASSED")


def export_profiles(profiles):

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    timestamp = datetime.now(
        timezone.utc
    ).strftime("%Y%m%d_%H%M%S_%f")

    output_file = (
        OUTPUT_DIR
        / f"vessel_movement_profiles_{timestamp}.csv"
    )

    profiles.to_csv(
        output_file,
        index=False
    )

    return output_file


def print_summary(profiles):

    print("\n" + "=" * 75)
    print("GVIS VESSEL MOVEMENT BEHAVIOUR SUMMARY")
    print("=" * 75)

    print(f"Total vessel profiles: {len(profiles):,}")

    print(
        f"Vessels with usable observations: "
        f"{(profiles['usable_segments'] > 0).sum():,}"
    )

    print(
        f"Vessels without usable observations: "
        f"{(profiles['usable_segments'] == 0).sum():,}"
    )

    print("\nBEHAVIOUR CLASSIFICATION")

    counts = (
        profiles["behaviour_classification"]
        .value_counts()
    )

    distribution = pd.DataFrame({
        "vessels": counts,
        "percentage": (
            counts / len(profiles) * 100
        ).round(2)
    })

    print(distribution.to_string())

    print("\nFLEET MOVEMENT STATISTICS")

    total_segments = profiles["total_segments"].sum()

    usable_segments = profiles["usable_segments"].sum()

    usable_hours = profiles["usable_hours"].sum()

    moving_hours = profiles["moving_hours"].sum()

    stationary_hours = profiles["stationary_hours"].sum()

    total_hours = profiles["total_interval_hours"].sum()

    print(f"Total segments: {total_segments:,}")
    print(f"Usable segments: {usable_segments:,}")

    print(f"Usable vessel-hours: {usable_hours:.2f}")
    print(f"Moving vessel-hours: {moving_hours:.2f}")
    print(f"Stationary vessel-hours: {stationary_hours:.2f}")

    print(
        f"Usable displacement: "
        f"{profiles['usable_displacement_nm'].sum():.2f} NM"
    )

    print(
        f"Fleet tracking reliability: "
        f"{safe_divide(usable_segments, total_segments) * 100:.2f}%"
    )

    print(
        f"Fleet temporal coverage: "
        f"{safe_divide(usable_hours, total_hours) * 100:.2f}%"
    )

    print(
        f"Fleet stationary ratio: "
        f"{safe_divide(stationary_hours, usable_hours) * 100:.2f}%"
    )

    print(
        f"Fleet movement ratio: "
        f"{safe_divide(moving_hours, usable_hours) * 100:.2f}%"
    )

    qualified = profiles[
        ~profiles["behaviour_classification"].isin([
            "Insufficient Evidence",
            "Low Tracking Reliability",
        ])
    ]

    print(
        f"\nQualified behaviour profiles: "
        f"{len(qualified):,}"
    )

    print("\nTOP 10 VESSELS BY MOVING DISPLACEMENT")

    columns = [
        "mmsi",
        "ship_name",
        "usable_segments",
        "moving_displacement_nm",
        "moving_hours",
        "average_moving_speed_knots",
        "tracking_reliability_pct",
    ]

    print(
        qualified.nlargest(
            10,
            "moving_displacement_nm"
        )[columns].round(2).to_string(index=False)
    )

    print("\nTOP 10 VESSELS BY STATIONARY HOURS")

    columns = [
        "mmsi",
        "ship_name",
        "stationary_hours",
        "stationary_ratio_pct",
        "tracking_reliability_pct",
        "behaviour_classification",
    ]

    print(
        qualified.nlargest(
            10,
            "stationary_hours"
        )[columns].round(2).to_string(index=False)
    )

    print("\nTOP 10 VESSELS BY TRACKING RELIABILITY")

    columns = [
        "mmsi",
        "ship_name",
        "total_segments",
        "usable_segments",
        "tracking_reliability_pct",
        "temporal_coverage_pct",
        "average_trajectory_quality",
    ]

    print(
        qualified.sort_values(
            [
                "tracking_reliability_pct",
                "usable_segments",
            ],
            ascending=[False, False]
        ).head(10)[columns]
        .round(2)
        .to_string(index=False)
    )

    print("=" * 75)


def main():

    segments, episodes = load_latest_voyage_files()

    profiles = build_vessel_profiles(
        segments,
        episodes
    )

    validate_profiles(
        profiles,
        segments,
        episodes
    )

    output_file = export_profiles(profiles)

    print_summary(profiles)

    print(f"\nOutput saved to:\n{output_file}")


if __name__ == "__main__":
    main()