"""Configure a consistent logger for the scraper project."""

import logging
from typing import Any

from scraper.config import PROJECT_ROOT


def setup_logger(config: dict[str, Any]) -> logging.Logger:
    """Create console and file handlers using YAML settings."""

    settings = config["logging"]
    log_directory = PROJECT_ROOT / settings.get("directory", "logs")
    log_directory.mkdir(parents=True, exist_ok=True)

    log_file = log_directory / settings.get("filename", "scraper.log")
    level_name = settings.get("level", "INFO").upper()
    level = getattr(logging, level_name, logging.INFO)

    logger = logging.getLogger("booking_room_scraper")
    logger.setLevel(level)

    # Avoid duplicate output if setup_logger is called more than once.
    if logger.handlers:
        return logger

    formatter = logging.Formatter(
        "%(asctime)s | %(levelname)s | %(name)s | %(message)s"
    )

    file_handler = logging.FileHandler(log_file, encoding="utf-8")
    file_handler.setFormatter(formatter)

    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)

    logger.addHandler(file_handler)
    logger.addHandler(console_handler)
    return logger