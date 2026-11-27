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
    firebase_project_id: str | None = None
    firebase_api_key: str | None = None
    firebase_auth_domain: str | None = None
    firebase_storage_bucket: str | None = None
    firebase_messaging_sender_id: str | None = None
    firebase_app_id: str | None = None
    firebase_measurement_id: str | None = None
    firebase_auth_emulator_host: str | None = None

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    @model_validator(mode="after")
    def reject_development_secret_in_production(self):
        firebase_client_fields = (
            self.firebase_api_key,
            self.firebase_auth_domain,
            self.firebase_storage_bucket,
            self.firebase_messaging_sender_id,
            self.firebase_app_id,
        )
        if self.firebase_project_id and any(not value for value in firebase_client_fields):
            raise ValueError("Firebase project and all required Firebase web app settings must be configured together")
        if not self.firebase_project_id and any(firebase_client_fields):
            raise ValueError("Firebase web app settings require FIREBASE_PROJECT_ID")
        if self.environment.lower() == "production" and self.jwt_secret == "local-development-secret-change-before-deploy":
            raise ValueError("JWT_SECRET must be set to a unique secret in production")
        if self.environment.lower() == "production" and not self.firebase_project_id:
            raise ValueError("FIREBASE_PROJECT_ID must be configured in production")
        if self.environment.lower() == "production" and self.firebase_client_config is None:
            raise ValueError("All Firebase web app settings must be configured in production")
        return self

    @property
    def allowed_origins(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def firebase_client_config(self) -> dict[str, str] | None:
        values = {
            "apiKey": self.firebase_api_key,
            "authDomain": self.firebase_auth_domain,
            "projectId": self.firebase_project_id,
            "storageBucket": self.firebase_storage_bucket,
            "messagingSenderId": self.firebase_messaging_sender_id,
            "appId": self.firebase_app_id,
        }
        if not self.firebase_project_id or any(not value for value in values.values()):
            return None
        if self.firebase_measurement_id:
            values["measurementId"] = self.firebase_measurement_id
        return {key: value for key, value in values.items() if value is not None}


settings = Settings()
