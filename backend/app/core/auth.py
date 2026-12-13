"""Authentication, JWT validation, organization isolation, and RBAC."""

from datetime import datetime, timedelta, timezone
from typing import Optional
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt
from passlib.context import CryptContext
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_db
from app.models.db_models import Organization, User

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
bearer_scheme = HTTPBearer(auto_error=False)

ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    settings = get_settings()
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + (expires_delta or timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES))
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, settings.app_secret_key, algorithm=ALGORITHM)


def decode_token(token: str) -> dict:
    settings = get_settings()
    # Try Supabase JWT secret first if configured, else app_secret_key
    secrets = [s for s in [settings.supabase_jwt_secret, settings.app_secret_key] if s]
    last_err = None
    for secret in secrets:
        try:
            return jwt.decode(token, secret, algorithms=[ALGORITHM], options={"verify_aud": False})
        except JWTError as e:
            last_err = e
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired authentication token",
    ) from last_err


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
        )
    payload = decode_token(credentials.credentials)
    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token subject")

    user = db.query(User).filter(User.id == user_id, User.is_active.is_(True)).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found or inactive")
    return user


def require_role(*allowed_roles: str):
    def _checker(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{current_user.role}' lacks permission. Required: {allowed_roles}",
            )
        return current_user

    return _checker


def ensure_default_org_and_admin(db: Session) -> None:
    """Seed a default builder organization and demo architect account for first run."""
    org = db.query(Organization).filter(Organization.slug == "tn-builders-demo").first()
    if not org:
        org = Organization(
            id="org_tn_builders_demo",
            name="Tamil Nadu Builders & Architects",
            slug="tn-builders-demo",
        )
        db.add(org)
        db.flush()

    user = db.query(User).filter(User.email == "architect@vastucad.in").first()
    if not user:
        user = User(
            id="user_demo_architect",
            org_id=org.id,
            email="architect@vastucad.in",
            full_name="Ar. Karthik Sundaram",
            hashed_password=hash_password("VastuCAD@2026"),
            role="admin",
            language_pref="en",
        )
        db.add(user)
    db.commit()
