import logging
from fastapi import APIRouter, Depends, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.schemas.user import UserRegister, UserLogin, TokenResponse, RefreshRequest, ForgotPassword, ResetPassword, UserOut, LogoutRequest
from app.services import auth_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/auth", tags=["Auth"])
bearer = HTTPBearer()


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(data: UserRegister, db: Session = Depends(get_db)):
    """
    Register a new user.
    
    Expected payload from Flutter:
    {
        "name": "string",
        "email": "string",
        "password": "string",
        "type": "client",
        "phone": "string",
        "city": "string"
    }
    """
    logger.info(f"Register endpoint called for email: {data.email}")
    
    try:
        user = auth_service.register_user(db, data)
        from app.core.security import create_access_token, create_refresh_token
        
        response = {
            "access_token": create_access_token(user.id),
            "refresh_token": create_refresh_token(user.id),
            "token_type": "bearer",
            "user": user,
        }
        logger.info(f"User registration successful: {user.id}")
        return response
    
    except Exception as e:
        logger.error(f"Registration error: {str(e)}", exc_info=True)
        raise


@router.post("/login", response_model=TokenResponse)
def login(data: UserLogin, db: Session = Depends(get_db)):
    return auth_service.login_user(db, data)


@router.post("/refresh", response_model=TokenResponse)
def refresh(data: RefreshRequest, db: Session = Depends(get_db)):
    return auth_service.refresh_tokens(db, data.refresh_token)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    data: LogoutRequest | None = None,
    credentials: HTTPAuthorizationCredentials = Depends(bearer),
):
    auth_service.logout_user(
        credentials.credentials,
        data.refresh_token if data else None,
    )


@router.post("/forgot-password")
def forgot_password(data: ForgotPassword, db: Session = Depends(get_db)):
    msg = auth_service.request_password_reset(db, data.email)
    return {"detail": msg}


@router.post("/reset-password", status_code=status.HTTP_204_NO_CONTENT)
def reset_password(data: ResetPassword, db: Session = Depends(get_db)):
    auth_service.reset_password(db, data.token, data.new_password)
