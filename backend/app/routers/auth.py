from fastapi import APIRouter, HTTPException, Response
from sqlalchemy import select

from app.config import settings
from app.deps import CurrentUser, DbSession
from app.models import User
from app.schemas import SwitchIn, UserOut

router = APIRouter(prefix="/auth", tags=["auth"])


@router.get("/users", response_model=list[UserOut])
def list_demo_users(db: DbSession):
    return db.scalars(select(User).order_by(User.role, User.full_name)).all()


@router.post("/switch", response_model=UserOut)
def switch_account(body: SwitchIn, response: Response, db: DbSession):
    user = db.get(User, body.user_id)
    if user is None:
        raise HTTPException(404, "User not found")
    response.set_cookie(settings.user_cookie, str(user.id), httponly=True, samesite="lax", max_age=8 * 3600)
    return user


@router.get("/me", response_model=UserOut)
def me(user: CurrentUser):
    return user
