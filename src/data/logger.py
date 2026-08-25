"""
src.data.logger
===============
Reusable logging configuration for ES-Quant-Research.

Usage
-----
    from src.data.logger import get_logger
    log = get_logger(__name__)
    log.info("Starting data ingestion")

Design
------
- Single call to get_logger() always returns a properly configured logger.
- The root handler is configured only once per process.
- Log format: timestamp | level | module | message
- Level is read from LOG_LEVEL env var, then project.yaml, then defaults to INFO.
"""

from __future__ import annotations

import logging
import os
import sys


_ROOT_CONFIGURED: bool = False

_DEFAULT_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
_DEFAULT_DATEFMT = "%Y-%m-%d %H:%M:%S"
_DEFAULT_LEVEL = "INFO"


def _resolve_level(level_str: str) -> int:
    """Convert a level string to a logging int. Defaults to INFO on error."""
    level_str = level_str.upper().strip()
    numeric = getattr(logging, level_str, None)
    if isinstance(numeric, int):
        return numeric
    return logging.INFO


def _configure_root_handler(level: int, fmt: str, datefmt: str) -> None:
    """Configure the root logger's stream handler exactly once."""
    global _ROOT_CONFIGURED  # noqa: PLW0603
    if _ROOT_CONFIGURED:
        return

    root = logging.getLogger()
    root.setLevel(level)

    # Avoid adding duplicate handlers if something already initialised root
    if not root.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setLevel(level)
        formatter = logging.Formatter(fmt=fmt, datefmt=datefmt)
        handler.setFormatter(formatter)
        root.addHandler(handler)

    _ROOT_CONFIGURED = True


def get_logger(
    name: str,
    level: str | None = None,
    fmt: str = _DEFAULT_FORMAT,
    datefmt: str = _DEFAULT_DATEFMT,
) -> logging.Logger:
    """
    Return a configured logger for the given module name.

    Parameters
    ----------
    name    : Module name, typically __name__.
    level   : Override log level (string). If None, reads LOG_LEVEL env var,
              then falls back to INFO.
    fmt     : Log format string.
    datefmt : Date/time format string.

    Returns
    -------
    logging.Logger
    """
    # Priority: explicit arg > env var > default
    resolved_level_str = level or os.environ.get("LOG_LEVEL", _DEFAULT_LEVEL)
    resolved_level = _resolve_level(resolved_level_str)

    _configure_root_handler(resolved_level, fmt, datefmt)

    logger = logging.getLogger(name)
    logger.setLevel(resolved_level)
    return logger
