"""Logging setup shared by the API and the ETL scripts."""

import logging

from backend.app.core.config import get_settings


def setup_logging() -> None:
    """Configure the root logger once, using LOG_LEVEL from settings."""
    logging.basicConfig(
        level=get_settings().log_level,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
