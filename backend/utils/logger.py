"""
HealthScout Structured Logging Module
Configures thread-safe rotating file logging to logs/app.log and console output.
"""

import logging
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path
from backend.config import config

# Ensure logs directory exists
config.LOGS_DIR.mkdir(parents=True, exist_ok=True)

# Logger instance
logger = logging.getLogger("healthscout")
logger.setLevel(getattr(logging, config.LOG_LEVEL.upper(), logging.INFO))

# Avoid duplicate handlers if re-imported
if not logger.handlers:
    # Formatter with timestamp, level, module, function name, and line number
    log_format = logging.Formatter(
        fmt="%(asctime)s [%(levelname)s] [%(name)s:%(funcName)s:%(lineno)d] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    # 1. Rotating File Handler
    file_handler = RotatingFileHandler(
        filename=str(config.LOG_FILE),
        maxBytes=config.LOG_MAX_BYTES,
        backupCount=config.LOG_BACKUP_COUNT,
        encoding="utf-8",
    )
    file_handler.setFormatter(log_format)
    file_handler.setLevel(getattr(logging, config.LOG_LEVEL.upper(), logging.INFO))
    logger.addHandler(file_handler)

    # 2. Console (stdout) Handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(log_format)
    console_handler.setLevel(logging.DEBUG if config.DEBUG else logging.INFO)
    logger.addHandler(console_handler)

    logger.info("HealthScout logging initialized successfully at %s", config.LOG_FILE)
