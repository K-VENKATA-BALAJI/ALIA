from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.config import Settings
from app.deps import SESSION_COOKIE, get_current_user, get_db, get_settings
from app.models import Payment, User
from app.rate_limit import rate_limit
from app.schemas import DeleteAccountIn, LoginIn, RegisterIn, UserOut
from app.security import create_access_token, hash_password, verify_password
from app.services.usage import effective_plan, usage_summary

router = APIRouter(prefix="/auth", tags=["auth"])


def _set_session_cookie(response: Response, user: User, settings: Settings) -> None:
    response.set_cookie(
        SESSION_COOKIE,
        create_access_token(user.id, settings),
        max_age=settings.jwt_expiry_hours * 3600,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        path="/api",
    )


def user_out(user: User, db: Session, settings: Settings) -> UserOut:
    plan = effective_plan(user)
    return UserOut(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        plan=plan,
        plan_expires_at=user.plan_expires_at if plan == "pro" else None,
        usage=usage_summary(db, user, settings),
    )


@router.post(
    "/register",
    response_model=UserOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(rate_limit("register", 5, 3600))],
)
def register(
    body: RegisterIn, response: Response, db: Session = Depends(get_db), settings: Settings = Depends(get_settings)
) -> UserOut:
    email = body.email.lower()
    if db.scalar(select(User.id).where(func.lower(User.email) == email)):
        raise HTTPException(status.HTTP_409_CONFLICT, "An account with this email already exists.")
    user = User(email=email, full_name=body.full_name, password_hash=hash_password(body.password))
    db.add(user)
    db.commit()
    _set_session_cookie(response, user, settings)
    return user_out(user, db, settings)


@router.post("/login", response_model=UserOut, dependencies=[Depends(rate_limit("login", 10, 300))])
def login(
    body: LoginIn, response: Response, db: Session = Depends(get_db), settings: Settings = Depends(get_settings)
) -> UserOut:
    user = db.scalar(select(User).where(func.lower(User.email) == body.email.lower()))
    if not verify_password(body.password, user.password_hash if user else None) or user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Incorrect email or password.")
    _set_session_cookie(response, user, settings)
    return user_out(user, db, settings)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(response: Response) -> None:
    response.delete_cookie(SESSION_COOKIE, path="/api")


@router.get("/me", response_model=UserOut)
def me(
    user: User = Depends(get_current_user), db: Session = Depends(get_db), settings: Settings = Depends(get_settings)
) -> UserOut:
    return user_out(user, db, settings)


@router.delete("/me", status_code=status.HTTP_204_NO_CONTENT, dependencies=[Depends(rate_limit("delete", 5, 3600))])
def delete_account(
    body: DeleteAccountIn,
    response: Response,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    """Permanently deletes the account and all cases, documents and chats (DPDP right to erasure)."""
    if not verify_password(body.password, user.password_hash):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Incorrect password.")
    db.execute(update(Payment).where(Payment.user_id == user.id).values(user_id=None))
    db.delete(user)
    db.commit()
    response.delete_cookie(SESSION_COOKIE, path="/api")
