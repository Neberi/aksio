import pytest

from app.main import _validate_auth_config


def test_rejects_demo_secrets():
    with pytest.raises(RuntimeError):
        _validate_auth_config({"auth": {"editor_token": "change-me", "secret_key": "change-me-too"}})


def test_accepts_long_random_secrets():
    _validate_auth_config({"auth": {
        "editor_token": "token-with-more-than-24-characters",
        "secret_key": "secret-key-with-more-than-32-characters-long",
        "session_max_age": 3600,
    }})
