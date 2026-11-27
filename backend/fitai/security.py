from datetime import datetime, timedelta, timezone
from threading import Lock
from typing import Any

import firebase_admin
from google.auth.exceptions import GoogleAuthError
from firebase_admin import auth as firebase_auth
from firebase_admin import exceptions as firebase_exceptions
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt
from pydantic import EmailStr, TypeAdapter, ValidationError
from pwdlib import PasswordHash
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from fitai.config import settings
from fitai.db import get_db
from fitai.models import User

ALGORITHM = "HS256"
password_hash = PasswordHash.recommended()
bearer = HTTPBearer(auto_error=False)
firebase_app_lock = Lock()


def hash_password(password: str) -> str:
    return password_hash.hash(password)


def verify_password(password: str, hashed: str) -> bool:
    return password_hash.verify(password, hashed)


def get_firebase_app():
    try:
        app = firebase_admin.get_app()
    except ValueError:
        with firebase_app_lock:
            try:
                app = firebase_admin.get_app()
            except ValueError:
                try:
                    app = firebase_admin.initialize_app(options={"projectId": settings.firebase_project_id})
                except (ValueError, GoogleAuthError, firebase_exceptions.FirebaseError) as exc:
                    raise HTTPException(
                        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                        detail="Firebase Authentication is not available; configure Firebase Admin credentials.",
                    ) from exc
    if app.project_id != settings.firebase_project_id:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Firebase Admin project does not match FIREBASE_PROJECT_ID.",
        )
    return app


def verify_firebase_id_token(token: str) -> dict[str, Any]:
    try:
        claims = firebase_auth.verify_id_token(token, app=get_firebase_app(), check_revoked=True)
    except firebase_auth.ExpiredIdTokenError:
        raise HTTPException(status_code=401, detail="Firebase ID token has expired") from None
    except firebase_auth.RevokedIdTokenError:
        raise HTTPException(status_code=401, detail="Firebase ID token has been revoked") from None
    except firebase_auth.UserDisabledError:
        raise HTTPException(status_code=403, detail="This account is disabled") from None
    except firebase_auth.UserNotFoundError:
        raise HTTPException(status_code=401, detail="Firebase account no longer exists") from None
    except (firebase_auth.CertificateFetchError, GoogleAuthError) as exc:
        raise HTTPException(status_code=503, detail="Firebase token verification is temporarily unavailable") from exc
    except (
        firebase_exceptions.UnavailableError,
        firebase_exceptions.DeadlineExceededError,
        firebase_exceptions.InternalError,
        firebase_exceptions.ResourceExhaustedError,
    ) as exc:
        raise HTTPException(status_code=503, detail="Firebase token verification is temporarily unavailable") from exc
    except (ValueError, firebase_auth.InvalidIdTokenError):
        raise HTTPException(status_code=401, detail="Firebase ID token is invalid") from None
    except firebase_exceptions.FirebaseError as exc:
        raise HTTPException(status_code=503, detail="Firebase token verification failed") from exc
    return claims


def get_or_link_firebase_user(claims: dict[str, Any], db: Session) -> User:
    uid = claims.get("uid") or claims.get("sub")
    email = claims.get("email")
    if not isinstance(uid, str) or not uid or not isinstance(email, str):
        raise HTTPException(status_code=401, detail="Firebase account must have a valid email address")
    if claims.get("email_verified") is not True:
        raise HTTPException(status_code=403, detail="Verify your email address before using FitAI")
    try:
        normalized_email = str(TypeAdapter(EmailStr).validate_python(email)).lower()
    except ValidationError:
        raise HTTPException(status_code=401, detail="Firebase account has an invalid email address") from None

    user = db.scalar(select(User).where(User.firebase_uid == uid))
    if user:
        if user.email != normalized_email:
            email_owner = db.scalar(select(User).where(User.email == normalized_email))
            if email_owner and email_owner.id != user.id:
                raise HTTPException(status_code=409, detail="This email is already linked to another account")
            user.email = normalized_email
            try:
                db.commit()
                db.refresh(user)
            except IntegrityError:
                db.rollback()
                raise HTTPException(status_code=409, detail="This account could not be linked safely") from None
        return user

    user = db.scalar(select(User).where(User.email == normalized_email))
    if user:
        if user.firebase_uid:
            raise HTTPException(status_code=409, detail="This email is already linked to another account")
        user.firebase_uid = uid
    else:
        user = User(email=normalized_email, password_hash=None, firebase_uid=uid)
        db.add(user)
    try:
        db.commit()
        db.refresh(user)
    except IntegrityError:
        db.rollback()
        existing = db.scalar(select(User).where(User.firebase_uid == uid))
        if existing:
            return existing
        raise HTTPException(status_code=409, detail="This account could not be linked safely") from None
    return user


def create_access_token(user_id: str) -> str:
    expiry = datetime.now(timezone.utc) + timedelta(minutes=settings.access_token_minutes)
    return jwt.encode({"sub": user_id, "exp": expiry}, settings.jwt_secret, algorithm=ALGORITHM)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
) -> User:
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Authentication required",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if credentials is None:
        raise unauthorized
    if settings.firebase_project_id:
        claims = verify_firebase_id_token(credentials.credentials)
        return get_or_link_firebase_user(claims, db)
    try:
        payload = jwt.decode(credentials.credentials, settings.jwt_secret, algorithms=[ALGORITHM])
        user_id = payload.get("sub")
        if not isinstance(user_id, str):
            raise unauthorized
    except JWTError:
        raise unauthorized from None
    user = db.scalar(select(User).where(User.id == user_id))
    if user is None or user.password_hash is None:
        raise unauthorized
    return user
