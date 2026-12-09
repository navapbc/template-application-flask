import pytest
from fastapi import HTTPException

from src.auth.api_key_auth import API_AUTH_USER, process_token


def test_process_token_success(api_auth_token):
    # Passing it the configured auth token successfully returns a user
    assert process_token(api_auth_token) == API_AUTH_USER


@pytest.mark.parametrize("token", ["not the right token", None])
def test_process_token_invalid_token(api_auth_token, token):
    # If you pass it the wrong token, or no token at all
    with pytest.raises(HTTPException) as exc_info:
        process_token(token)
    assert exc_info.value.status_code == 401


def test_process_token_no_configuration(monkeypatch):
    # Remove the API_AUTH_TOKEN env var if set in
    # your local environment
    monkeypatch.delenv("API_AUTH_TOKEN", raising=False)
    # If the auth token is not setup
    with pytest.raises(HTTPException) as exc_info:
        process_token("any token")
    assert exc_info.value.status_code == 401
