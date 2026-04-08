"""
utils.py
--------
Shared utility functions used across the pipeline.
"""

import logging
import os
from datetime import datetime
from pathlib import Path


def get_logger(name: str, level: int = logging.INFO) -> logging.Logger:
    """
    Create a standardized logger with console output.

    Args:
        name: Logger name (typically __name__).
        level: Logging level (default: INFO).

    Returns:
        Configured Logger instance.
    """
    logger = logging.getLogger(name)
    if not logger.handlers:
        handler = logging.StreamHandler()
        formatter = logging.Formatter(
            "[%(asctime)s] %(levelname)s | %(name)s | %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S"
        )
        handler.setFormatter(formatter)
        logger.addHandler(handler)
    logger.setLevel(level)
    return logger


def get_run_date() -> str:
    """Return today's date as YYYY-MM-DD string."""
    return datetime.utcnow().strftime("%Y-%m-%d")


def get_project_root() -> Path:
    """Return the project root directory."""
    return Path(__file__).parent.parent


def ensure_dir(path: str) -> None:
    """Create a directory if it doesn't exist."""
    os.makedirs(path, exist_ok=True)


def log_dataframe_info(df, name: str, logger: logging.Logger) -> None:
    """
    Log basic info about a DataFrame.

    Args:
        df: pandas DataFrame.
        name: Name to display in log.
        logger: Logger instance.
    """
    logger.info(
        f"[{name}] shape={df.shape} | "
        f"nulls={df.isnull().sum().sum()} | "
        f"memory={df.memory_usage(deep=True).sum() / 1024:.1f} KB"
    )
