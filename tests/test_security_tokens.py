from app.core.security import (
    create_access_token,
    create_password_reset_token,
    create_refresh_token,
    decode_token,
)


def test_access_token_has_access_type():
    token = create_access_token("user-123")
    payload = decode_token(token)
    assert payload["sub"] == "user-123"
    assert payload["type"] == "access"


def test_refresh_token_has_refresh_type():
    token = create_refresh_token("user-123")
    payload = decode_token(token)
    assert payload["type"] == "refresh"


def test_password_reset_token_has_separate_type():
    token = create_password_reset_token("user-123")
    payload = decode_token(token)
    assert payload["type"] == "password_reset"
    assert payload["sub"] == "user-123"
