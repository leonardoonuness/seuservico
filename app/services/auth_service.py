import logging
import smtplib
from datetime import datetime, timezone
from email.message import EmailMessage
from urllib.parse import urlencode
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from fastapi import HTTPException, status
from app.models.user import User, VALID_USER_TYPES
from app.schemas.user import UserRegister, UserLogin
from app.core.config import settings
from app.core.security import (
    hash_password, verify_password, create_access_token, create_refresh_token,
    create_password_reset_token, decode_token,
)
from app.db.redis import blacklist_token, is_token_blacklisted

logger = logging.getLogger(__name__)

def register_user(db: Session, data: UserRegister) -> User:
    try:
        if data.type not in ("client", "professional"):
            raise HTTPException(status_code=400, detail="Tipo de usuário inválido")
        existing_user = db.query(User).filter(User.email == data.email.lower()).first()
        if existing_user:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="E-mail já cadastrado")
        user = User(
            name=data.name, email=data.email.lower(), hashed_password=hash_password(data.password),
            phone=data.phone, city=data.city, type=data.type,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        return user
    except HTTPException:
        raise
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Erro ao registrar usuário. Email pode já estar cadastrado.")
    except Exception:
        db.rollback()
        logger.exception("Unexpected error during user registration")
        raise HTTPException(status_code=500, detail="Erro ao registrar usuário")

def login_user(db: Session, data: UserLogin) -> dict:
    user = db.query(User).filter(User.email == data.email.lower()).first()
    if not user or not verify_password(data.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Credenciais inválidas")
    if user.is_blocked:
        raise HTTPException(status_code=403, detail="Conta bloqueada")
    return {"access_token": create_access_token(user.id), "refresh_token": create_refresh_token(user.id), "token_type": "bearer", "user": user}

def refresh_tokens(db: Session, refresh_token: str) -> dict:
    payload = decode_token(refresh_token)
    if payload.get("type") != "refresh" or is_token_blacklisted(refresh_token):
        raise HTTPException(status_code=401, detail="Token inválido ou revogado")
    user = db.query(User).filter(User.id == payload.get("sub")).first()
    if not user:
        raise HTTPException(status_code=401, detail="Credenciais inválidas")
    if user.is_blocked:
        raise HTTPException(status_code=403, detail="Conta bloqueada")
    blacklist_token(refresh_token, expire_seconds=settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400)
    return {"access_token": create_access_token(user.id), "refresh_token": create_refresh_token(user.id), "token_type": "bearer", "user": user}

def logout_user(access_token: str, refresh_token: str | None = None) -> None:
    access_payload = decode_token(access_token)
    if access_payload.get("type") != "access":
        raise HTTPException(status_code=401, detail="Token inválido")
    access_ttl = max(1, int(access_payload["exp"] - datetime.now(timezone.utc).timestamp()))
    blacklist_token(access_token, expire_seconds=access_ttl)

    if refresh_token:
        refresh_payload = decode_token(refresh_token)
        if refresh_payload.get("type") != "refresh" or refresh_payload.get("sub") != access_payload.get("sub"):
            raise HTTPException(status_code=401, detail="Refresh token inválido")
        refresh_ttl = max(1, int(refresh_payload["exp"] - datetime.now(timezone.utc).timestamp()))
        blacklist_token(refresh_token, expire_seconds=refresh_ttl)

def _send_password_reset_email(user: User, token: str) -> None:
    if not all([settings.SMTP_HOST, settings.SMTP_USER, settings.SMTP_PASSWORD, settings.SMTP_FROM, settings.PASSWORD_RESET_URL]):
        logger.error("Password reset requested but SMTP/PASSWORD_RESET_URL is not fully configured")
        return
    reset_url = f"{settings.PASSWORD_RESET_URL}?{urlencode({'token': token})}"
    message = EmailMessage()
    message["Subject"] = "Redefinição de senha — SeuServiço"
    message["From"] = settings.SMTP_FROM
    message["To"] = user.email
    message.set_content(
        f"Olá, {user.name}.\n\nUse o link abaixo para redefinir sua senha. "
        f"Ele expira em 15 minutos e só pode ser usado uma vez.\n\n{reset_url}\n\n"
        "Se você não solicitou esta alteração, ignore este e-mail."
    )
    with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=15) as smtp:
        smtp.starttls()
        smtp.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
        smtp.send_message(message)

def request_password_reset(db: Session, email: str) -> str:
    # Always return the same message to avoid account enumeration.
    user = db.query(User).filter(User.email == email.lower()).first()
    if user:
        token = create_password_reset_token(user.id)
        try:
            _send_password_reset_email(user, token)
        except Exception:
            logger.exception("Unable to deliver password reset email")
    return "Se o e-mail estiver cadastrado, você receberá instruções para redefinir sua senha."

def reset_password(db: Session, token: str, new_password: str) -> None:
    payload = decode_token(token)
    if payload.get("type") != "password_reset" or is_token_blacklisted(token):
        raise HTTPException(status_code=401, detail="Token de recuperação inválido ou já utilizado")
    user = db.query(User).filter(User.id == payload.get("sub")).first()
    if not user:
        raise HTTPException(status_code=401, detail="Token de recuperação inválido")
    user.hashed_password = hash_password(new_password)
    # Revoke first: if Redis is unavailable in production, do not leave a reusable reset token.
    blacklist_token(token, expire_seconds=15 * 60)
    db.commit()
