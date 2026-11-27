import pytest
from pydantic import ValidationError

from fitai.config import Settings


def test_production_rejects_the_development_signing_secret():
    with pytest.raises(ValidationError, match="JWT_SECRET"):
        Settings(environment="production")


def test_production_accepts_a_configured_signing_secret():
    settings = Settings(environment="production", jwt_secret="a-configured-production-secret-value")
    assert settings.jwt_secret == "a-configured-production-secret-value"
