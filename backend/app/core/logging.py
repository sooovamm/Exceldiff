"""Minimal structured-ish logging setup.

Deliberately avoids logging spreadsheet contents or uploaded file data —
only metadata (ids, counts, timings) should ever be logged (Sprint 10).
"""

from __future__ import annotations

import logging


def configure_logging(level: int = logging.INFO) -> None:
    logging.basicConfig(
        level=level,
        format="%(asctime)s %(levelname)-8s %(name)s | %(message)s",
    )


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(name)
