"""
Global Vessel Intelligence System (GVIS)

Pipeline Dependency Failure Tests
Phase 2.9E.6B
"""

import unittest

from unittest.mock import patch

from src.pipeline.run_pipeline import run_pipeline


def simulate_pipeline(failed_stage=None):

    executed_stages = []

    def mock_execute(operation, operation_name):

        executed_stages.append(operation_name)

        failed = operation_name == failed_stage

        return {
            "stage": operation_name,
            "module": "simulated_test",
            "status": "FAILED" if failed else "SUCCESS",
            "duration_seconds": 0.0,
            "error_message": (
                "Simulated stage failure"
                if failed else None
            ),
            "attempts": 1,
            "retries": 0,
            "attempt_history": []
        }

    with patch(
        "src.pipeline.run_pipeline.execute_with_retry",
        side_effect=mock_execute
    ):

        summary = run_pipeline(
            skip_collection=True
        )

    statuses = {
        result["stage"]: result["status"]
        for result in summary["stage_results"]
    }

    return summary, statuses, executed_stages


class TestPipelineDependencies(unittest.TestCase):

    # Test 1: All stages successful

    def test_all_stages_successful(self):

        summary, statuses, executed = (
            simulate_pipeline()
        )

        self.assertEqual(
            summary["execution_status"],
            "SUCCESS"
        )

        self.assertEqual(
            summary["successful_stages"], 4
        )

        self.assertEqual(len(executed), 4)


    # Test 2: Static ingestion failure

    def test_static_ingestion_failure(self):

        summary, statuses, executed = (
            simulate_pipeline(
                "Static AIS Ingestion"
            )
        )

        self.assertEqual(
            statuses["Dynamic AIS Ingestion"],
            "SUCCESS"
        )

        self.assertEqual(
            statuses["Static AIS Ingestion"],
            "FAILED"
        )

        self.assertEqual(
            statuses["Destination Reference Loading"],
            "SKIPPED"
        )

        self.assertEqual(
            statuses["Vessel Quality Scoring"],
            "SKIPPED"
        )

        self.assertNotIn(
            "Destination Reference Loading",
            executed
        )

        self.assertNotIn(
            "Vessel Quality Scoring",
            executed
        )

        self.assertEqual(
            summary["execution_status"],
            "COMPLETED WITH ERRORS"
        )


    # Test 3: Dynamic ingestion failure

    def test_dynamic_ingestion_failure(self):

        summary, statuses, executed = (
            simulate_pipeline(
                "Dynamic AIS Ingestion"
            )
        )

        self.assertEqual(
            statuses["Dynamic AIS Ingestion"],
            "FAILED"
        )

        self.assertEqual(
            statuses["Static AIS Ingestion"],
            "SUCCESS"
        )

        self.assertEqual(
            statuses["Destination Reference Loading"],
            "SUCCESS"
        )

        self.assertEqual(
            statuses["Vessel Quality Scoring"],
            "SKIPPED"
        )

        self.assertNotIn(
            "Vessel Quality Scoring",
            executed
        )


    # Test 4: Destination loading failure

    def test_destination_loading_failure(self):

        summary, statuses, executed = (
            simulate_pipeline(
                "Destination Reference Loading"
            )
        )

        self.assertEqual(
            statuses["Destination Reference Loading"],
            "FAILED"
        )

        self.assertEqual(
            statuses["Vessel Quality Scoring"],
            "SKIPPED"
        )

        self.assertNotIn(
            "Vessel Quality Scoring",
            executed
        )


    # Test 5: Quality scoring failure

    def test_quality_scoring_failure(self):

        summary, statuses, executed = (
            simulate_pipeline(
                "Vessel Quality Scoring"
            )
        )

        self.assertEqual(
            statuses["Vessel Quality Scoring"],
            "FAILED"
        )

        self.assertEqual(
            summary["successful_stages"], 3
        )

        self.assertEqual(
            summary["failed_stages"], 1
        )

        self.assertEqual(
            summary["execution_status"],
            "COMPLETED WITH ERRORS"
        )


if __name__ == "__main__":

    unittest.main(verbosity=2)
