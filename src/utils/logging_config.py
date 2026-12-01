"""
Global Vessel Intelligence System (GVIS)

Centralised logging configuration.
"""

import logging
import os
import time

from pathlib import Path
from logging.handlers import RotatingFileHandler
from dotenv import load_dotenv


# =====================================================
# 1. Configuration
# =====================================================

BASE_DIR = Path(__file__).resolve().parents[2]

LOG_DIR = BASE_DIR / "logs"

LOG_DIR.mkdir(
    parents=True,
    exist_ok=True
)

load_dotenv(BASE_DIR / ".env")


# =====================================================
# 2. Configure Logging
# =====================================================

def setup_logging(
    log_filename="gvis_pipeline.log",
    log_level=None
):

    if log_level is None:

        log_level = os.getenv(
            "LOG_LEVEL",
            "INFO"
        )

    numeric_level = getattr(
        logging,
        str(log_level).upper(),
        None
    )

    if not isinstance(numeric_level, int):

        raise ValueError(
            f"Invalid log level: {log_level}"
        )

    log_file = LOG_DIR / log_filename

    formatter = logging.Formatter(
        "%(asctime)s UTC | "
        "%(levelname)-8s | "
        "%(name)s | "
        "%(message)s"
    )

    formatter.converter = time.gmtime

    # Console output

    console_handler = logging.StreamHandler()

    console_handler.setLevel(numeric_level)

    console_handler.setFormatter(formatter)

    # Rotating log file

    file_handler = RotatingFileHandler(
        filename=log_file,
        maxBytes=5 * 1024 * 1024,
        backupCount=5,
        encoding="utf-8"
    )

    file_handler.setLevel(numeric_level)

    file_handler.setFormatter(formatter)

    # Configure root logger

    root_logger = logging.getLogger()

    root_logger.setLevel(numeric_level)

    # Remove existing handlers to avoid duplication

    for handler in root_logger.handlers[:]:

        root_logger.removeHandler(handler)

        handler.close()

    root_logger.addHandler(console_handler)

    root_logger.addHandler(file_handler)

    return root_logger


# =====================================================
# 3. Logging Test
# =====================================================

def main():

    setup_logging(
        log_filename="logging_test.log",
        log_level="DEBUG"
    )

    logger = logging.getLogger("gvis.test")

    logger.debug("Debug logging test.")

    logger.info("Information logging test.")

    logger.warning("Warning logging test.")

    logger.error("Error logging test.")

    try:

        raise ValueError(
            "Simulated pipeline exception"
        )

    except ValueError:

        logger.exception(
            "Exception handling test."
        )

    logger.info(
        "Centralised logging test completed."
    )


if __name__ == "__main__":

    main()
