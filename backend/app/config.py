from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[1]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="CMS_", env_file=".env", extra="ignore")

    # SQLite for the prototype. Point this at PostgreSQL (postgresql+psycopg://...) to switch.
    database_url: str = f"sqlite:///{(BACKEND_DIR / 'cms.db').as_posix()}"
    storage_dir: Path = BACKEND_DIR / "storage"
    user_cookie: str = "cms_user"
    max_upload_bytes: int = 10 * 1024 * 1024
    seed_demo_data: bool = True


settings = Settings()

ALLOWED_UPLOAD_TYPES = {
    "application/pdf": ".pdf",
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "text/plain": ".txt",
}
