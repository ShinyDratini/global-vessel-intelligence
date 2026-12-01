"""
Global Vessel Intelligence System (GVIS)

File fingerprinting and incremental ingestion registry.
"""

import hashlib
from pathlib import Path
from datetime import datetime, timezone

from src.database.connection import database_connection


BASE_DIR = Path(__file__).resolve().parents[2]
RAW_DIR = BASE_DIR / "data" / "raw"


# =====================================================
# 1. Generate SHA-256 File Fingerprint
# =====================================================

def calculate_file_hash(file_path):

    file_path = Path(file_path)

    sha256 = hashlib.sha256()

    with open(file_path, "rb") as file:

        for chunk in iter(
            lambda: file.read(65536),
            b""
        ):

            sha256.update(chunk)

    return sha256.hexdigest()


# =====================================================
# 2. Retrieve File Metadata
# =====================================================

def get_file_metadata(file_path):

    file_path = Path(file_path)

    return {
        "file_name": file_path.name,
        "file_hash": calculate_file_hash(file_path),
        "file_size_bytes": file_path.stat().st_size
    }


# =====================================================
# 3. Check File Processing Status
# =====================================================

def is_file_processed(file_hash):

    with database_connection() as connection:

        cursor = connection.cursor()

        try:

            cursor.execute(
                """
                SELECT processing_status
                FROM processed_files
                WHERE file_hash = %s
                """,
                (file_hash,)
            )

            result = cursor.fetchone()

            return (
                result is not None
                and result[0] == "SUCCESS"
            )

        finally:
            cursor.close()


# =====================================================
# 4. Register File Processing Results
# =====================================================

def register_file(
    metadata,
    records_received=0,
    records_inserted=0,
    records_skipped=0,
    records_failed=0,
    status="SUCCESS",
    error_message=None
):

    now = datetime.now(
        timezone.utc
    ).replace(tzinfo=None)

    query = """
        INSERT INTO processed_files (
            file_name,
            file_hash,
            file_size_bytes,
            records_received,
            records_inserted,
            records_skipped,
            records_failed,
            processing_status,
            first_processed_at_utc,
            last_processed_at_utc,
            error_message
        )
        VALUES (
            %s, %s, %s, %s, %s,
            %s, %s, %s, %s, %s, %s
        )
        ON DUPLICATE KEY UPDATE

            file_name = %s,
            records_received = %s,
            records_inserted = %s,
            records_skipped = %s,
            records_failed = %s,
            processing_status = %s,
            last_processed_at_utc = %s,
            error_message = %s
    """

    values = (
        metadata["file_name"],
        metadata["file_hash"],
        metadata["file_size_bytes"],
        records_received,
        records_inserted,
        records_skipped,
        records_failed,
        status,
        now,
        now,
        error_message,

        metadata["file_name"],
        records_received,
        records_inserted,
        records_skipped,
        records_failed,
        status,
        now,
        error_message
    )

    with database_connection() as connection:

        cursor = connection.cursor()

        try:
            cursor.execute(query, values)

        finally:
            cursor.close()


# =====================================================
# 5. Discover Pending AIS Files
# =====================================================

def discover_pending_files():

    csv_files = sorted(
        RAW_DIR.glob("ais_positions_*.csv")
    )

    pending_files = []

    for file_path in csv_files:

        metadata = get_file_metadata(file_path)

        if not is_file_processed(
            metadata["file_hash"]
        ):

            pending_files.append(file_path)

    return pending_files


# =====================================================
# 6. Test File Registry
# =====================================================

def main():

    csv_files = sorted(
        RAW_DIR.glob("ais_positions_*.csv")
    )

    pending_count = 0
    processed_count = 0

    print("=" * 65)
    print("GVIS FILE REGISTRY REPORT")
    print("=" * 65)

    for file_path in csv_files:

        metadata = get_file_metadata(file_path)

        processed = is_file_processed(
            metadata["file_hash"]
        )

        if processed:

            status = "PROCESSED"
            processed_count += 1

        else:

            status = "PENDING"
            pending_count += 1

        print(f"\nFile   : {metadata['file_name']}")
        print(f"Size   : {metadata['file_size_bytes']:,} bytes")
        print(f"SHA256 : {metadata['file_hash']}")
        print(f"Status : {status}")

    print("\n" + "-" * 65)

    print(f"Total Files     : {len(csv_files)}")
    print(f"Processed Files : {processed_count}")
    print(f"Pending Files   : {pending_count}")

    print("=" * 65)


if __name__ == "__main__":
    main()
