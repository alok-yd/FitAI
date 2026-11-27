from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str = "sqlite:///./fitai.db"
    jwt_secret: str = Field(default="local-development-secret-change-before-deploy", min_length=32)
    access_token_minutes: int = 30
    fdc_api_key: str | None = None
    fdc_api_url: str = "https://api.nal.usda.gov/fdc/v1"
    cors_origins: str = "http://localhost:8000"
    environment: str = "development"

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    @model_validator(mode="after")
    def reject_development_secret_in_production(self):
        if self.environment.lower() == "production" and self.jwt_secret == "local-development-secret-change-before-deploy":
            raise ValueError("JWT_SECRET must be set to a unique secret in production")
        return self

    @property
    def allowed_origins(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


settings = Settings()
