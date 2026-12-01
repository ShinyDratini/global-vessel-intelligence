"""
Global Vessel Intelligence System (GVIS)

Incremental static AIS ingestion pipeline.
"""

import logging
from pathlib import Path
from time import perf_counter

from src.database.connection import database_connection

from src.preprocessing.static_transformer import (
    process_static_csv
)

from src.ingestion.batch_operations import (
    batch_upsert_vessels,
    chunk_records,
    nullable,
    mysql_datetime
)

from src.ingestion.file_registry import (
    get_file_metadata,
    is_file_processed,
    register_file
)

from src.ingestion.mysql_loader import (
    utc_now,
    write_ingestion_log
)


# =====================================================
# 1. Configuration
# =====================================================

BASE_DIR = Path(__file__).resolve().parents[2]

RAW_DIR = BASE_DIR / "data" / "raw"

logger = logging.getLogger(__name__)


# =====================================================
# 2. Utility Functions
# =====================================================

def nullable_int(value):

    value = nullable(value)

    return int(value) if value is not None else None


def nullable_text(value, maximum_length):

    value = nullable(value)

    if value is None:
        return None

    return str(value)[:maximum_length]


def nullable_datetime(value):

    value = nullable(value)

    if value is None:
        return None

    return mysql_datetime(value)


def static_key(row):

    return (
        str(row["mmsi"]),
        mysql_datetime(row["received_at_utc"])
    )


# =====================================================
# 3. Find Existing Static Observations
# =====================================================

def fetch_existing_static(cursor, keys):

    existing = set()

    for batch in chunk_records(keys):

        placeholders = ", ".join(
            ["(%s, %s)"] * len(batch)
        )

        query = f"""
            SELECT
                mmsi,
                received_at_utc
            FROM vessel_static_data
            WHERE (
                mmsi,
                received_at_utc
            ) IN ({placeholders})
        """

        parameters = tuple(
            value
            for key in batch
            for value in key
        )

        cursor.execute(query, parameters)

        existing.update(
            (str(row[0]), row[1])
            for row in cursor.fetchall()
        )

    return existing


# =====================================================
# 4. Prepare Static Records
# =====================================================

def prepare_static_record(row):

    return (
        str(row["mmsi"]),

        nullable_text(row["imo_number"], 7),

        nullable_text(row["ship_name"], 120),

        nullable_text(row["call_sign"], 20),

        nullable_int(row["ship_type"]),

        nullable_int(row["dimension_to_bow"]),

        nullable_int(row["dimension_to_stern"]),

        nullable_int(row["dimension_to_port"]),

        nullable_int(row["dimension_to_starboard"]),

        nullable(row["draught"]),

        nullable_text(row["destination"], 120),

        nullable_datetime(row["reported_eta_utc"]),

        mysql_datetime(row["received_at_utc"]),

        row["source_file"]
    )


# =====================================================
# 5. Batch Insert Static Observations
# =====================================================

def insert_static_records(cursor, df):

    rows = df.to_dict("records")

    keys = [
        static_key(row)
        for row in rows
    ]

    existing = fetch_existing_static(
        cursor,
        keys
    )

    records = []

    records_skipped = 0

    for row in rows:

        key = static_key(row)

        if key in existing:

            records_skipped += 1
            continue

        records.append(
            prepare_static_record(row)
        )

        existing.add(key)

    query = """
        INSERT INTO vessel_static_data (
            mmsi,
            imo_number,
            ship_name,
            call_sign,
            ship_type,
            dimension_to_bow,
            dimension_to_stern,
            dimension_to_port,
            dimension_to_starboard,
            draught,
            destination,
            reported_eta_utc,
            received_at_utc,
            source_file
        )
        VALUES (
            %s, %s, %s, %s, %s,
            %s, %s, %s, %s, %s,
            %s, %s, %s, %s
        )
    """

    records_inserted = 0

    for batch in chunk_records(records):

        cursor.executemany(query, batch)

        records_inserted += cursor.rowcount

    return records_inserted, records_skipped


# =====================================================
# 6. Load Static CSV into MySQL
# =====================================================

def load_static_csv(file_path):

    started_at = utc_now()

    summary = None

    try:

        df, summary = process_static_csv(
            file_path
        )

        with database_connection() as connection:

            cursor = connection.cursor()

            try:

                vessels_processed = (
                    batch_upsert_vessels(
                        cursor,
                        df
                    )
                )

                inserted, skipped = (
                    insert_static_records(
                        cursor,
                        df
                    )
                )

                total_skipped = (
                    skipped
                    + summary["duplicate_records"]
                )

                write_ingestion_log(
                    cursor=cursor,
                    source_file=file_path.name,
                    started_at=started_at,
                    processed=summary["records_received"],
                    inserted=inserted,
                    skipped=total_skipped,
                    failed=summary["invalid_records"],
                    status="SUCCESS"
                )

            finally:

                cursor.close()

        return {
            "records_received":
                summary["records_received"],

            "records_inserted":
                inserted,

            "records_skipped":
                total_skipped,

            "records_failed":
                summary["invalid_records"],

            "vessels_processed":
                vessels_processed
        }

    except Exception as error:

        logger.exception(
            "Static ingestion failed: %s",
            file_path.name
        )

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
                "Unable to write ingestion audit log."
            )

        raise


# =====================================================
# 7. Incremental File Processing
# =====================================================

def process_file(file_path):

    metadata = get_file_metadata(file_path)

    if is_file_processed(metadata["file_hash"]):

        print(f"SKIPPED | {file_path.name}")

        return "SKIPPED", 0

    try:

        result = load_static_csv(file_path)

    except Exception as error:

        try:

            register_file(
                metadata=metadata,
                status="FAILED",
                error_message=str(error)
            )

        except Exception:

            logger.exception(
                "Unable to register failed file."
            )

        print(f"FAILED | {file_path.name}")

        return "FAILED", 0

    try:

        register_file(
            metadata=metadata,
            records_received=result["records_received"],
            records_inserted=result["records_inserted"],
            records_skipped=result["records_skipped"],
            records_failed=result["records_failed"],
            status="SUCCESS"
        )

    except Exception:

        logger.exception(
            "Static data committed but registry failed."
        )

        return (
            "REGISTRY_ERROR",
            result["records_inserted"]
        )

    print("\n" + "-" * 60)

    print(f"Source File       : {file_path.name}")

    print(
        f"Records Received  : "
        f"{result['records_received']}"
    )

    print(
        f"Records Inserted  : "
        f"{result['records_inserted']}"
    )

    print(
        f"Records Skipped   : "
        f"{result['records_skipped']}"
    )

    print(
        f"Records Rejected  : "
        f"{result['records_failed']}"
    )

    print(
        f"Vessels Processed : "
        f"{result['vessels_processed']}"
    )

    print("Execution Status  : SUCCESS")

    return "SUCCESS", result["records_inserted"]


# =====================================================
# 8. Main Execution
# =====================================================

def main():

    start_time = perf_counter()

    files = sorted(
        RAW_DIR.glob("ais_static_*.csv")
    )

    results = []

    total_inserted = 0

    print("=" * 60)
    print("GVIS STATIC AIS INGESTION")
    print("=" * 60)

    for file_path in files:

        try:

            status, inserted = process_file(
                file_path
            )

        except Exception:

            logger.exception(
                "Unable to process %s",
                file_path.name
            )

            status, inserted = "FAILED", 0

        results.append(status)

        total_inserted += inserted

    print("\n" + "=" * 60)
    print("STATIC INGESTION SUMMARY")
    print("=" * 60)

    print(f"Files Discovered  : {len(files)}")

    print(
        f"Successful Files  : "
        f"{results.count('SUCCESS')}"
    )

    print(
        f"Skipped Files     : "
        f"{results.count('SKIPPED')}"
    )

    print(
        f"Failed Files      : "
        f"{results.count('FAILED')}"
    )

    print(
        f"Registry Errors   : "
        f"{results.count('REGISTRY_ERROR')}"
    )

    print(
        f"Records Inserted  : "
        f"{total_inserted}"
    )

    print(
        f"Execution Time    : "
        f"{perf_counter() - start_time:.2f} seconds"
    )

    has_errors = any(
        status in ("FAILED", "REGISTRY_ERROR")
        for status in results
    )

    print(
        "Execution Status  : "
        + (
            "COMPLETED WITH ERRORS"
            if has_errors
            else "SUCCESS"
        )
    )

    print("=" * 60)

    if has_errors:

        raise SystemExit(1)


if __name__ == "__main__":

    main()
