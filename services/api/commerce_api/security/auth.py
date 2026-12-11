import hashlib
import re
from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from commerce_api.errors import ApiError
from commerce_api.persistence.database import get_session
from commerce_api.persistence.models import User

bearer = HTTPBearer(auto_error=False, description="Locally provisioned opaque API token")
TOKEN_PATTERN = re.compile(r"crl_[A-Za-z0-9_-]{43}")


def digest_token(token: str) -> str:
    return hashlib.sha256(token.encode("ascii")).hexdigest()


def current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    session: Annotated[Session, Depends(get_session)],
) -> User:
    if credentials is None or not TOKEN_PATTERN.fullmatch(credentials.credentials):
        raise ApiError(401, "AUTHENTICATION_REQUIRED", "A valid Bearer token is required")
    user = session.scalar(
        select(User).where(
            User.token_digest == digest_token(credentials.credentials),
            User.active.is_(True),
        )
    )
    if user is None:
        raise ApiError(401, "AUTHENTICATION_REQUIRED", "A valid Bearer token is required")
    return user
