"""P0-1: secret key is required and enforced in prod."""

import pytest
from pydantic import ValidationError

from app.config.settings import Settings

pytestmark = pytest.mark.unit


def _settings(**overrides) -> Settings:
    return Settings(_env_file=None, **overrides)


def test_token_secret_key_required():
    with pytest.raises(ValidationError):
        _settings(ENVIRONMENT="test", TOKEN_SECRET_KEY=None)


def test_prod_rejects_short_secret_key():
    with pytest.raises(ValidationError) as exc_info:
        _settings(ENVIRONMENT="prod", TOKEN_SECRET_KEY="short")
    assert "32" in str(exc_info.value)


def test_prod_accepts_long_secret_key():
    settings = _settings(ENVIRONMENT="prod", TOKEN_SECRET_KEY="x" * 32)
    assert settings.TOKEN_SECRET_KEY == "x" * 32
