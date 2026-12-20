from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent


def normalize_db_url(url: str) -> str:
    url = url.strip()
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://"):]
    if url.startswith("postgresql://"):
        url = "postgresql+psycopg://" + url[len("postgresql://"):]
    return url


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BASE_DIR / ".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "Loomora"
    database_url: str = "postgresql://postgres:postgres@localhost:5432/loomora"
    secret_key: str = "dev-secret-change-me"
    admin_email: str = "admin@loomora.store"
    admin_password: str = "Admin@12345"
    zlens_script_url: str = ""
    zlens_site_id: str = ""
    zlens_debug: bool = False
    free_shipping_threshold: int = 999
    shipping_fee: int = 79
    https_only_cookies: bool = False

    @property
    def sqlalchemy_url(self) -> str:
        return normalize_db_url(self.database_url)

    @property
    def upload_dir(self) -> Path:
        return BASE_DIR / "app" / "static" / "uploads"


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
