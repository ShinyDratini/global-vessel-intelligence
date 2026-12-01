"""
Global Vessel Intelligence System (GVIS)

AIS data cleaning, validation and transformation module.
"""

import logging
from pathlib import Path

import pandas as pd
import numpy as np


BASE_DIR = Path(__file__).resolve().parents[2]
RAW_DIR = BASE_DIR / "data" / "raw"
PROCESSED_DIR = BASE_DIR / "data" / "processed"

logger = logging.getLogger(__name__)


REQUIRED_COLUMNS = [
    "received_at_utc",
    "mmsi",
    "ship_name",
    "latitude",
    "longitude",
    "speed_over_ground",
    "course_over_ground",
    "true_heading",
    "navigation_status",
    "rate_of_turn",
    "position_accuracy",
    "message_type"
]


# =====================================================
# 1. Vessel Movement Classification
# =====================================================

def classify_movement(speed):

    if pd.isna(speed):
        return "Unknown"

    if speed < 0.5:
        return "Stationary"

    if speed < 5:
        return "Slow Moving"

    if speed < 15:
        return "Cruising"

    return "High Speed"


# =====================================================
# 2. Navigation Consistency Assessment
# =====================================================

def assess_navigation_consistency(row):

    speed = row["speed_over_ground"]
    status = row["navigation_status"]

    if pd.isna(speed) or pd.isna(status):
        return "Insufficient Data"

    if status in [0, 8] and speed < 0.5:
        return "Underway but Stationary"

    if status == 1 and speed >= 0.5:
        return "Anchored but Moving"

    if status == 5 and speed >= 0.5:
        return "Moored but Moving"

    if status in [0, 1, 5, 8]:
        return "No Flag"

    return "Not Assessed"


# =====================================================
# 3. Main Transformation Function
# =====================================================

def transform_ais_data(df):

    df = df.copy()

    missing_columns = [
        col for col in REQUIRED_COLUMNS
        if col not in df.columns
    ]

    if missing_columns:
        raise ValueError(
            f"Missing required columns: {missing_columns}"
        )

    initial_count = len(df)

    # Standardise vessel identity
    df["mmsi"] = (
        df["mmsi"]
        .astype("string")
        .str.strip()
    )

    df["ship_name"] = (
        df["ship_name"]
        .astype("string")
        .str.strip()
        .replace("", pd.NA)
    )

    # Convert timestamps to UTC
    df["received_at_utc"] = pd.to_datetime(
        df["received_at_utc"],
        errors="coerce",
        utc=True,
        format="mixed"
    )

    # Convert numerical fields
    numeric_columns = [
        "latitude",
        "longitude",
        "speed_over_ground",
        "course_over_ground",
        "true_heading",
        "navigation_status",
        "rate_of_turn"
    ]

    for column in numeric_columns:

        df[column] = pd.to_numeric(
            df[column],
            errors="coerce"
        )

    # Validate mandatory fields
    valid_mask = (
        df["mmsi"].str.fullmatch(r"[0-9]{9}", na=False)
        & df["latitude"].between(-90, 90)
        & df["longitude"].between(-180, 180)
        & df["received_at_utc"].notna()
    )

    df = df.loc[valid_mask].copy()

    invalid_records = initial_count - len(df)

    # Clean unavailable or invalid speed
    df.loc[
        ~df["speed_over_ground"].between(0, 102.2),
        "speed_over_ground"
    ] = np.nan

    # Clean course over ground
    df.loc[
        ~df["course_over_ground"].between(
            0, 360, inclusive="left"
        ),
        "course_over_ground"
    ] = np.nan

    # Clean true heading
    df.loc[
        ~df["true_heading"].between(0, 359)
        | (df["true_heading"] % 1 != 0),
        "true_heading"
    ] = np.nan

    # Clean navigation status
    df.loc[
        ~df["navigation_status"].between(0, 15)
        | (df["navigation_status"] % 1 != 0),
        "navigation_status"
    ] = np.nan

    # Clean encoded AIS rate of turn
    df.loc[
        ~df["rate_of_turn"].between(-127, 127),
        "rate_of_turn"
    ] = np.nan

    # Standardise position accuracy
    accuracy_mapping = {
        "true": True,
        "false": False,
        "1": True,
        "0": False,
        "1.0": True,
        "0.0": False
    }

    df["position_accuracy"] = (
        df["position_accuracy"]
        .astype("string")
        .str.strip()
        .str.lower()
        .map(accuracy_mapping)
    )

    # Match MySQL coordinate precision
    df["latitude"] = df["latitude"].round(6)
    df["longitude"] = df["longitude"].round(6)

    # Match MySQL timestamp precision
    df["received_at_utc"] = (
        df["received_at_utc"].dt.floor("us")
    )

    # Remove duplicate position records
    before_duplicates = len(df)

    df = df.drop_duplicates(
        subset=[
            "mmsi",
            "received_at_utc",
            "latitude",
            "longitude"
        ]
    ).copy()

    duplicate_records = before_duplicates - len(df)

    # Classify vessel movement
    df["movement_status"] = (
        df["speed_over_ground"]
        .apply(classify_movement)
    )

    # Assess navigation consistency
    df["data_quality_flag"] = (
        df.apply(
            assess_navigation_consistency,
            axis=1
        )
        if not df.empty
        else pd.Series(dtype="object")
    )

    # Sort historical observations
    df = df.sort_values(
        ["mmsi", "received_at_utc"]
    ).reset_index(drop=True)

    # Transformation summary
    summary = {
        "records_received": initial_count,
        "invalid_records": invalid_records,
        "duplicate_records": duplicate_records,
        "records_retained": len(df),
        "unique_vessels": df["mmsi"].nunique()
    }

    return df, summary


# =====================================================
# 4. Process an Individual CSV File
# =====================================================

def process_csv(file_path):

    file_path = Path(file_path)

    df = pd.read_csv(
        file_path,
        dtype={"mmsi": str}
    )

    cleaned_df, summary = transform_ais_data(df)

    cleaned_df["source_file"] = file_path.name

    return cleaned_df, summary


# =====================================================
# 5. Test Transformation Pipeline
# =====================================================

def main():

    PROCESSED_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    csv_files = sorted(
        RAW_DIR.glob("ais_positions_*.csv"),
        key=lambda p: p.stat().st_mtime,
        reverse=True
    )

    if not csv_files:
        print("No raw AIS CSV files found.")
        return

    for file_path in csv_files:

        cleaned_df, summary = process_csv(file_path)

        if not cleaned_df.empty:
            break

    else:
        print("No valid AIS records found.")
        return

    output_file = (
        PROCESSED_DIR
        / f"cleaned_{file_path.name}"
    )

    cleaned_df.to_csv(
        output_file,
        index=False
    )

    print("=" * 60)
    print("GVIS AIS TRANSFORMATION REPORT")
    print("=" * 60)

    print(f"Source File       : {file_path.name}")

    print(
        f"Records Received  : "
        f"{summary['records_received']}"
    )

    print(
        f"Invalid Records   : "
        f"{summary['invalid_records']}"
    )

    print(
        f"Duplicate Records : "
        f"{summary['duplicate_records']}"
    )

    print(
        f"Records Retained  : "
        f"{summary['records_retained']}"
    )

    print(
        f"Unique Vessels    : "
        f"{summary['unique_vessels']}"
    )

    print("\nMovement Classification:")

    print(
        cleaned_df["movement_status"]
        .value_counts()
        .to_string()
    )

    print("\nNavigation Consistency:")

    print(
        cleaned_df["data_quality_flag"]
        .value_counts()
        .to_string()
    )

    print(f"\nOutput File: {output_file}")

    print("=" * 60)


if __name__ == "__main__":
    main()
