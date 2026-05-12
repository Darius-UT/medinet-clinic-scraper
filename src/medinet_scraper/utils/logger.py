from __future__ import annotations

import logging

from medinet_scraper.config import project_path


def setup_logger(settings: dict) -> logging.Logger:
    """
    Configure project-wide logging.

    Logs are written to both:
        - console
        - logs/crawler.log
    """
    log_settings = settings.get("logging", {})

    log_file = project_path(log_settings.get("log_file", "logs/crawler.log"))
    log_file.parent.mkdir(parents=True, exist_ok=True)

    level_name = log_settings.get("level", "INFO")
    level = getattr(logging, str(level_name).upper(), logging.INFO)

    log_format = log_settings.get(
        "format",
        "%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )

    root_logger = logging.getLogger()
    root_logger.setLevel(level)

    # Avoid duplicated handlers when setup_logger() is called more than once.
    if root_logger.handlers:
        root_logger.handlers.clear()

    formatter = logging.Formatter(log_format)

    file_handler = logging.FileHandler(log_file, encoding="utf-8")
    file_handler.setLevel(level)
    file_handler.setFormatter(formatter)

    console_handler = logging.StreamHandler()
    console_handler.setLevel(level)
    console_handler.setFormatter(formatter)

    root_logger.addHandler(file_handler)
    root_logger.addHandler(console_handler)

    return logging.getLogger("medinet_scraper")