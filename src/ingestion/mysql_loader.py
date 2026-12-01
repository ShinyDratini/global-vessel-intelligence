"""
Global Vessel Intelligence System (GVIS)

Historical AIS CSV-to-MySQL ingestion pipeline.
"""

import logging
from pathlib import Path
from datetime import datetime, timezone

import pandas as pd

from src.database.connection import database_connection
from src.preprocessing.ais_transformer import process_csv
from src.ingestion.batch_operations import (
    batch_upsert_vessels,
    batch_insert_positions
)


BASE_DIR = Path(__file__).resolve().parents[2]
RAW_DIR = BASE_DIR / "data" / "raw"
LOG_DIR = BASE_DIR / "logs"

LOG_DIR.mkdir(parents=True, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    handlers=[
        logging.FileHandler(
            LOG_DIR / "mysql_ingestion.log",
            encoding="utf-8"
        ),
        logging.StreamHandler()
    ]
)

logger = logging.getLogger(__name__)


QUALITY_FLAGS = {
    "Underway but Stationary":
        "Vessel reports underway status but has low speed.",

    "Anchored but Moving":
        "Vessel reports anchored status but is moving.",

    "Moored but Moving":
        "Vessel reports moored status but is moving."
}


# =====================================================
# 1. Utility Functions
# =====================================================

def utc_now():

    return datetime.now(
        timezone.utc
    ).replace(tzinfo=None)


def nullable(value):

    if pd.isna(value):
        return None

    if hasattr(value, "item"):
        return value.item()

    return value


def mysql_datetime(value):

    timestamp = pd.Timestamp(value)

    if timestamp.tzinfo is not None:
        timestamp = (
            timestamp
            .tz_convert("UTC")
            .tz_localize(None)
        )

    return timestamp.to_pydatetime()


# =====================================================
# 2. Insert or Update Vessel Master Records
# =====================================================

def upsert_vessels(cursor, df):

    query = """
        INSERT INTO vessels (
            mmsi,
            ship_name,
            first_seen_utc,
            last_seen_utc
        )
        VALUES (%s, %s, %s, %s)
        ON DUPLICATE KEY UPDATE

            ship_name = CASE
                WHEN %s >= last_seen_utc
                THEN COALESCE(%s, ship_name)
                ELSE COALESCE(ship_name, %s)
            END,

            first_seen_utc = LEAST(
                first_seen_utc, %s
            ),

            last_seen_utc = GREATEST(
                last_seen_utc, %s
            )
    """

    records = []

    for mmsi, group in df.groupby("mmsi"):

        group = group.sort_values(
            "received_at_utc"
        )

        names = group["ship_name"].dropna()

        ship_name = (
            str(names.iloc[-1])[:120]
            if not names.empty
            else None
        )

        first_seen = mysql_datetime(
            group["received_at_utc"].min()
        )

        last_seen = mysql_datetime(
            group["received_at_utc"].max()
        )

        records.append((
            str(mmsi),
            ship_name,
            first_seen,
            last_seen,
            last_seen,
            ship_name,
            ship_name,
            first_seen,
            last_seen
        ))

    if records:
        for record in records:
            cursor.execute(query, record)

    return len(records)


# =====================================================
# 3. Insert Historical AIS Positions
# =====================================================

def insert_positions(cursor, df):

    query = """
        INSERT INTO ais_positions (
            mmsi,
            received_at_utc,
            latitude,
            longitude,
            speed_over_ground,
            course_over_ground,
            true_heading,
            navigation_status,
            rate_of_turn,
            position_accuracy,
            message_type,
            movement_status,
            source_file
        )
        VALUES (
            %s, %s, %s, %s, %s,
            %s, %s, %s, %s, %s,
            %s, %s, %s
        )
    """

    records_inserted = 0
    records_skipped = 0
    flags_inserted = 0

    for row in df.to_dict("records"):

        timestamp = mysql_datetime(
            row["received_at_utc"]
        )

        position_key = (
            str(row["mmsi"]),
            timestamp,
            float(row["latitude"]),
            float(row["longitude"])
        )

        # Check whether this observation already exists

        cursor.execute(
            """
            SELECT position_id
            FROM ais_positions
            WHERE mmsi = %s
              AND received_at_utc = %s
              AND latitude = %s
              AND longitude = %s
            """,
            position_key
        )

        existing_position = cursor.fetchone()

        if existing_position:

            records_skipped += 1
            continue

        heading = nullable(row["true_heading"])
        status = nullable(row["navigation_status"])

        values = (
            str(row["mmsi"]),
            timestamp,
            float(row["latitude"]),
            float(row["longitude"]),
            nullable(row["speed_over_ground"]),
            nullable(row["course_over_ground"]),
            int(heading) if heading is not None else None,
            int(status) if status is not None else None,
            nullable(row["rate_of_turn"]),
            nullable(row["position_accuracy"]),
            nullable(row["message_type"]),
            row["movement_status"],
            row["source_file"]
        )

        cursor.execute(query, values)

        position_id = cursor.lastrowid

        records_inserted += 1

        # Insert potential navigation inconsistencies

        flag = row["data_quality_flag"]

        if flag in QUALITY_FLAGS:

            cursor.execute(
                """
                INSERT INTO data_quality_flags (
                    position_id,
                    flag_type,
                    flag_description,
                    severity
                )
                VALUES (%s, %s, %s, %s)
                """,
                (
                    position_id,
                    flag,
                    QUALITY_FLAGS[flag],
                    "WARNING"
                )
            )

            flags_inserted += 1

    return {
        "records_inserted": records_inserted,
        "records_skipped": records_skipped,
        "flags_inserted": flags_inserted
    }


# =====================================================
# 4. Ingestion Audit Logging
# =====================================================

def write_ingestion_log(
    cursor,
    source_file,
    started_at,
    processed,
    inserted,
    skipped,
    failed,
    status,
    error_message=None
):

    cursor.execute(
        """
        INSERT INTO ingestion_logs (
            source_file,
            source_type,
            started_at_utc,
            completed_at_utc,
            records_processed,
            records_inserted,
            records_skipped,
            records_failed,
            execution_status,
            error_message
        )
        VALUES (
            %s, %s, %s, %s, %s,
            %s, %s, %s, %s, %s
        )
        """,
        (
            source_file,
            "CSV",
            started_at,
            utc_now(),
            processed,
            inserted,
            skipped,
            failed,
            status,
            error_message
        )
    )


# =====================================================
# 5. Main CSV Ingestion Function
# =====================================================

def load_csv(file_path):

    file_path = Path(file_path)

    started_at = utc_now()

    summary = None

    logger.info(
        "Processing file: %s",
        file_path.name
    )

    try:

        df, summary = process_csv(file_path)

        with database_connection() as connection:

            cursor = connection.cursor()

            try:

                vessels_processed = batch_upsert_vessels(
                    cursor,
                    df
                )

                result = batch_insert_positions(
                    cursor,
                    df
                )

                total_skipped = (
                    result["records_skipped"]
                    + summary["duplicate_records"]
                )

                write_ingestion_log(
                    cursor=cursor,
                    source_file=file_path.name,
                    started_at=started_at,
                    processed=summary["records_received"],
                    inserted=result["records_inserted"],
                    skipped=total_skipped,
                    failed=summary["invalid_records"],
                    status="SUCCESS"
                )

            finally:
                cursor.close()

        logger.info(
            "Successfully processed %s",
            file_path.name
        )

        return {
            "source_file": file_path.name,
            "records_received":
                summary["records_received"],
            "invalid_records":
                summary["invalid_records"],
            "vessels_processed":
                vessels_processed,
            "records_inserted":
                result["records_inserted"],
            "records_skipped":
                total_skipped,
            "flags_inserted":
                result["flags_inserted"]
        }

    except Exception as error:

        logger.exception(
            "Ingestion failed: %s",
            file_path.name
        )

        # Record failure using a separate transaction

        try:

            with database_connection() as connection:

                cursor = connection.cursor()

                try:

                    processed = (
                        summary["records_received"]
                        if summary is not None
                        else 0
                    )

                    write_ingestion_log(
                        cursor=cursor,
                        source_file=file_path.name,
                        started_at=started_at,
                        processed=processed,
                        inserted=0,
                        skipped=0,
                        failed=processed,
                        status="FAILED",
                        error_message=str(error)
                    )

                finally:
                    cursor.close()

        except Exception:

            logger.exception(
                "Unable to write database audit log."
            )

        raise


# =====================================================
# 6. Run Historical Ingestion
# =====================================================

def main():

    csv_files = sorted(
        RAW_DIR.glob("ais_positions_*.csv"),
        key=lambda p: p.stat().st_mtime,
        reverse=True
    )

    if not csv_files:

        print("No AIS CSV files found.")
        return

    # Phase 2.5: import the latest non-empty CSV

    selected_file = None

    for file_path in csv_files:

        preview = pd.read_csv(
            file_path,
            nrows=1
        )

        if not preview.empty:

            selected_file = file_path
            break

    if selected_file is None:

        print("No non-empty AIS CSV files found.")
        return

    result = load_csv(selected_file)

    print("\n" + "=" * 60)
    print("GVIS MYSQL INGESTION REPORT")
    print("=" * 60)

    print(
        f"Source File       : "
        f"{result['source_file']}"
    )

    print(
        f"Records Received  : "
        f"{result['records_received']}"
    )

    print(
        f"Invalid Records   : "
        f"{result['invalid_records']}"
    )

    print(
        f"Vessels Processed : "
        f"{result['vessels_processed']}"
    )

    print(
        f"Positions Inserted: "
        f"{result['records_inserted']}"
    )

    print(
        f"Records Skipped   : "
        f"{result['records_skipped']}"
    )

    print(
        f"Quality Flags     : "
        f"{result['flags_inserted']}"
    )

    print("Execution Status  : SUCCESS")
    print("=" * 60)


if __name__ == "__main__":
    main()
