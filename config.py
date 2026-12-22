"""Application configuration for the contact book web server."""

import os
from pathlib import Path

# Module-level path object. It must not share a name with the ``Config``
# attributes below: inside a class body, names resolve to class attributes
# first, so ``BASE_DIR / ...`` would refer to the string attribute.
PROJECT_ROOT = Path(__file__).resolve().parent


class Config:
    """Default settings for the Flask application."""

    BASE_DIR = str(PROJECT_ROOT)
    CONTACTS_FILE = os.environ.get(
        "CONTACTS_FILE", str(PROJECT_ROOT / "contacts.json")
    )
    HOST = os.environ.get("HOST", "127.0.0.1")
    PORT = int(os.environ.get("PORT", "5000"))
    DEBUG = os.environ.get("FLASK_DEBUG", "").lower() in {"1", "true", "yes"}
    # Comma-separated origins allowed to call /api/* cross-origin (CORS).
    CORS_ORIGINS = [
        origin.strip()
        for origin in os.environ.get(
            "CORS_ORIGINS", "http://127.0.0.1:5000,http://localhost:5000"
        ).split(",")
        if origin.strip()
    ]


class TestingConfig(Config):
    """Settings for isolated Flask test clients."""

    TESTING = True
