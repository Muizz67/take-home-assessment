import uuid
from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import Role, User

DbSession = Annotated[Session, Depends(get_db)]


def get_current_user(request: Request, db: DbSession) -> User:
    """Prototype identity: the account switcher stores the user id in an HTTP-only cookie.

    Not a secure credential (see README). What matters is that every permission
    below is decided here on the server, never by the UI.
    """
    raw = request.cookies.get(settings.user_cookie)
    try:
        user = db.get(User, uuid.UUID(raw)) if raw else None
    except ValueError:
        user = None
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Choose an account first")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def _require(role: Role):
    def checker(user: CurrentUser) -> User:
        if user.role != role:
            raise HTTPException(status.HTTP_403_FORBIDDEN, f"Only {role} users can do this")
        return user

    return checker


ClaimantUser = Annotated[User, Depends(_require(Role.CLAIMANT))]
StaffUser = Annotated[User, Depends(_require(Role.STAFF))]
