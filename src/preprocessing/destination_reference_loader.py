"""
Global Vessel Intelligence System (GVIS)

Destination Reference Loader
Phase 2.9D.3
"""

import logging

from collections import Counter

from src.database.connection import database_connection

from src.preprocessing.destination_normalizer import (
    normalize_destination
)

from src.utils.logging_config import setup_logging


logger = logging.getLogger(
    "gvis.destination_reference"
)


# =====================================================
# 1. Retrieve Distinct Historical Destinations
# =====================================================

def fetch_destinations():

    query = """
        SELECT DISTINCT destination
        FROM vessel_static_data
        WHERE destination IS NOT NULL
            AND TRIM(destination) <> ''
        ORDER BY destination;
    """

    with database_connection() as connection:

        cursor = connection.cursor()

        try:

            cursor.execute(query)

            destinations = [

                row[0]

                for row in cursor.fetchall()

            ]

        finally:

            cursor.close()

    return destinations


# =====================================================
# 2. Prepare Destination Reference Records
# =====================================================

def prepare_reference_records(destinations):

    records = {}

    missing_count = 0

    for destination in destinations:

        result = normalize_destination(
            destination
        )

        if result["mapping_confidence"] == "MISSING":

            missing_count += 1

            continue

        raw_destination = result["raw_destination"]

        records[raw_destination] = (

            raw_destination,

            result["normalized_destination"],

            result["unlocode"],

            result["country_code"],

            result["country_name"],

            result["location_type"],

            result["mapping_confidence"],

            result["mapping_notes"]

        )

    return list(records.values()), missing_count


# =====================================================
# 3. Insert New Reference Records
# =====================================================

def load_reference_records(records):

    if not records:

        return 0

    query = """
        INSERT INTO destination_reference (

            raw_destination,
            normalized_destination,
            unlocode,
            country_code,
            country_name,
            location_type,
            mapping_confidence,
            mapping_notes

        )

        VALUES (
            %s, %s, %s, %s,
            %s, %s, %s, %s
        )

        ON DUPLICATE KEY UPDATE
            destination_id = destination_id;
    """

    with database_connection() as connection:

        cursor = connection.cursor()

        try:

            cursor.executemany(
                query,
                records
            )

            affected_rows = cursor.rowcount

        finally:

            cursor.close()

    return affected_rows


# =====================================================
# 4. Retrieve Database Mapping Summary
# =====================================================

def fetch_mapping_summary():

    query = """
        SELECT
            mapping_confidence,
            COUNT(*) AS destination_count
        FROM destination_reference
        GROUP BY mapping_confidence
        ORDER BY destination_count DESC;
    """

    with database_connection() as connection:

        cursor = connection.cursor()

        try:

            cursor.execute(query)

            summary = cursor.fetchall()

        finally:

            cursor.close()

    return summary


# =====================================================
# 5. Main Execution
# =====================================================

def main():

    setup_logging(
        log_filename="destination_reference.log"
    )

    logger.info(
        "Starting destination reference loader."
    )

    destinations = fetch_destinations()

    records, missing_count = (
        prepare_reference_records(destinations)
    )

    confidence_counts = Counter(

        record[6]

        for record in records

    )

    affected_rows = load_reference_records(
        records
    )

    database_summary = fetch_mapping_summary()

    print("\n" + "=" * 65)

    print("GVIS DESTINATION REFERENCE LOADING SUMMARY")

    print("=" * 65)

    print(
        f"Raw distinct destinations : "
        f"{len(destinations)}"
    )

    print(
        f"Missing/invalid values    : "
        f"{missing_count}"
    )

    print(
        f"Unique prepared mappings  : "
        f"{len(records)}"
    )

    print(
        f"Affected database rows    : "
        f"{affected_rows}"
    )

    print("\nNORMALISATION RESULTS")

    print("-" * 65)

    for confidence, count in (
        confidence_counts.items()
    ):

        print(f"{confidence:20} : {count}")

    print("\nDATABASE MAPPING SUMMARY")

    print("-" * 65)

    for confidence, count in database_summary:

        print(f"{confidence:20} : {count}")

    total_mappings = sum(

        count

        for _, count in database_summary

    )

    print("-" * 65)

    print(
        f"Total database mappings   : "
        f"{total_mappings}"
    )

    print("=" * 65)

    logger.info(
        "Destination reference loading completed."
    )


if __name__ == "__main__":

    main()
