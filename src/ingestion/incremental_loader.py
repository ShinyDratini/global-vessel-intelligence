"""
Global Vessel Intelligence System (GVIS)

Automated incremental AIS ingestion pipeline.
"""

import logging
from pathlib import Path
from time import perf_counter

import pandas as pd

from src.ingestion.file_registry import (
    get_file_metadata,
    is_file_processed,
    register_file
)

from src.ingestion.mysql_loader import load_csv


BASE_DIR = Path(__file__).resolve().parents[2]
RAW_DIR = BASE_DIR / "data" / "raw"
LOG_DIR = BASE_DIR / "logs"

LOG_DIR.mkdir(parents=True, exist_ok=True)


logger = logging.getLogger(__name__)


# =====================================================
# 1. Discover Available AIS Files
# =====================================================

def discover_files():

    return sorted(
        RAW_DIR.glob("ais_positions_*.csv")
    )


# =====================================================
# 2. Process Individual AIS File
# =====================================================

def process_file(file_path):

    metadata = get_file_metadata(file_path)

    file_name = metadata["file_name"]

    logger.info("Checking file: %s", file_name)

    # Check whether the file has already been imported

    if is_file_processed(metadata["file_hash"]):

        logger.info(
            "Previously processed file skipped: %s",
            file_name
        )

        return {
            "file_name": file_name,
            "status": "SKIPPED",
            "records_received": 0,
            "records_inserted": 0,
            "records_skipped": 0,
            "records_failed": 0,
            "flags_inserted": 0
        }

    # Check for header-only CSV files

    preview = pd.read_csv(
        file_path,
        nrows=1
    )

    if preview.empty:

        logger.warning(
            "Empty AIS file skipped: %s",
            file_name
        )

        return {
            "file_name": file_name,
            "status": "EMPTY",
            "records_received": 0,
            "records_inserted": 0,
            "records_skipped": 0,
            "records_failed": 0,
            "flags_inserted": 0
        }

    # Execute the existing batch ingestion pipeline

    try:

        result = load_csv(file_path)

    except Exception as error:

        logger.exception(
            "File ingestion failed: %s",
            file_name
        )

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

        return {
            "file_name": file_name,
            "status": "FAILED",
            "records_received": 0,
            "records_inserted": 0,
            "records_skipped": 0,
            "records_failed": 0,
            "flags_inserted": 0
        }

    # Register the successful database import

    try:

        register_file(
            metadata=metadata,
            records_received=result["records_received"],
            records_inserted=result["records_inserted"],
            records_skipped=result["records_skipped"],
            records_failed=result["invalid_records"],
            status="SUCCESS"
        )

        status = "SUCCESS"

    except Exception:

        logger.exception(
            "Data committed but registry update failed: %s",
            file_name
        )

        status = "REGISTRY_ERROR"

    return {
        "file_name": file_name,
        "status": status,
        "records_received": result["records_received"],
        "records_inserted": result["records_inserted"],
        "records_skipped": result["records_skipped"],
        "records_failed": result["invalid_records"],
        "flags_inserted": result["flags_inserted"]
    }


# =====================================================
# 3. Execute Incremental Ingestion
# =====================================================

def run_incremental_ingestion():

    start_time = perf_counter()

    files = discover_files()

    results = []

    logger.info(
        "Discovered %s AIS CSV files.",
        len(files)
    )

    for file_path in files:

        try:

            result = process_file(file_path)

        except Exception:

            logger.exception(
                "Unable to process file: %s",
                file_path.name
            )

            result = {
                "file_name": file_path.name,
                "status": "FAILED",
                "records_received": 0,
                "records_inserted": 0,
                "records_skipped": 0,
                "records_failed": 0,
                "flags_inserted": 0
            }

        results.append(result)

    elapsed_time = perf_counter() - start_time

    return results, elapsed_time


# =====================================================
# 4. Generate Ingestion Summary
# =====================================================

def print_summary(results, elapsed_time):

    total_files = len(results)

    successful_files = sum(
        r["status"] == "SUCCESS"
        for r in results
    )

    skipped_files = sum(
        r["status"] == "SKIPPED"
        for r in results
    )

    empty_files = sum(
        r["status"] == "EMPTY"
        for r in results
    )

    failed_files = sum(
        r["status"] == "FAILED"
        for r in results
    )

    registry_errors = sum(
        r["status"] == "REGISTRY_ERROR"
        for r in results
    )

    total_received = sum(
        r["records_received"]
        for r in results
    )

    total_inserted = sum(
        r["records_inserted"]
        for r in results
    )

    total_skipped = sum(
        r["records_skipped"]
        for r in results
    )

    total_rejected = sum(
        r["records_failed"]
        for r in results
    )

    total_flags = sum(
        r["flags_inserted"]
        for r in results
    )

    print("\n" + "=" * 65)
    print("GVIS INCREMENTAL INGESTION REPORT")
    print("=" * 65)

    print("\nFILE PROCESSING SUMMARY")
    print("-" * 65)

    print(f"Files Discovered  : {total_files}")
    print(f"Successful Files  : {successful_files}")
    print(f"Skipped Files     : {skipped_files}")
    print(f"Empty Files       : {empty_files}")
    print(f"Failed Files      : {failed_files}")
    print(f"Registry Errors   : {registry_errors}")

    print("\nRECORD PROCESSING SUMMARY")
    print("-" * 65)

    print(f"Records Received  : {total_received:,}")
    print(f"Positions Inserted: {total_inserted:,}")
    print(f"Records Skipped   : {total_skipped:,}")
    print(f"Records Rejected  : {total_rejected:,}")
    print(f"Quality Flags     : {total_flags:,}")

    print("\nFILE DETAILS")
    print("-" * 65)

    for result in results:

        print(
            f"{result['status']:15} | "
            f"{result['file_name']}"
        )

    print("\n" + "-" * 65)

    print(
        f"Execution Time    : "
        f"{elapsed_time:.2f} seconds"
    )

    if failed_files or registry_errors:

        print("Execution Status  : COMPLETED WITH ERRORS")

    else:

        print("Execution Status  : SUCCESS")

    print("=" * 65)


# =====================================================
# 5. Main Entry Point
# =====================================================

def main():

    results, elapsed_time = (
        run_incremental_ingestion()
    )

    print_summary(results, elapsed_time)

    if any(
        r["status"] in ("FAILED", "REGISTRY_ERROR")
        for r in results
    ):

        raise SystemExit(1)


if __name__ == "__main__":

    main()
