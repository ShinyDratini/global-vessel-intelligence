"""
Global Vessel Intelligence System (GVIS)

Configurable retry mechanism with exponential backoff.
"""

import logging
import os
import time

from pathlib import Path
from dotenv import load_dotenv

# =====================================================
# 1. Configuration
# =====================================================

BASE_DIR = Path(__file__).resolve().parents[2]

load_dotenv(BASE_DIR / ".env")

logger = logging.getLogger("gvis.retry")

MAX_ATTEMPTS = int(
    os.getenv("PIPELINE_MAX_ATTEMPTS", "3")
)

INITIAL_DELAY = float(
    os.getenv("PIPELINE_RETRY_DELAY", "10")
)

BACKOFF_FACTOR = float(
    os.getenv("PIPELINE_BACKOFF_FACTOR", "2")
)

MAX_DELAY = float(
    os.getenv("PIPELINE_MAX_RETRY_DELAY", "60")
)

# =====================================================
# 2. Retry Execution
# =====================================================

def execute_with_retry(
    operation,
    operation_name,
    max_attempts=MAX_ATTEMPTS,
    initial_delay=INITIAL_DELAY,
    backoff_factor=BACKOFF_FACTOR,
    max_delay=MAX_DELAY
):

    if max_attempts < 1:
        raise ValueError(
            "max_attempts must be at least 1"
        )

    if (
        initial_delay < 0
        or max_delay < 0
        or backoff_factor < 1
    ):
        raise ValueError(
            "Invalid retry configuration"
        )

    delay = min(initial_delay, max_delay)

    attempt_history = []

    for attempt in range(1, max_attempts + 1):

        logger.info(
            "%s | Attempt %s of %s",
            operation_name,
            attempt,
            max_attempts
        )

        result = operation()

        attempt_history.append(result.copy())

        if result["status"] == "SUCCESS":

            logger.info(
                "%s succeeded on attempt %s",
                operation_name,
                attempt
            )

            break

        if attempt == max_attempts:

            logger.error(
                "%s failed after %s attempts",
                operation_name,
                max_attempts
            )

            break

        logger.warning(
            "%s failed | Retrying in %.1f seconds",
            operation_name,
            delay
        )

        time.sleep(delay)

        delay = min(
            delay * backoff_factor,
            max_delay
        )

    final_result = result.copy()

    final_result["attempts"] = len(
        attempt_history
    )

    final_result["retries"] = (
        len(attempt_history) - 1
    )

    final_result["attempt_history"] = (
        attempt_history
    )

    return final_result

# =====================================================
# 3. Retry Mechanism Test
# =====================================================

def main():

    logging.basicConfig(
        level=logging.INFO,
        format=(
            "%(asctime)s | "
            "%(levelname)s | "
            "%(message)s"
        )
    )

    counter = {"attempt": 0}

    def simulated_operation():

        counter["attempt"] += 1

        if counter["attempt"] < 3:

            return {
                "status": "FAILED",
                "error_message":
                    "Simulated connection failure"
            }

        return {
            "status": "SUCCESS",
            "error_message": None
        }

    result = execute_with_retry(

        operation=simulated_operation,

        operation_name="Simulated AIS Collection",

        max_attempts=3,

        initial_delay=1,

        backoff_factor=2,

        max_delay=5

    )

    print("\n" + "=" * 50)

    print("GVIS RETRY MECHANISM TEST")

    print("=" * 50)

    print(
        f"Final Status : {result['status']}"
    )

    print(
        f"Attempts     : {result['attempts']}"
    )

    print(
        f"Retries      : {result['retries']}"
    )

    print("=" * 50)

    assert result["status"] == "SUCCESS"
    assert result["attempts"] == 3
    assert result["retries"] == 2

    print("Retry mechanism test passed.")

if __name__ == "__main__":

    main()
