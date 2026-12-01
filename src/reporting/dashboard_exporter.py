"""
Global Vessel Intelligence System (GVIS)

Phase 3.8B
Dashboard Snapshot Exporter
"""

import json
import os

from pathlib import Path
from datetime import datetime, timezone

import pandas as pd

from src.database.connection import get_connection


# =====================================================
# 1. Configuration
# =====================================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]

OUTPUT_DIR = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "dashboard"
)

OUTPUT_DIR.mkdir(
    parents=True,
    exist_ok=True
)

VIEWS = {
    "vessel_profiles":
        "vw_vessel_profiles",

    "latest_vessel_positions":
        "vw_latest_vessel_positions",

    "latest_vessel_static":
        "vw_latest_vessel_static",

    "tanker_profiles":
        "vw_tanker_profiles",

    "destination_intelligence":
        "vw_destination_intelligence",

    "commercial_destination_intelligence":
        "vw_commercial_destination_intelligence",

    "tanker_destination_intelligence":
        "vw_tanker_destination_intelligence",

    "vessel_observation_quality":
        "vw_vessel_observation_quality",

    "latest_vessel_quality":
        "vw_latest_vessel_quality",

    "high_quality_vessels":
        "vw_high_quality_vessels",

    "commercial_quality_intelligence":
        "vw_commercial_quality_intelligence",

    "tanker_quality_intelligence":
        "vw_tanker_quality_intelligence"
}


# =====================================================
# 2. Query MySQL
# =====================================================

def query_dataframe(connection, query):

    cursor = connection.cursor()

    try:

        cursor.execute(query)

        columns = [
            column[0]
            for column in cursor.description
        ]

        records = cursor.fetchall()

        return pd.DataFrame(
            records,
            columns=columns
        )

    finally:

        cursor.close()


# =====================================================
# 3. Export Dashboard Snapshots
# =====================================================

def export_dashboard_data():

    started_at = datetime.now(timezone.utc)

    snapshot_id = started_at.strftime(
        "%Y%m%d_%H%M%S_%f"
    )

    snapshot_dir = OUTPUT_DIR / snapshot_id

    snapshot_dir.mkdir(
        parents=True,
        exist_ok=False
    )

    results = []

    print("=" * 65)
    print("GVIS DASHBOARD SNAPSHOT EXPORTER")
    print("=" * 65)

    print(f"Snapshot ID: {snapshot_id}")
    print(f"Output: {snapshot_dir}")
    print()

    with get_connection() as connection:

        # Export from one consistent database snapshot.
        connection.start_transaction(
            isolation_level="REPEATABLE READ",
            consistent_snapshot=True
        )

        for dataset_name, view_name in VIEWS.items():

            print(f"Exporting {view_name}...")

            query = f"SELECT * FROM `{view_name}`"

            df = query_dataframe(
                connection,
                query
            )

            output_file = (
                snapshot_dir
                / f"{dataset_name}.csv"
            )

            df.to_csv(
                output_file,
                index=False,
                encoding="utf-8"
            )

            results.append({
                "dataset": dataset_name,
                "source_view": view_name,
                "filename": output_file.name,
                "rows": len(df),
                "columns": len(df.columns),
                "size_bytes": (
                    output_file.stat().st_size
                )
            })

            print(
                f"  SUCCESS | "
                f"{len(df):,} rows | "
                f"{len(df.columns)} columns"
            )

        database_counts = query_dataframe(
            connection,
            """
            SELECT
                (SELECT COUNT(*)
                 FROM vessels) AS total_vessels,

                (SELECT COUNT(*)
                 FROM ais_positions) AS total_positions,

                (SELECT COUNT(*)
                 FROM vessel_static_data)
                 AS total_static_records,

                (SELECT MAX(received_at_utc)
                 FROM ais_positions)
                 AS latest_position_utc
            """
        )

        database_counts.to_csv(
            snapshot_dir / "database_summary.csv",
            index=False
        )

    completed_at = datetime.now(timezone.utc)

    duration = (
        completed_at - started_at
    ).total_seconds()

    summary = {
        "snapshot_id": snapshot_id,

        "generated_at_utc":
            completed_at.isoformat(),

        "total_datasets": len(results),

        "duration_seconds":
            round(duration, 2),

        "datasets": results
    }

    manifest_file = (
        snapshot_dir / "manifest.json"
    )

    with open(
        manifest_file,
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            summary,
            file,
            indent=4
        )

    # Publish the latest snapshot pointer only
    # after every export has succeeded.

    latest_file = OUTPUT_DIR / "latest.json"

    temporary_file = (
        OUTPUT_DIR / "latest.json.tmp"
    )

    with open(
        temporary_file,
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            {
                "snapshot_id": snapshot_id,
                "generated_at_utc":
                    completed_at.isoformat()
            },
            file,
            indent=4
        )

    os.replace(
        temporary_file,
        latest_file
    )

    # =================================================
    # 4. Print Summary
    # =================================================

    print()
    print("=" * 65)
    print("DASHBOARD EXPORT SUMMARY")
    print("=" * 65)

    for result in results:

        print(
            f"{result['dataset']:<40}"
            f"{result['rows']:>10,} rows"
        )

    print("-" * 65)

    print(
        database_counts.to_string(
            index=False
        )
    )

    print()
    print(f"Datasets exported: {len(results)}")
    print(f"Duration: {duration:.2f} seconds")
    print(f"Snapshot: {snapshot_id}")
    print("Status: SUCCESS")

    return snapshot_dir


# =====================================================
# 5. Execute
# =====================================================

if __name__ == "__main__":

    export_dashboard_data()