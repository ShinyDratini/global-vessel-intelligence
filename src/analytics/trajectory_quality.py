"""
Global Vessel Intelligence System (GVIS)

Phase 3.4A
Trajectory quality scoring and anomaly screening.
"""

from pathlib import Path
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from src.analytics.trajectory_validator import (
    load_latest_trajectory_file,
    validate_dataset,
)


PROJECT_ROOT = Path(__file__).resolve().parents[2]

OUTPUT_DIR = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "trajectory_quality"
)

SCORING_VERSION = "1.0"


def score_temporal_continuity(gap_minutes):

    if pd.isna(gap_minutes) or gap_minutes <= 0:
        return 0

    if gap_minutes <= 5:
        return 50

    if gap_minutes <= 60:
        return 40

    if gap_minutes <= 360:
        return 25

    if gap_minutes <= 1440:
        return 10

    return 0


def score_speed_plausibility(speed):

    if pd.isna(speed) or not np.isfinite(speed):
        return 0

    if speed < 0:
        return 0

    if speed <= 30:
        return 30

    if speed <= 40:
        return 20

    if speed <= 50:
        return 10

    return 0


def score_movement_consistency(
    speed_difference,
    gap_minutes
):

    if (
        pd.isna(speed_difference)
        or pd.isna(gap_minutes)
        or gap_minutes <= 0
        or gap_minutes > 60
    ):
        return 0

    if speed_difference <= 1:
        return 20

    if speed_difference <= 3:
        return 15

    if speed_difference <= 5:
        return 10

    if speed_difference <= 10:
        return 5

    return 0


def assign_quality_grade(score):

    if score >= 90:
        return "Excellent"

    if score >= 75:
        return "Good"

    if score >= 50:
        return "Moderate"

    if score >= 30:
        return "Poor"

    return "Unreliable"


def identify_quality_flags(row):

    flags = []

    gap = row["elapsed_minutes"]
    speed = row["implied_speed_knots"]
    difference = row["speed_difference_knots"]
    distance = row["distance_km"]

    if gap <= 0:
        flags.append("INVALID_TIME")

    elif gap > 1440:
        flags.append("DISCONTINUOUS_TRACK")

    elif gap > 60:
        flags.append("LONG_OBSERVATION_GAP")

    if speed > 50:
        flags.append("EXTREME_IMPLIED_SPEED")

    elif speed > 30:
        flags.append("ELEVATED_IMPLIED_SPEED")

    if pd.isna(difference):
        flags.append("MISSING_REPORTED_SPEED")

    elif gap <= 60 and difference > 5:
        flags.append("SPEED_INCONSISTENCY")

    if distance == 0:
        flags.append("ZERO_DISPLACEMENT")

    elif distance < 0.01:
        flags.append("MINIMAL_DISPLACEMENT")

    if not flags:
        return "NO_FLAG"

    return "|".join(flags)


def classify_analytical_eligibility(row):

    if row["calculation_status"] != "Success":
        return "Excluded"

    if row["elapsed_minutes"] <= 0:
        return "Excluded"

    if row["implied_speed_knots"] > 50:
        return "Excluded"

    if row["elapsed_minutes"] > 1440:
        return "Discontinuous"

    if (
        row["trajectory_quality_score"] >= 75
        and row["elapsed_minutes"] <= 60
        and row["implied_speed_knots"] <= 30
    ):
        return "Eligible"

    return "Review Required"


def generate_quality_scores(trajectories):

    df = trajectories.copy()

    df["temporal_score"] = (
        df["elapsed_minutes"]
        .apply(score_temporal_continuity)
    )

    df["speed_plausibility_score"] = (
        df["implied_speed_knots"]
        .apply(score_speed_plausibility)
    )

    df["movement_consistency_score"] = (
        df.apply(
            lambda row: score_movement_consistency(
                row["speed_difference_knots"],
                row["elapsed_minutes"]
            ),
            axis=1
        )
    )

    df["consistency_assessed"] = (
        df["speed_difference_knots"].notna()
        & df["elapsed_minutes"].gt(0)
        & df["elapsed_minutes"].le(60)
    )

    df["trajectory_quality_score"] = (
        df["temporal_score"]
        + df["speed_plausibility_score"]
        + df["movement_consistency_score"]
    )

    df["trajectory_quality_grade"] = (
        df["trajectory_quality_score"]
        .apply(assign_quality_grade)
    )

    df["quality_flags"] = (
        df.apply(
            identify_quality_flags,
            axis=1
        )
    )

    df["analytical_eligibility"] = (
        df.apply(
            classify_analytical_eligibility,
            axis=1
        )
    )

    df["scoring_version"] = SCORING_VERSION

    df["scored_at_utc"] = datetime.now(
        timezone.utc
    ).isoformat()

    return df


def validate_quality_scores(df):

    component_limits = {
        "temporal_score": 50,
        "speed_plausibility_score": 30,
        "movement_consistency_score": 20,
    }

    for column, maximum in component_limits.items():

        if not df[column].between(0, maximum).all():
            raise ValueError(
                f"Invalid score component: {column}"
            )

    if not df["trajectory_quality_score"].between(
        0, 100
    ).all():

        raise ValueError(
            "Invalid trajectory quality score."
        )

    expected_score = (
        df["temporal_score"]
        + df["speed_plausibility_score"]
        + df["movement_consistency_score"]
    )

    if not (
        df["trajectory_quality_score"]
        == expected_score
    ).all():

        raise ValueError(
            "Score component mismatch."
        )

    if df["segment_id"].duplicated().any():
        raise ValueError(
            "Duplicate trajectory segments."
        )

    print("Quality score validation: PASSED")


def export_quality_dataset(df):

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    timestamp = datetime.now(
        timezone.utc
    ).strftime("%Y%m%d_%H%M%S_%f")

    output_file = (
        OUTPUT_DIR
        / f"trajectory_quality_{timestamp}.csv"
    )

    df.to_csv(output_file, index=False)

    return output_file


def print_summary(df):

    print("\n" + "=" * 70)
    print("GVIS TRAJECTORY QUALITY SUMMARY")
    print("=" * 70)

    print(f"Total segments scored: {len(df):,}")

    scores = df["trajectory_quality_score"]

    print(f"Average score: {scores.mean():.2f}")
    print(f"Median score: {scores.median():.2f}")
    print(f"Highest score: {scores.max():.2f}")
    print(f"Lowest score: {scores.min():.2f}")

    print("\nQUALITY GRADE DISTRIBUTION")

    grades = (
        df["trajectory_quality_grade"]
        .value_counts()
        .reindex(
            [
                "Excellent",
                "Good",
                "Moderate",
                "Poor",
                "Unreliable",
            ],
            fill_value=0
        )
    )

    summary = pd.DataFrame({
        "segments": grades,
        "percentage": (
            grades / len(df) * 100
        ).round(2)
    })

    print(summary.to_string())

    print("\nAVERAGE COMPONENT SCORES")

    print(
        df[
            [
                "temporal_score",
                "speed_plausibility_score",
                "movement_consistency_score",
            ]
        ].mean().round(2).to_string()
    )

    print("\nANALYTICAL ELIGIBILITY")

    print(
        df["analytical_eligibility"]
        .value_counts()
        .to_string()
    )

    print("\nCONSISTENCY ASSESSMENT")

    print(
        df["consistency_assessed"]
        .value_counts()
        .to_string()
    )

    print("\nQUALITY FLAG DISTRIBUTION")

    flags = (
        df["quality_flags"]
        .str.split("|", regex=False)
        .explode()
        .value_counts()
    )

    print(flags.to_string())

    print("\nTOP 10 SPEED INCONSISTENCIES")

    assessed = df[
        df["consistency_assessed"]
    ]

    columns = [
        "mmsi",
        "ship_name",
        "elapsed_minutes",
        "implied_speed_knots",
        "average_reported_speed",
        "speed_difference_knots",
        "trajectory_quality_score",
    ]

    print(
        assessed.nlargest(
            10,
            "speed_difference_knots"
        )[columns].to_string(index=False)
    )

    print("=" * 70)


def main():

    trajectories = load_latest_trajectory_file()

    validation = validate_dataset(trajectories)

    if (validation["status"] == "FAIL").any():
        raise ValueError(
            "Trajectory dataset failed validation."
        )

    scored = generate_quality_scores(
        trajectories
    )

    validate_quality_scores(scored)

    output_file = export_quality_dataset(scored)

    print_summary(scored)

    print(f"\nOutput saved to:\n{output_file}")


if __name__ == "__main__":
    main()