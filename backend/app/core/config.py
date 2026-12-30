from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str = Field(validation_alias="DATABASE_URL")
    cors_origins: str = Field(default="http://localhost:5173", validation_alias="CORS_ORIGINS")
    local_user_email: str = Field(
        default="owner@localhost.example", validation_alias="LOCAL_USER_EMAIL"
    )
    upload_dir: str = Field(default="uploads", validation_alias="UPLOAD_DIR")
    max_upload_bytes: int = Field(
        default=10 * 1024 * 1024, validation_alias="MAX_UPLOAD_BYTES"
    )
    max_csv_rows: int = Field(default=10_000, validation_alias="MAX_CSV_ROWS")
    max_pdf_pages: int = Field(default=30, validation_alias="MAX_PDF_PAGES")

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
