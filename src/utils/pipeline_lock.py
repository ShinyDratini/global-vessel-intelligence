"""
Global Vessel Intelligence System (GVIS)

Windows concurrent pipeline execution protection.
"""

import logging
import msvcrt

from pathlib import Path
from contextlib import contextmanager


BASE_DIR = Path(__file__).resolve().parents[2]

LOCK_DIR = BASE_DIR / "logs"

LOCK_DIR.mkdir(
    parents=True,
    exist_ok=True
)

LOCK_FILE = LOCK_DIR / "gvis_pipeline.lock"

logger = logging.getLogger("gvis.lock")


# =====================================================
# 1. Custom Exception
# =====================================================

class PipelineAlreadyRunningError(RuntimeError):

    pass


# =====================================================
# 2. Pipeline Lock
# =====================================================

@contextmanager
def pipeline_lock():

    lock_handle = open(
        LOCK_FILE,
        "a+b"
    )

    acquired = False

    try:

        lock_handle.seek(0, 2)

        if lock_handle.tell() == 0:

            lock_handle.write(b"0")

            lock_handle.flush()

        lock_handle.seek(0)

        try:

            msvcrt.locking(
                lock_handle.fileno(),
                msvcrt.LK_NBLCK,
                1
            )

            acquired = True

        except OSError as error:

            raise PipelineAlreadyRunningError(
                "Unable to acquire pipeline lock. "
                "Another GVIS instance may be running."
            ) from error

        logger.info(
            "Pipeline execution lock acquired."
        )

        yield

    finally:

        try:

            if acquired:

                lock_handle.seek(0)

                msvcrt.locking(
                    lock_handle.fileno(),
                    msvcrt.LK_UNLCK,
                    1
                )

                logger.info(
                    "Pipeline execution lock released."
                )

        finally:

            lock_handle.close()
