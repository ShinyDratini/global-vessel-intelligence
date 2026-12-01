"""
Global Vessel Intelligence System (GVIS)

Pipeline execution monitoring and database audit history.
"""

import json
import logging

from datetime import datetime, timezone

from src.database.connection import database_connection

logger = logging.getLogger("gvis.monitor")

# =====================================================
# 1. Convert UTC Timestamps for MySQL
# =====================================================

def mysql_utc_timestamp(value):

    timestamp = datetime.fromisoformat(value)

    if timestamp.tzinfo is not None:

        timestamp = timestamp.astimezone(
            timezone.utc
        )

    return timestamp.replace(tzinfo=None)

# =====================================================
# 2. Save Pipeline Execution Summary
# =====================================================

def save_pipeline_run(
    summary,
    skip_collection=False
):

    pipeline_query = """
        INSERT INTO pipeline_runs (

            pipeline_id,
            started_at_utc,
            completed_at_utc,
            total_stages,
            successful_stages,
            failed_stages,
            duration_seconds,
            execution_status,
            skip_collection

        )

        VALUES (
            %s, %s, %s, %s, %s,
            %s, %s, %s, %s
        )
    """

    pipeline_values = (

        summary["pipeline_id"],

        mysql_utc_timestamp(
            summary["started_at_utc"]
        ),

        mysql_utc_timestamp(
            summary["completed_at_utc"]
        ),

        summary["total_stages"],

        summary["successful_stages"],

        summary["failed_stages"],

        summary["duration_seconds"],

        summary["execution_status"],

        skip_collection

    )

    stage_query = """
        INSERT INTO pipeline_stage_runs (

            pipeline_id,
            stage_name,
            module_name,
            execution_status,
            duration_seconds,
            attempts,
            retries,
            error_message,
            attempt_history

        )

        VALUES (
            %s, %s, %s, %s, %s,
            %s, %s, %s, %s
        )
    """

    stage_records = []

    for stage in summary["stage_results"]:

        stage_records.append((

            summary["pipeline_id"],

            stage["stage"],

            stage["module"],

            stage["status"],

            stage["duration_seconds"],

            stage.get("attempts", 1),

            stage.get("retries", 0),

            stage.get("error_message"),

            json.dumps(
                stage.get("attempt_history", [])
            )

        ))

    with database_connection() as connection:

        cursor = connection.cursor()

        try:

            cursor.execute(
                pipeline_query,
                pipeline_values
            )

            if stage_records:

                cursor.executemany(
                    stage_query,
                    stage_records
                )

        finally:

            cursor.close()

    logger.info(
        "Pipeline execution history saved: %s",
        summary["pipeline_id"]
    )

    return True
