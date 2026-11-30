import pytest
from pydantic import ValidationError

from app.schemas.user import ResetPassword, UserRegister


def _registration_payload(**overrides):
    payload = {
        "name": "Pessoa Teste",
        "email": "pessoa@example.com",
        "password": "SenhaSegura123",
        "phone": "86999990000",
        "city": "Teresina",
    }
    payload.update(overrides)
    return payload


def test_public_registration_defaults_to_client():
    user = UserRegister(**_registration_payload())
    assert user.type == "client"


def test_public_registration_rejects_admin_role():
    with pytest.raises(ValidationError):
        UserRegister(**_registration_payload(type="admin"))


def test_public_registration_accepts_professional_role():
    user = UserRegister(**_registration_payload(type="professional"))
    assert user.type == "professional"


def test_reset_password_requires_minimum_length():
    with pytest.raises(ValidationError):
        ResetPassword(token="reset-token", new_password="1234567")
