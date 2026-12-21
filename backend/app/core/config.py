from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parents[2]
MEDIA_DIR = BASE_DIR / "media"
UPLOAD_DIR = MEDIA_DIR / "uploads"
ANNOTATED_DIR = MEDIA_DIR / "annotated"
REPORTS_DIR = MEDIA_DIR / "reports"


class Settings(BaseSettings):
    APP_NAME: str = "AutoGuard AI"
    APP_VERSION: str = "1.0.0"
    ENVIRONMENT: str = "development"
    SECRET_KEY: str = "autoguard-ai-dev-secret-change-in-production-2026"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24  # 24 hours
    ALGORITHM: str = "HS256"

    # Defaults to SQLite for instant zero-config local execution.
    # Switch to PostgreSQL in .env or Docker:
    # postgresql+psycopg2://autoguard:autoguard@localhost:5432/autoguard
    DATABASE_URL: str = f"sqlite:///{(BASE_DIR / 'autoguard.db').as_posix()}"

    # CORS origins (comma-separated)
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000"

    # AI Model configuration (optional YOLOv8 weights)
    YOLO_MODEL_PATH: str = "yolov8n.pt"
    DAMAGE_MODEL_PATH: str = ""

    # Default operating mode: "simulation" or "hardware"
    DEFAULT_OPERATION_MODE: str = "simulation"

    # Default transparent health score weights (must sum to 100)
    WEIGHT_ENGINE: float = 28.0
    WEIGHT_TYRE: float = 22.0
    WEIGHT_OIL: float = 18.0
    WEIGHT_EXTERIOR: float = 17.0
    WEIGHT_MAINTENANCE: float = 15.0

    # Shared API key placeholder for ESP32 / IoT hardware ingestion
    HARDWARE_API_KEY: str = "autoguard-iot-demo-key"

    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]


settings = Settings()

for directory in (MEDIA_DIR, UPLOAD_DIR, ANNOTATED_DIR, REPORTS_DIR):
    directory.mkdir(parents=True, exist_ok=True)
