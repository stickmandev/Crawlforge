"""Unit tests for logging configuration."""

import logging

from crawlforge.core.config import Settings
from crawlforge.core.logging import configure_logging, get_logger


def test_configure_logging_sets_level() -> None:
    settings = Settings(LOG_LEVEL="WARNING", LOG_JSON=False, APP_ENV="test")
    configure_logging(settings)
    assert logging.getLogger().level == logging.WARNING


def test_configure_logging_json_mode() -> None:
    settings = Settings(LOG_LEVEL="INFO", LOG_JSON=True, APP_ENV="test")
    configure_logging(settings)
    logger = get_logger("crawlforge.test")
    logger.info("smoke", component="test")
    # Smoke: logger is usable after JSON configuration.
    assert logger is not None


def test_get_logger_returns_bound_logger() -> None:
    settings = Settings(LOG_LEVEL="INFO", LOG_JSON=False, APP_ENV="test")
    configure_logging(settings)
    logger = get_logger("crawlforge.unit")
    assert hasattr(logger, "info")
    assert hasattr(logger, "bind")
