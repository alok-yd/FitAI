import pytest
from pydantic import ValidationError

from fitai.config import Settings


def test_production_rejects_the_development_signing_secret():
    with pytest.raises(ValidationError, match="JWT_SECRET"):
        Settings(environment="production")


def test_production_accepts_a_configured_signing_secret():
    settings = Settings(
        environment="production",
        jwt_secret="a-configured-production-secret-value",
        firebase_project_id="fitai-test",
        firebase_api_key="test-key",
        firebase_auth_domain="fitai-test.firebaseapp.com",
        firebase_storage_bucket="fitai-test.firebasestorage.app",
        firebase_messaging_sender_id="123",
        firebase_app_id="1:123:web:test",
    )
    assert settings.jwt_secret == "a-configured-production-secret-value"


def test_firebase_web_settings_must_be_configured_as_a_complete_set():
    with pytest.raises(ValidationError, match="configured together"):
        Settings(firebase_project_id="fitai-test", firebase_api_key="public-key")
