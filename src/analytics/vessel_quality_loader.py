"""
Global Vessel Intelligence System (GVIS)

Vessel Quality Score Loader
Phase 2.9E.4C
"""

import argparse
import logging
import re

from datetime import datetime, timezone
from uuid import uuid4

from src.database.connection import database_connection

from src.analytics.vessel_quality_batch import (
    fetch_vessel_profiles,
    generate_quality_scores,
    validate_scores,
    export_quality_report,
    print_summary
)

from src.utils.logging_config import setup_logging


logger = logging.getLogger("gvis.quality_loader")

SCORING_VERSION = "1.0"

BATCH_SIZE = 500


# =====================================================
# 1. Prepare Database Records
# =====================================================

def prepare_score_records(scores, scoring_run_id):

    records = []

    for row in scores.to_dict("records"):

        scored_at = datetime.fromisoformat(
            row["scored_at_utc"]
        )

        scored_at = scored_at.astimezone(
            timezone.utc
        ).replace(tzinfo=None)

        records.append((

            scoring_run_id,

            str(row["mmsi"]),

            float(row["completeness_score"]),

            float(row["freshness_score"]),

            float(row["consistency_score"]),

            float(row["history_score"]),

            float(row["data_quality_score"]),

            row["quality_grade"],

            int(row["quality_rank"]),

            SCORING_VERSION,

            scored_at

        ))

    return records


# =====================================================
# 2. Store Quality Scores
# =====================================================

def save_quality_scores(scores, scoring_run_id):

    records = prepare_score_records(
        scores,
        scoring_run_id
    )

    query = """
        INSERT INTO vessel_quality_scores (

            scoring_run_id,
            mmsi,
            completeness_score,
            freshness_score,
            consistency_score,
            history_score,
            data_quality_score,
            quality_grade,
            quality_rank,
            scoring_version,
            scored_at_utc

        )

        VALUES (
            %s, %s, %s, %s, %s,
            %s, %s, %s, %s, %s, %s
        )

        ON DUPLICATE KEY UPDATE
            quality_score_id = quality_score_id;
    """

    inserted_records = 0

    with database_connection() as connection:

        cursor = connection.cursor()

        try:

            for start in range(
                0, len(records), BATCH_SIZE
            ):

                batch = records[
                    start:start + BATCH_SIZE
                ]

                cursor.executemany(
                    query,
                    batch
                )

                inserted_records += cursor.rowcount

            cursor.execute(
                """
                SELECT COUNT(*)
                FROM vessel_quality_scores
                WHERE scoring_run_id = %s;
                """,
                (scoring_run_id,)
            )

            stored_count = cursor.fetchone()[0]

            if stored_count != len(records):

                raise ValueError(
                    "Stored quality score count mismatch."
                )

        finally:

            cursor.close()

    logger.info(
        "Quality scores saved | Run: %s | Rows: %s",
        scoring_run_id,
        stored_count
    )

    return inserted_records

def scoring_run_exists(scoring_run_id):

    with database_connection() as connection:

        cursor = connection.cursor()

        try:

            cursor.execute(
                """
                SELECT COUNT(*)
                FROM vessel_quality_scores
                WHERE scoring_run_id = %s;
                """,
                (scoring_run_id,)
            )

            stored_count = cursor.fetchone()[0]

        finally:

            cursor.close()

    return stored_count

# =====================================================
# 3. Main Execution
# =====================================================

def main():

    setup_logging(
        log_filename="vessel_quality_loader.log"
    )

    parser = argparse.ArgumentParser(
        description="GVIS vessel quality score loader"
    )

    parser.add_argument(
        "--scoring-run-id",
        type=str,
        default=None,
        help="Optional scoring run ID for retry-safe storage."
    )

    args = parser.parse_args()

    scoring_run_id = (
        args.scoring_run_id
        or uuid4().hex[:12]
    )

    if not re.fullmatch(
        r"[a-f0-9]{12}",
        scoring_run_id
    ):
        raise ValueError(
            "Scoring run ID must contain 12 hexadecimal characters."
        )

    logger.info(
        "Starting quality scoring run: %s",
        scoring_run_id
    )

    existing_records = scoring_run_exists(
        scoring_run_id
    )

    if existing_records > 0:

        logger.info(
            "Scoring run already stored | Run: %s | Rows: %s",
            scoring_run_id,
            existing_records
        )

        print(
            "Existing scoring snapshot preserved."
        )

        print(
            f"Scoring Run ID: {scoring_run_id}"
        )

        print(
            f"Existing records: {existing_records}"
        )

        print("Execution Status: SUCCESS")

        return

    profiles = fetch_vessel_profiles()

    scores = generate_quality_scores(profiles)

    validate_scores(
        scores,
        expected_count=len(profiles)
    )

    scores["scoring_run_id"] = scoring_run_id

    scores["scoring_version"] = SCORING_VERSION

    inserted_records = save_quality_scores(
        scores,
        scoring_run_id
    )

    output_file = export_quality_report(scores)

    print_summary(scores, output_file)

    print("\n" + "=" * 65)

    print("GVIS QUALITY SCORE DATABASE STORAGE")

    print("=" * 65)

    print(
        f"Scoring Run ID      : {scoring_run_id}"
    )

    print(
        f"Scoring Version     : {SCORING_VERSION}"
    )

    print(
        f"Vessels Scored      : {len(scores)}"
    )

    print(
        f"Database Rows      : {inserted_records}"
    )

    print(
        "Execution Status   : SUCCESS"
    )

    print("=" * 65)


if __name__ == "__main__":

    main()
