"""
Global Vessel Intelligence System (GVIS)

Phase 3.3B
Trajectory dataset integrity validation.
"""

from pathlib import Path

import numpy as np
import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[2]

TRAJECTORY_DIR = (
    PROJECT_ROOT / "data" / "processed" / "trajectories"
)


def load_latest_trajectory_file():
    """Load the latest generated trajectory dataset."""

    files = sorted(
        TRAJECTORY_DIR.glob("vessel_trajectories_*.csv")
    )

    if not files:
        raise FileNotFoundError(
            "No trajectory CSV files found."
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
            errors="coerce"
        )

    print(f"Loaded file: {latest_file.name}")

    return df


def validate_dataset(df):
    """Perform structural and mathematical validation."""

    if df.empty:
        raise ValueError("Trajectory dataset is empty.")

    results = []

    def add_check(name, invalid_count):

        invalid_count = int(invalid_count)

        results.append({
            "validation_check": name,
            "invalid_records": invalid_count,
            "status": (
                "PASS"
                if invalid_count == 0
                else "FAIL"
            ),
        })

    # 1. Duplicate segment IDs
    add_check(
        "Duplicate segment IDs",
        df["segment_id"].duplicated().sum()
    )

    # 2. Missing essential fields
    required_columns = [
        "segment_id",
        "mmsi",
        "start_position_id",
        "end_position_id",
        "start_time_utc",
        "end_time_utc",
        "start_latitude",
        "start_longitude",
        "end_latitude",
        "end_longitude",
        "elapsed_seconds",
        "distance_km",
        "distance_nm",
        "implied_speed_knots",
    ]

    add_check(
        "Missing essential values",
        df[required_columns].isna().any(axis=1).sum()
    )

    # 3. MMSI format
    add_check(
        "Invalid MMSI format",
        (
            ~df["mmsi"].str.fullmatch(
                r"\d{9}",
                na=False
            )
        ).sum()
    )

    # 4. Invalid coordinates
    invalid_coordinates = (
        ~df["start_latitude"].between(-90, 90)
        | ~df["end_latitude"].between(-90, 90)
        | ~df["start_longitude"].between(-180, 180)
        | ~df["end_longitude"].between(-180, 180)
    )

    add_check(
        "Invalid coordinates",
        invalid_coordinates.sum()
    )

    # 5. Invalid chronological order
    add_check(
        "Invalid chronological order",
        (
            df["end_time_utc"]
            <= df["start_time_utc"]
        ).sum()
    )

    # 6. Non-positive elapsed time
    add_check(
        "Non-positive elapsed time",
        (df["elapsed_seconds"] <= 0).sum()
    )

    # 7. Negative distance
    add_check(
        "Negative distances",
        (
            (df["distance_km"] < 0)
            | (df["distance_nm"] < 0)
        ).sum()
    )

    # 8. Negative implied speed
    add_check(
        "Negative implied speeds",
        (df["implied_speed_knots"] < 0).sum()
    )

    # 9. Bearing range
    invalid_bearing = (
        df["initial_bearing"].notna()
        & (
            (df["initial_bearing"] < 0)
            | (df["initial_bearing"] >= 360)
        )
    )

    add_check(
        "Invalid movement bearings",
        invalid_bearing.sum()
    )

    # 10. Distance conversion consistency
    expected_nm = df["distance_km"] / 1.852

    add_check(
        "Distance conversion mismatch",
        (
            ~np.isclose(
                df["distance_nm"],
                expected_nm,
                rtol=1e-7,
                atol=1e-8
            )
        ).sum()
    )

    # 11. Implied speed consistency
    expected_speed = (
        df["distance_nm"]
        / df["elapsed_hours"].where(
            df["elapsed_hours"] > 0
        )
    )

    add_check(
        "Implied speed mismatch",
        (
            ~np.isclose(
                df["implied_speed_knots"],
                expected_speed,
                rtol=1e-7,
                atol=1e-8
            )
        ).sum()
    )

    # 12. Elapsed time consistency
    expected_seconds = (
        df["end_time_utc"]
        - df["start_time_utc"]
    ).dt.total_seconds()

    time_valid = (
        np.isclose(
            df["elapsed_seconds"],
            expected_seconds,
            rtol=0,
            atol=1e-6
        )
        & np.isclose(
            df["elapsed_minutes"],
            expected_seconds / 60,
            rtol=1e-7,
            atol=1e-8
        )
        & np.isclose(
            df["elapsed_hours"],
            expected_seconds / 3600,
            rtol=1e-7,
            atol=1e-8
        )
    )

    add_check(
        "Elapsed time mismatch",
        (~time_valid).sum()
    )

    # 13. Identical position identifiers
    add_check(
        "Identical start and end IDs",
        (
            df["start_position_id"]
            == df["end_position_id"]
        ).sum()
    )

    # 14. Calculation failures
    add_check(
        "Calculation failures",
        (
            df["calculation_status"] != "Success"
        ).sum()
    )

    # 15. Invalid confidence classification
    expected_confidence = np.select(
        [
            df["elapsed_minutes"] <= 0,
            df["elapsed_minutes"] <= 5,
            df["elapsed_minutes"] <= 60,
            df["elapsed_minutes"] <= 360,
            df["elapsed_minutes"] <= 1440,
        ],
        [
            "Invalid",
            "High",
            "Moderate",
            "Low",
            "Very Low",
        ],
        default="Discontinuous"
    )

    add_check(
        "Gap confidence mismatch",
        (
            df["gap_confidence"]
            != expected_confidence
        ).sum()
    )

    # 16. Non-finite movement metrics
    numeric_fields = [
        "distance_km",
        "distance_nm",
        "elapsed_seconds",
        "elapsed_minutes",
        "elapsed_hours",
        "implied_speed_knots",
    ]

    add_check(
        "Non-finite movement metrics",
        (
            ~np.isfinite(
                df[numeric_fields].to_numpy(
                    dtype=float
                )
            ).all(axis=1)
        ).sum()
    )

    return pd.DataFrame(results)


def print_validation_summary(results):

    print("\n" + "=" * 75)
    print("GVIS TRAJECTORY DATASET VALIDATION")
    print("=" * 75)

    print(results.to_string(index=False))

    passed = (
        results["status"] == "PASS"
    ).sum()

    failed = (
        results["status"] == "FAIL"
    ).sum()

    print("\nVALIDATION SUMMARY")
    print(f"Total checks: {len(results)}")
    print(f"Passed: {passed}")
    print(f"Failed: {failed}")

    if failed == 0:
        print("Overall status: PASSED")
    else:
        print("Overall status: FAILED")

    print("=" * 75)


def print_diagnostic_statistics(df):
    """Display additional trajectory quality indicators."""

    print("\nTRAJECTORY DIAGNOSTICS")

    print(
        f"Total segments: {len(df):,}"
    )

    print(
        f"Zero displacement segments: "
        f"{(df['distance_nm'] == 0).sum():,}"
    )

    print(
        f"Segments below 10 metres: "
        f"{(df['distance_km'] < 0.01).sum():,}"
    )

    print(
        f"Segments above 30 knots: "
        f"{(df['implied_speed_knots'] > 30).sum():,}"
    )

    print(
        f"Segments above 50 knots: "
        f"{(df['implied_speed_knots'] > 50).sum():,}"
    )

    print(
        f"Missing reported speed comparison: "
        f"{df['speed_difference_knots'].isna().sum():,}"
    )

    print("\nIMPLIED SPEED PERCENTILES")

    print(
        df["implied_speed_knots"].quantile(
            [0.25, 0.50, 0.75, 0.90, 0.95, 0.99, 1.0]
        ).round(4).to_string()
    )

    print("\nSEGMENT DISTANCE PERCENTILES (NM)")

    print(
        df["distance_nm"].quantile(
            [0.25, 0.50, 0.75, 0.90, 0.95, 0.99, 1.0]
        ).round(4).to_string()
    )


def main():

    df = load_latest_trajectory_file()

    results = validate_dataset(df)

    print_validation_summary(results)

    print_diagnostic_statistics(df)

    if (results["status"] == "FAIL").any():
        raise SystemExit(1)


if __name__ == "__main__":
    main()