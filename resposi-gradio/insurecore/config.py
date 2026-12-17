"""Configuration from environment variables. No secrets live in source control."""

import os

ENV = os.getenv("APP_ENV", "development")
DATABASE_URL = os.getenv(
    "DATABASE_URL", "postgresql+psycopg://insurecore:insurecore@localhost:5432/insurecore"
)


def _secret(name: str, dev_default: str) -> str:
    value = os.getenv(name)
    if value:
        return value
    if ENV in ("development", "test"):
        return dev_default
    raise RuntimeError(f"{name} must be set when APP_ENV={ENV}")


JWT_SECRET = _secret("JWT_SECRET", "dev-only-jwt-secret-change-me-32-bytes!")
# Fernet key: 32 url-safe base64 bytes
DATA_KEY = _secret("DATA_KEY", "ZGV2LW9ubHktZGF0YS1rZXktMzItYnl0ZXMtbG9uZyE=")
WEBHOOK_SECRET = _secret("WEBHOOK_SECRET", "dev-only-webhook-secret")
SERVICE_TOKEN = _secret("SERVICE_TOKEN", "dev-only-service-token")
ANALYTICS_URL = os.getenv("ANALYTICS_URL", "http://localhost:8100")
UPLOAD_DIR = os.getenv("UPLOAD_DIR", "var/uploads")
