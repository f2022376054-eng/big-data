"""
Application settings, read from environment variables or a .env file.
"""

import base64
import hashlib
import os

from dotenv import load_dotenv

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(BASE_DIR, ".env"))


def _bool(name, default=False):
    return os.environ.get(name, str(default)).strip().lower() in ("1", "true", "yes", "on")


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "change-this-secret-key")
    SQLALCHEMY_DATABASE_URI = os.environ.get("DATABASE_URL", "sqlite:///" + os.path.join(BASE_DIR, "instance", "app.db"))
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    MAX_CONTENT_LENGTH = int(os.environ.get("MAX_UPLOAD_MB", "1024")) * 1024 * 1024

    STORAGE_BACKEND = os.environ.get("STORAGE_BACKEND", "r2").strip().lower()
    LOCAL_STORAGE_DIR = os.environ.get("LOCAL_STORAGE_DIR", os.path.join(BASE_DIR, "instance", "storage"))
    R2_ACCOUNT_ID = os.environ.get("R2_ACCOUNT_ID", "")
    R2_ACCESS_KEY_ID = os.environ.get("R2_ACCESS_KEY_ID", "")
    R2_SECRET_ACCESS_KEY = os.environ.get("R2_SECRET_ACCESS_KEY", "")
    R2_BUCKET = os.environ.get("R2_BUCKET", "")
    R2_URL_EXPIRY_SECONDS = int(os.environ.get("R2_URL_EXPIRY_SECONDS", "3600"))

    GOOGLE_CLIENT_SECRETS_FILE = os.environ.get("GOOGLE_CLIENT_SECRETS_FILE", os.path.join(BASE_DIR, "client_secret.json"))
    OAUTH_REDIRECT_URI = os.environ.get("OAUTH_REDIRECT_URI", "http://localhost:5000/youtube/callback")
    YOUTUBE_SCOPES = [
        "https://www.googleapis.com/auth/youtube.upload",
        "https://www.googleapis.com/auth/youtube.readonly",
    ]
    YOUTUBE_CATEGORY_ID = os.environ.get("YOUTUBE_CATEGORY_ID", "26")
    TOKEN_ENCRYPTION_KEY = os.environ.get("TOKEN_ENCRYPTION_KEY", "")

    DEFAULT_TIMEZONE = os.environ.get("DEFAULT_TIMEZONE", "Asia/Karachi")
    SCHEDULER_ENABLED = _bool("SCHEDULER_ENABLED", True)
    SCHEDULER_INTERVAL_SECONDS = int(os.environ.get("SCHEDULER_INTERVAL_SECONDS", "30"))
    MAX_UPLOAD_ATTEMPTS = int(os.environ.get("MAX_UPLOAD_ATTEMPTS", "3"))
    RETRY_DELAY_MINUTES = int(os.environ.get("RETRY_DELAY_MINUTES", "5"))

    ALLOWED_IMAGE_EXTENSIONS = {"jpg", "jpeg", "png", "webp"}
    ALLOWED_VIDEO_EXTENSIONS = {"mp4", "mov", "webm", "mkv", "avi"}
    MAX_THUMBNAIL_BYTES = 2 * 1024 * 1024


def encryption_key(config):
    if config.get("TOKEN_ENCRYPTION_KEY"):
        return config["TOKEN_ENCRYPTION_KEY"].encode()
    digest = hashlib.sha256(config["SECRET_KEY"].encode()).digest()
    return base64.urlsafe_b64encode(digest)
