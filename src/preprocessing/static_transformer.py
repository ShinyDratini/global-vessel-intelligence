"""
Global Vessel Intelligence System (GVIS)

Static and voyage-related AIS data transformation.
"""

from pathlib import Path
from datetime import datetime, timedelta, timezone

import pandas as pd
import numpy as np


BASE_DIR = Path(__file__).resolve().parents[2]

RAW_DIR = BASE_DIR / "data" / "raw"
PROCESSED_DIR = BASE_DIR / "data" / "processed"


REQUIRED_COLUMNS = [
    "received_at_utc",
    "mmsi",
    "imo_number",
    "ship_name",
    "call_sign",
    "ship_type",
    "dimension_to_bow",
    "dimension_to_stern",
    "dimension_to_port",
    "dimension_to_starboard",
    "draught",
    "destination",
    "eta_month",
    "eta_day",
    "eta_hour",
    "eta_minute",
    "message_type"
]


# =====================================================
# 1. Clean AIS Text Fields
# =====================================================

def clean_text(value):

    if pd.isna(value):
        return None

    value = str(value)

    value = value.replace("@", " ")

    value = " ".join(value.split())

    value = value.upper()

    if value in ["", "N/A", "UNKNOWN", "NONE"]:
        return None

    return value


# =====================================================
# 2. Validate IMO Number
# =====================================================

def validate_imo(value):

    if pd.isna(value):
        return None

    value = str(value).strip()

    if value.endswith(".0"):
        value = value[:-2]

    if len(value) != 7 or not value.isdigit():
        return None

    if value == "0000000":
        return None

    checksum = sum(
        int(value[i]) * (7 - i)
        for i in range(6)
    ) % 10

    if checksum != int(value[-1]):
        return None

    return value


# =====================================================
# 3. Validate and Infer Reported ETA
# =====================================================

def infer_eta(row):

    fields = [
        row["eta_month"],
        row["eta_day"],
        row["eta_hour"],
        row["eta_minute"]
    ]

    if any(pd.isna(value) for value in fields):
        return pd.NaT

    if any(value % 1 != 0 for value in fields):
        return pd.NaT

    month, day, hour, minute = map(int, fields)

    if not (
        1 <= month <= 12
        and 1 <= day <= 31
        and 0 <= hour <= 23
        and 0 <= minute <= 59
    ):
        return pd.NaT

    received_at = row["received_at_utc"]

    if pd.isna(received_at):
        return pd.NaT

    candidates = []

    for year in [
        received_at.year - 1,
        received_at.year,
        received_at.year + 1
    ]:

        try:

            candidate = datetime(
                year,
                month,
                day,
                hour,
                minute,
                tzinfo=timezone.utc
            )

            candidates.append(candidate)

        except ValueError:

            continue

    if not candidates:
        return pd.NaT

    eta = min(
        candidates,
        key=lambda candidate: abs(
            candidate - received_at
        )
    )

    # Reject implausibly distant ETA values

    difference = eta - received_at

    if difference < timedelta(days=-7):
        return pd.NaT

    if difference > timedelta(days=180):
        return pd.NaT

    return pd.Timestamp(eta)


# =====================================================
# 4. Transform Static AIS Data
# =====================================================

def transform_static_data(df):

    df = df.copy()

    missing_columns = [
        column
        for column in REQUIRED_COLUMNS
        if column not in df.columns
    ]

    if missing_columns:

        raise ValueError(
            f"Missing required columns: "
            f"{missing_columns}"
        )

    initial_count = len(df)

    # Validate vessel identity

    df["mmsi"] = (
        df["mmsi"]
        .astype("string")
        .str.strip()
    )

    df["received_at_utc"] = pd.to_datetime(
        df["received_at_utc"],
        errors="coerce",
        utc=True,
        format="mixed"
    )

    valid_mask = (
        df["mmsi"].str.fullmatch(
            r"[0-9]{9}",
            na=False
        )
        & df["received_at_utc"].notna()
    )

    df = df.loc[valid_mask].copy()

    invalid_records = initial_count - len(df)

    # Clean text fields

    text_columns = [
        "ship_name",
        "call_sign",
        "destination"
    ]

    for column in text_columns:

        df[column] = df[column].apply(
            clean_text
        )

    # Validate IMO numbers

    df["imo_number"] = df["imo_number"].apply(
        validate_imo
    )

    # Convert numerical fields

    numeric_columns = [
        "ship_type",
        "dimension_to_bow",
        "dimension_to_stern",
        "dimension_to_port",
        "dimension_to_starboard",
        "draught",
        "eta_month",
        "eta_day",
        "eta_hour",
        "eta_minute"
    ]

    for column in numeric_columns:

        df[column] = pd.to_numeric(
            df[column],
            errors="coerce"
        )

    # Validate vessel type

    df.loc[
        ~df["ship_type"].between(1, 99)
        | (df["ship_type"] % 1 != 0),
        "ship_type"
    ] = np.nan

    # Validate vessel dimensions

    dimension_limits = {
        "dimension_to_bow": 511,
        "dimension_to_stern": 511,
        "dimension_to_port": 63,
        "dimension_to_starboard": 63
    }

    for column, maximum in dimension_limits.items():

        df.loc[
            ~df[column].between(1, maximum)
            | (df[column] % 1 != 0),
            column
        ] = np.nan

    # Validate reported draught

    df.loc[
        ~df["draught"].between(0.1, 25.5),
        "draught"
    ] = np.nan

    # Calculate vessel dimensions

    df["vessel_length_m"] = (
        df["dimension_to_bow"]
        + df["dimension_to_stern"]
    )

    df["vessel_beam_m"] = (
        df["dimension_to_port"]
        + df["dimension_to_starboard"]
    )

    # Infer reported ETA

    if not df.empty:

        df["reported_eta_utc"] = pd.to_datetime(
            df.apply(infer_eta, axis=1),
            errors="coerce",
            utc=True
        )

    else:

        df["reported_eta_utc"] = pd.Series(
            dtype="datetime64[ns, UTC]"
        )

    # Standardise timestamp precision

    df["received_at_utc"] = (
        df["received_at_utc"].dt.floor("us")
    )

    # Remove identical observations

    before_duplicates = len(df)

    df = df.drop_duplicates().copy()

    duplicate_records = (
        before_duplicates - len(df)
    )

    df = df.sort_values(
        ["mmsi", "received_at_utc"]
    ).reset_index(drop=True)

    summary = {
        "records_received": initial_count,
        "invalid_records": invalid_records,
        "duplicate_records": duplicate_records,
        "records_retained": len(df),
        "unique_vessels": df["mmsi"].nunique()
    }

    return df, summary


# =====================================================
# 5. Process Static CSV File
# =====================================================

def process_static_csv(file_path):

    file_path = Path(file_path)

    df = pd.read_csv(
        file_path,
        dtype={
            "mmsi": str,
            "imo_number": str
        }
    )

    cleaned_df, summary = transform_static_data(
        df
    )

    cleaned_df["source_file"] = file_path.name

    return cleaned_df, summary


# =====================================================
# 6. Data Completeness Report
# =====================================================

def print_completeness(df):

    columns = [
        "imo_number",
        "ship_name",
        "call_sign",
        "ship_type",
        "vessel_length_m",
        "vessel_beam_m",
        "draught",
        "destination",
        "reported_eta_utc"
    ]

    print("\nDATA COMPLETENESS")
    print("-" * 60)

    for column in columns:

        available = df[column].notna().sum()

        percentage = (
            available / len(df) * 100
            if len(df) > 0
            else 0
        )

        print(
            f"{column:22}: "
            f"{available:5} / {len(df):5} "
            f"({percentage:6.2f}%)"
        )


# =====================================================
# 7. Main Execution
# =====================================================

def main():

    PROCESSED_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    csv_files = sorted(
        RAW_DIR.glob("ais_static_*.csv"),
        key=lambda p: p.stat().st_mtime,
        reverse=True
    )

    if not csv_files:

        print("No static AIS CSV files found.")
        return

    for file_path in csv_files:

        cleaned_df, summary = (
            process_static_csv(file_path)
        )

        if not cleaned_df.empty:
            break

    else:

        print("No valid static AIS records found.")
        return

    output_file = PROCESSED_DIR / (
        f"cleaned_{file_path.name}"
    )

    cleaned_df.to_csv(
        output_file,
        index=False
    )

    print("\n" + "=" * 60)
    print("GVIS STATIC AIS TRANSFORMATION REPORT")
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

    print_completeness(cleaned_df)

    print("\nVESSEL DIMENSION STATISTICS")
    print("-" * 60)

    print(
        cleaned_df[
            [
                "vessel_length_m",
                "vessel_beam_m",
                "draught"
            ]
        ].describe().round(2)
    )

    print("\nSHIP TYPE DISTRIBUTION")
    print("-" * 60)

    print(
        cleaned_df["ship_type"].value_counts(
            dropna=False
        )
    )

    print(f"\nOutput File: {output_file}")

    print("=" * 60)


if __name__ == "__main__":

    main()
