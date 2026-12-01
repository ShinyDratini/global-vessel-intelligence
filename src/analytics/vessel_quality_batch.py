"""
Global Vessel Intelligence System (GVIS)

Vessel Quality Batch Scoring
Phase 2.9E.4B
"""

import logging

from pathlib import Path
from datetime import datetime, timezone

import pandas as pd

from src.database.connection import database_connection

from src.analytics.data_quality_scorer import (
    calculate_quality_scores
)

from src.utils.logging_config import setup_logging


BASE_DIR = Path(__file__).resolve().parents[2]

REPORT_DIR = BASE_DIR / "reports" / "data_quality"

logger = logging.getLogger("gvis.quality_batch")


# =====================================================
# 1. Retrieve Vessel Scoring Inputs
# =====================================================

def fetch_vessel_profiles():

    query = """
        SELECT *
        FROM vw_vessel_quality_input
        ORDER BY mmsi;
    """

    with database_connection() as connection:

        cursor = connection.cursor(dictionary=True)

        try:

            cursor.execute(query)

            profiles = cursor.fetchall()

        finally:

            cursor.close()

    logger.info(
        "Retrieved %s vessel profiles.",
        len(profiles)
    )

    return profiles


# =====================================================
# 2. Generate Vessel Quality Scores
# =====================================================

def generate_quality_scores(profiles):

    if not profiles:
        raise ValueError("No vessel profiles available.")

    scores = calculate_quality_scores(profiles)

    scores = scores.sort_values(

        by=["data_quality_score", "mmsi"],

        ascending=[False, True]

    ).reset_index(drop=True)

    scores["quality_rank"] = (

        scores["data_quality_score"]

        .rank(method="dense", ascending=False)

        .astype(int)

    )

    scores["scored_at_utc"] = (
        datetime.now(timezone.utc).isoformat()
    )

    return scores


# =====================================================
# 3. Validate Scoring Results
# =====================================================

def validate_scores(scores, expected_count):

    if len(scores) != expected_count:
        raise ValueError("Vessel count mismatch.")

    if scores["mmsi"].isna().any():
        raise ValueError("Missing MMSI detected.")

    if scores["mmsi"].duplicated().any():
        raise ValueError("Duplicate MMSI detected.")

    limits = {

        "completeness_score": 35,
        "freshness_score": 25,
        "consistency_score": 20,
        "history_score": 20,
        "data_quality_score": 100

    }

    for column, maximum in limits.items():

        if not scores[column].between(
            0, maximum
        ).all():

            raise ValueError(
                f"Invalid values detected: {column}"
            )

    component_total = scores[[
        "completeness_score",
        "freshness_score",
        "consistency_score",
        "history_score"
    ]].sum(axis=1)

    if not (
        component_total.round(2)
        == scores["data_quality_score"].round(2)
    ).all():

        raise ValueError("Score component mismatch.")

    logger.info("All score validation checks passed.")


# =====================================================
# 4. Export Quality Report
# =====================================================

def export_quality_report(scores):

    REPORT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    timestamp = datetime.now(
        timezone.utc
    ).strftime("%Y%m%d_%H%M%S")

    output_file = (

        REPORT_DIR
        / f"vessel_quality_scores_{timestamp}.csv"

    )

    scores.to_csv(
        output_file,
        index=False
    )

    return output_file


# =====================================================
# 5. Print Analytical Summary
# =====================================================

def print_summary(scores, output_file):

    print("\n" + "=" * 75)

    print("GVIS VESSEL DATA QUALITY SUMMARY")

    print("=" * 75)

    print(f"Total vessels scored : {len(scores)}")

    print(
        f"Average score        : "
        f"{scores['data_quality_score'].mean():.2f}"
    )

    print(
        f"Median score         : "
        f"{scores['data_quality_score'].median():.2f}"
    )

    print(
        f"Highest score        : "
        f"{scores['data_quality_score'].max():.2f}"
    )

    print(
        f"Lowest score         : "
        f"{scores['data_quality_score'].min():.2f}"
    )

    print("\nQUALITY GRADE DISTRIBUTION")

    print("-" * 75)

    grade_order = [

        "Excellent",
        "Good",
        "Moderate",
        "Poor",
        "Insufficient"

    ]

    for grade in grade_order:

        count = (
            scores["quality_grade"] == grade
        ).sum()

        percentage = (
            100 * count / len(scores)
        )

        print(
            f"{grade:15} : "
            f"{count:5} vessels "
            f"({percentage:6.2f}%)"
        )

    print("\nAVERAGE COMPONENT SCORES")

    print("-" * 75)

    components = {

        "completeness_score": 35,
        "freshness_score": 25,
        "consistency_score": 20,
        "history_score": 20

    }

    for column, maximum in components.items():

        average = scores[column].mean()

        print(
            f"{column:25} : "
            f"{average:6.2f} / {maximum}"
        )

    print("\nTOP 10 VESSELS BY DATA QUALITY")

    print("-" * 75)

    columns = [

        "quality_rank",
        "mmsi",
        "ship_name",
        "data_quality_score",
        "quality_grade"

    ]

    print(
        scores[columns]
        .head(10)
        .to_string(index=False)
    )

    print("\nREPORT OUTPUT")

    print("-" * 75)

    print(output_file)

    print("\nAll score validation checks passed.")

    print("=" * 75)


# =====================================================
# 6. Main Execution
# =====================================================

def main():

    setup_logging(
        log_filename="vessel_quality_batch.log"
    )

    logger.info(
        "Starting vessel quality batch scoring."
    )

    profiles = fetch_vessel_profiles()

    scores = generate_quality_scores(profiles)

    validate_scores(
        scores,
        expected_count=len(profiles)
    )

    output_file = export_quality_report(scores)

    print_summary(scores, output_file)

    logger.info(
        "Vessel quality batch scoring completed."
    )


if __name__ == "__main__":

    main()
