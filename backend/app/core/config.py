from pathlib import Path
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "Nova 8515"
    APP_TAGLINE: str = "A New Way to Move Money"
    APP_ENV: str = "development"

    DATABASE_URL: str = f"sqlite:///{(BASE_DIR / 'nova8515.db').as_posix()}"

    SECRET_KEY: str = "local-dev-secret-change-in-production-64-characters-minimum-key"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 240
    REFRESH_TOKEN_EXPIRE_DAYS: int = 14
    RATE_LIMIT_LOGIN_PER_MINUTE: int = 20

    CORS_ORIGINS: str = "http://localhost:5174,http://127.0.0.1:5174,http://localhost:5173,http://127.0.0.1:5173"
    STORAGE_DIR: str = str((BASE_DIR.parent / "storage").resolve())

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def storage_root(self) -> Path:
        p = Path(self.STORAGE_DIR)
        if not p.is_absolute():
            p = (BASE_DIR / p).resolve()
        p.mkdir(parents=True, exist_ok=True)
        for sub in ("documents", "receipts", "agreements"):
            (p / sub).mkdir(parents=True, exist_ok=True)
        return p


settings = Settings()
