from __future__ import annotations

import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
ROOT_DIR = BASE_DIR.parent

# Load .env from backend or project root if present
load_dotenv(BASE_DIR / ".env")
load_dotenv(ROOT_DIR / ".env")


class Settings:
    GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "").strip()
    GEMINI_FALLBACK_API_KEY: str = os.getenv("GEMINI_FALLBACK_API_KEY", "").strip()
    GEMINI_MODEL: str = os.getenv("GEMINI_MODEL", "gemini-3.5-flash").strip() or "gemini-3.5-flash"
    GEMINI_FALLBACK_MODEL: str = os.getenv("GEMINI_FALLBACK_MODEL", "gemini-3.5-flash-lite").strip() or "gemini-3.5-flash-lite"
    CORS_ORIGINS: list[str] = [
        o.strip()
        for o in os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",")
        if o.strip()
    ]
    MAX_UPLOAD_MB: int = int(os.getenv("MAX_UPLOAD_MB", "10"))
    MAX_UPLOAD_BYTES: int = MAX_UPLOAD_MB * 1024 * 1024
    REVIEW_PERIOD_DAYS: int = int(os.getenv("REVIEW_PERIOD_DAYS", "7"))
    DEFAULT_SAFETY_BUFFER_DAYS: int = int(os.getenv("DEFAULT_SAFETY_BUFFER_DAYS", "3"))
    SLOW_MOVING_DAYS: int = int(os.getenv("SLOW_MOVING_DAYS", "30"))
    DEAD_STOCK_INACTIVITY_DAYS: int = int(os.getenv("DEAD_STOCK_INACTIVITY_DAYS", "45"))
    NEW_PRODUCT_GRACE_DAYS: int = int(os.getenv("NEW_PRODUCT_GRACE_DAYS", "21"))
    STALE_SNAPSHOT_DAYS: int = int(os.getenv("STALE_SNAPSHOT_DAYS", "7"))
    LOAD_DEMO_ON_STARTUP: bool = os.getenv("LOAD_DEMO_ON_STARTUP", "false").lower() in ("1", "true", "yes")
    MONGODB_URI: str = os.getenv("MONGODB_URI", "mongodb://127.0.0.1:27017").strip()
    MONGODB_DB: str = os.getenv("MONGODB_DB", "stockiq").strip() or "stockiq"
    DEMO_DATA_DIR: Path = BASE_DIR / "data" / "demo"
    CORRUPTED_DATA_DIR: Path = BASE_DIR / "data" / "corrupted"


settings = Settings()
