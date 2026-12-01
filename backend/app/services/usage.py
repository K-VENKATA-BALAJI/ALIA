"""Plans and monthly quotas."""

from datetime import UTC, datetime
from typing import Literal

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import Settings
from app.models import UsageEvent, User, as_utc, utcnow

UsageKind = Literal["document", "ai_request"]


def effective_plan(user: User, now: datetime | None = None) -> str:
    now = now or utcnow()
    expires = as_utc(user.plan_expires_at)
    return "pro" if user.plan == "pro" and expires is not None and expires > now else "free"


def limits_for(plan: str, settings: Settings) -> dict[UsageKind, int]:
    if plan == "pro":
        return {"document": settings.pro_documents_per_month, "ai_request": settings.pro_ai_requests_per_month}
    return {"document": settings.free_documents_per_month, "ai_request": settings.free_ai_requests_per_month}


def _month_start(now: datetime) -> datetime:
    return datetime(now.year, now.month, 1, tzinfo=UTC)


def used_this_month(db: Session, user_id: str, kind: UsageKind) -> int:
    start = _month_start(utcnow())
    stmt = select(func.count()).where(
        UsageEvent.user_id == user_id, UsageEvent.kind == kind, UsageEvent.created_at >= start
    )
    return db.scalar(stmt) or 0


def usage_summary(db: Session, user: User, settings: Settings) -> dict[str, int]:
    limits = limits_for(effective_plan(user), settings)
    return {
        "documents_used": used_this_month(db, user.id, "document"),
        "documents_limit": limits["document"],
        "ai_requests_used": used_this_month(db, user.id, "ai_request"),
        "ai_requests_limit": limits["ai_request"],
    }


def ensure_quota(db: Session, user: User, kind: UsageKind, settings: Settings) -> None:
    plan = effective_plan(user)
    limit = limits_for(plan, settings)[kind]
    if used_this_month(db, user.id, kind) >= limit:
        what = "document uploads" if kind == "document" else "AI requests"
        hint = " Upgrade to Pro for higher limits." if plan == "free" else ""
        raise HTTPException(status.HTTP_402_PAYMENT_REQUIRED, f"You have used all {limit} {what} for this month.{hint}")


def record_usage(db: Session, user: User, kind: UsageKind) -> None:
    db.add(UsageEvent(user_id=user.id, kind=kind))
