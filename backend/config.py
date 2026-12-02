"""
HealthScout Configuration Module
Centralized, strongly typed settings using pydantic-settings or dataclass with python-dotenv.
All values are configurable via environment variables with safe defaults.
"""

import os
import secrets
from pathlib import Path
from dataclasses import dataclass
from dotenv import load_dotenv

# Base directory paths
BASE_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = BASE_DIR / "data"
LOGS_DIR = BASE_DIR / "logs"
UI_DIR = BASE_DIR / "frontend"
TEMPLATES_DIR = UI_DIR / "templates"
STATIC_DIR = UI_DIR / "static"

# Ensure runtime directories exist
DATA_DIR.mkdir(parents=True, exist_ok=True)
LOGS_DIR.mkdir(parents=True, exist_ok=True)

# Load .env if present
load_dotenv(BASE_DIR / ".env")

DEMO_MODE = os.getenv("DEMO_MODE", "true").lower() in ("true", "1", "yes")
SECRET_KEY = os.getenv("SECRET_KEY", "")
if not DEMO_MODE and (len(SECRET_KEY) < 32 or SECRET_KEY.lower().startswith(("healthscout-", "change-this", "replace-", "example"))):
    raise RuntimeError("Set a unique SECRET_KEY of at least 32 characters when DEMO_MODE=false")
if not SECRET_KEY:
    SECRET_KEY = secrets.token_urlsafe(48)  # Local demo sessions expire on restart.


@dataclass(frozen=True)
class AppConfig:
    """Application runtime configuration parameters."""

    # Server settings
    APP_NAME: str = os.getenv("APP_NAME", "HealthScout")
    APP_VERSION: str = os.getenv("APP_VERSION", "3.0.0")
    DEMO_MODE: bool = DEMO_MODE
    SHOW_DEMO_DIRECTORY: bool = DEMO_MODE and os.getenv("SHOW_DEMO_DIRECTORY", "false").lower() in ("true", "1", "yes")
    LOAD_OFFICIAL_HOSPITALS: bool = os.getenv("LOAD_OFFICIAL_HOSPITALS", "true").lower() in ("true", "1", "yes")
    APP_TIMEZONE: str = os.getenv("APP_TIMEZONE", "Asia/Kolkata")
    PUBLIC_BASE_URL: str = os.getenv("PUBLIC_BASE_URL", "http://127.0.0.1:8000").rstrip("/")
    COOKIE_SECURE: bool = os.getenv("COOKIE_SECURE", str(not DEMO_MODE)).lower() in ("true", "1", "yes")
    BED_MAX_AGE_MINUTES: int = int(os.getenv("BED_MAX_AGE_MINUTES", "60"))
    DEBUG: bool = os.getenv("DEBUG", "False").lower() in ("true", "1", "yes")
    HOST: str = os.getenv("HOST", "127.0.0.1")
    PORT: int = int(os.getenv("PORT", "8000"))

    PENDING_BOOKING_MINUTES: int = max(1, int(os.getenv("PENDING_BOOKING_MINUTES", "30")))

    # Security settings
    SECRET_KEY: str = SECRET_KEY
    SESSION_COOKIE_NAME: str = "healthscout_session"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "1440"))

    # Email OTP delivery (TLS required; no console-code fallback).
    SMTP_HOST: str = os.getenv("SMTP_HOST", "")
    SMTP_PORT: int = int(os.getenv("SMTP_PORT", "587"))
    SMTP_USERNAME: str = os.getenv("SMTP_USERNAME", "")
    SMTP_PASSWORD: str = os.getenv("SMTP_PASSWORD", "")
    SMTP_FROM: str = os.getenv("SMTP_FROM", "")
    SMTP_SSL: bool = os.getenv("SMTP_SSL", "false").lower() in ("true", "1", "yes")

    # Database settings
    DB_PATH: Path = DATA_DIR / os.getenv("DB_FILENAME", "healthscout.db")
    
    # Logging settings
    LOG_FILE: Path = LOGS_DIR / "app.log"
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")
    LOG_MAX_BYTES: int = int(os.getenv("LOG_MAX_BYTES", str(10 * 1024 * 1024)))  # 10 MB
    LOG_BACKUP_COUNT: int = int(os.getenv("LOG_BACKUP_COUNT", "5"))

    # Scraping & Concurrency settings
    SCRAPER_MAX_WORKERS: int = int(os.getenv("SCRAPER_MAX_WORKERS", "6"))
    SCRAPER_TIMEOUT_SECONDS: int = int(os.getenv("SCRAPER_TIMEOUT_SECONDS", "8"))
    SCRAPER_USER_AGENT: str = os.getenv(
        "SCRAPER_USER_AGENT",
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
    )

    # Directories
    BASE_DIR: Path = BASE_DIR
    DATA_DIR: Path = DATA_DIR
    LOGS_DIR: Path = LOGS_DIR
    TEMPLATES_DIR: Path = TEMPLATES_DIR
    STATIC_DIR: Path = STATIC_DIR

    # Emergency Geolocation Defaults (Default center: Andhra Pradesh / Telangana region)
    DEFAULT_LATITUDE: float = float(os.getenv("DEFAULT_LATITUDE", "17.3850"))
    DEFAULT_LONGITUDE: float = float(os.getenv("DEFAULT_LONGITUDE", "78.4867"))
    DEFAULT_DISTRICT: str = os.getenv("DEFAULT_DISTRICT", "Hyderabad")


# Global configuration instance
config = AppConfig()
