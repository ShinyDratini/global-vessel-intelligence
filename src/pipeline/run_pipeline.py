"""
Global Vessel Intelligence System (GVIS)

Unified AIS collection and ingestion pipeline.
"""

import argparse
import logging
import subprocess
import sys

from pathlib import Path
from datetime import datetime, timezone
from time import perf_counter
from uuid import uuid4

from src.utils.logging_config import setup_logging
from src.utils.retry import execute_with_retry
from src.pipeline.pipeline_monitor import save_pipeline_run
from src.utils.pipeline_lock import (
    pipeline_lock,
    PipelineAlreadyRunningError
)

# =====================================================
# 1. Configuration
# =====================================================

BASE_DIR = Path(__file__).resolve().parents[2]

logger = logging.getLogger("gvis.pipeline")


# =====================================================
# 2. Pipeline Stages
# =====================================================

COLLECTION_STAGES = [

    {
        "name": "Dynamic AIS Collection",
        "module": "src.ingestion.ais_collector",
        "timeout": 600
    },

    {
        "name": "Static AIS Collection",
        "module": "src.ingestion.ais_static_collector",
        "timeout": 900
    }

]


INGESTION_STAGES = [

    {
        "name": "Dynamic AIS Ingestion",
        "module": "src.ingestion.incremental_loader",
        "timeout": 600
    },

    {
        "name": "Static AIS Ingestion",
        "module": "src.ingestion.static_loader",
        "timeout": 600
    }

]


ANALYTICS_STAGES = [

    {
        "name": "Destination Reference Loading",
        "module": "src.preprocessing.destination_reference_loader",
        "timeout": 300,
        "depends_on": [
            "Static AIS Ingestion"
        ]
    },

    {
        "name": "Vessel Quality Scoring",
        "module": "src.analytics.vessel_quality_loader",
        "timeout": 300,
        "depends_on": [
            "Dynamic AIS Ingestion",
            "Static AIS Ingestion",
            "Destination Reference Loading"
        ]
    }

]

# =====================================================
# 3. Execute Individual Pipeline Stage
# =====================================================

def run_stage(stage, pipeline_id=None):

    stage_name = stage["name"]

    module_name = stage["module"]

    start_time = perf_counter()

    logger.info(
        "Starting stage: %s",
        stage_name
    )

    status = "FAILED"

    error_message = None

    try:

        command = [
            sys.executable,
            "-u",
            "-m",
            module_name
        ]

        if (
            module_name
            == "src.analytics.vessel_quality_loader"
            and pipeline_id is not None
        ):

            command.extend([
                "--scoring-run-id",
                pipeline_id
            ])

        result = subprocess.run(
            command,
            cwd=BASE_DIR,
            timeout=stage["timeout"],
            check=False
        )
        if result.returncode == 0:

            status = "SUCCESS"

        else:

            error_message = (
                f"Exit code: {result.returncode}"
            )

    except subprocess.TimeoutExpired:

        status = "TIMEOUT"

        error_message = (
            f"Stage exceeded "
            f"{stage['timeout']} seconds"
        )

    except Exception as error:

        error_message = str(error)

        logger.exception(
            "Unexpected stage error."
        )

    elapsed_time = (
        perf_counter() - start_time
    )

    if status == "SUCCESS":

        logger.info(
            "Completed stage: %s | %.2f seconds",
            stage_name,
            elapsed_time
        )

    else:

        logger.error(
            "Stage failed: %s | %s",
            stage_name,
            error_message
        )

    return {

        "stage": stage_name,

        "module": module_name,

        "status": status,

        "duration_seconds": round(
            elapsed_time, 2
        ),

        "error_message": error_message

    }


# =====================================================
# 4. Execute Unified Pipeline
# =====================================================

def run_pipeline(skip_collection=False):

    pipeline_id = uuid4().hex[:12]

    started_at = datetime.now(
        timezone.utc
    )

    start_time = perf_counter()

    results = []

    logger.info("=" * 60)

    logger.info(
        "GVIS PIPELINE STARTED"
    )

    logger.info(
        "Pipeline ID: %s",
        pipeline_id
    )

    logger.info(
        "Started at: %s",
        started_at.isoformat()
    )

    logger.info(
        "Skip collection: %s",
        skip_collection
    )

    logger.info("=" * 60)

    stages = []

    if not skip_collection:

        stages.extend(
            COLLECTION_STAGES
        )

    stages.extend(
        INGESTION_STAGES
    )

    stages.extend(
	ANALYTICS_STAGES)

    stage_statuses = {}

    for stage in stages:

        stage_name = stage["name"]

        dependencies = stage.get(
            "depends_on", []
        )

        unmet_dependencies = [

            dependency

            for dependency in dependencies

            if stage_statuses.get(dependency)
            != "SUCCESS"

        ]

        if unmet_dependencies:

            error_message = (
                "Unmet dependencies: "
                + ", ".join(unmet_dependencies)
            )

            logger.warning(
                "Skipping stage: %s | %s",
                stage_name,
                error_message
            )

            result = {

                "stage": stage_name,

                "module": stage["module"],

                "status": "SKIPPED",

                "duration_seconds": 0.0,

                "error_message": error_message,

                "attempts": 0,

                "retries": 0,

                "attempt_history": []

            }

        else:

            stage_start = perf_counter()

            result = execute_with_retry(

                operation=lambda: run_stage(
                    stage,
                    pipeline_id
                ),

                operation_name=stage_name

            )

            result["duration_seconds"] = round(
                perf_counter() - stage_start,
                2
            )

        results.append(result)

        stage_statuses[stage_name] = (
            result["status"]
        )

    elapsed_time = (
        perf_counter() - start_time
    )

    successful_stages = sum(
        result["status"] == "SUCCESS"
        for result in results
    )

    failed_stages = (
        len(results) - successful_stages
    )

    execution_status = (

        "SUCCESS"

        if failed_stages == 0

        else "COMPLETED WITH ERRORS"

    )

    summary = {

        "pipeline_id": pipeline_id,

        "started_at_utc":
            started_at.isoformat(),

        "completed_at_utc":
            datetime.now(
                timezone.utc
            ).isoformat(),

        "total_stages": len(results),

        "successful_stages":
            successful_stages,

        "failed_stages":
            failed_stages,

        "duration_seconds":
            round(elapsed_time, 2),

        "execution_status":
            execution_status,

        "stage_results": results

    }

    return summary

# =====================================================
# 5. Print Execution Summary
# =====================================================

def print_summary(summary):

    print("\n" + "=" * 65)

    print("GVIS PIPELINE EXECUTION SUMMARY")

    print("=" * 65)

    print(
        f"Pipeline ID       : "
        f"{summary['pipeline_id']}"
    )

    print(
        f"Started At        : "
        f"{summary['started_at_utc']}"
    )

    print(
        f"Completed At      : "
        f"{summary['completed_at_utc']}"
    )

    print(
        f"Total Stages      : "
        f"{summary['total_stages']}"
    )

    print(
        f"Successful Stages : "
        f"{summary['successful_stages']}"
    )

    print(
        f"Failed Stages     : "
        f"{summary['failed_stages']}"
    )

    print(
        f"Execution Time    : "
        f"{summary['duration_seconds']:.2f} seconds"
    )

    print(
        f"Execution Status  : "
        f"{summary['execution_status']}"
    )

    print("\nSTAGE DETAILS")

    print("-" * 65)

    for result in summary["stage_results"]:

        print(
            f"{result['stage']:25} | "
            f"{result['status']:10} | "
            f"{result['duration_seconds']:8.2f}s"
        )

        print(
            f"  Attempts: {result['attempts']} | "
            f"Retries: {result['retries']}"
        )

    print("=" * 65)

    logger.info(
        "Pipeline %s finished | "
        "Status: %s | Duration: %.2fs",

        summary["pipeline_id"],

        summary["execution_status"],

        summary["duration_seconds"]

    )


# =====================================================
# 6. Command Line Arguments
# =====================================================

def main():

    parser = argparse.ArgumentParser(

        description=(
            "GVIS automated AIS ingestion pipeline"
        )

    )

    parser.add_argument(

        "--skip-collection",

        action="store_true",

        help=(
            "Skip AIS collection and process "
            "existing raw CSV files only."
        )

    )

    args = parser.parse_args()

    try:

        with pipeline_lock():

            setup_logging(
                log_filename="gvis_pipeline.log"
            )

            summary = run_pipeline(
                skip_collection=args.skip_collection
            )

            print_summary(summary)

            monitoring_failed = False

            try:

                save_pipeline_run(

                    summary,

                    skip_collection=args.skip_collection

                )

            except Exception:

                monitoring_failed = True

                logger.exception(
                    "Unable to save pipeline execution history."
                )

            if (
                summary["failed_stages"] > 0
                or monitoring_failed
            ):

                raise SystemExit(1)

    except PipelineAlreadyRunningError as error:

        print(f"GVIS execution skipped: {error}")

        raise SystemExit(2)


if __name__ == "__main__":

    main()
