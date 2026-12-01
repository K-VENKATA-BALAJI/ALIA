from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings
from app.deps import get_current_user, get_db, get_settings
from app.models import Payment, User, as_utc, utcnow
from app.rate_limit import rate_limit
from app.routers.auth import user_out
from app.schemas import OrderOut, PlanInfoOut, UserOut, VerifyPaymentIn
from app.services import billing
from app.services.usage import limits_for

router = APIRouter(prefix="/billing", tags=["billing"])


@router.get("/plans", response_model=PlanInfoOut)
def plans(settings: Settings = Depends(get_settings)) -> PlanInfoOut:
    return PlanInfoOut(
        billing_enabled=settings.billing_enabled,
        razorpay_key_id=settings.razorpay_key_id if settings.billing_enabled else None,
        pro_price_inr=settings.pro_price_inr,
        pro_period_days=settings.pro_period_days,
        limits={"free": limits_for("free", settings), "pro": limits_for("pro", settings)},
    )


def _require_billing(settings: Settings) -> None:
    if not settings.billing_enabled:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Payments are not enabled yet.")


@router.post("/orders", response_model=OrderOut, dependencies=[Depends(rate_limit("order", 10, 600))])
def create_order(
    user: User = Depends(get_current_user), db: Session = Depends(get_db), settings: Settings = Depends(get_settings)
) -> OrderOut:
    _require_billing(settings)
    amount = settings.pro_price_inr * 100
    try:
        order_id = billing.create_order(settings, amount_paise=amount, receipt=f"pro-{user.id[:12]}")
    except billing.BillingError as exc:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, str(exc)) from None
    db.add(Payment(user_id=user.id, razorpay_order_id=order_id, plan="pro", amount_paise=amount))
    db.commit()
    return OrderOut(order_id=order_id, amount_paise=amount, currency="INR", key_id=settings.razorpay_key_id or "")


@router.post("/verify", response_model=UserOut, dependencies=[Depends(rate_limit("verify", 20, 600))])
def verify_payment(
    body: VerifyPaymentIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> UserOut:
    _require_billing(settings)
    payment = db.scalar(
        select(Payment).where(Payment.razorpay_order_id == body.razorpay_order_id, Payment.user_id == user.id)
    )
    if payment is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Order not found.")
    if payment.status == "paid":
        return user_out(user, db, settings)  # idempotent
    if not billing.verify_payment_signature(
        order_id=body.razorpay_order_id,
        payment_id=body.razorpay_payment_id,
        signature=body.razorpay_signature,
        key_secret=settings.razorpay_key_secret or "",
    ):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Payment verification failed.")

    now = utcnow()
    current_expiry = as_utc(user.plan_expires_at)
    start = current_expiry if user.plan == "pro" and current_expiry and current_expiry > now else now
    user.plan = "pro"
    user.plan_expires_at = start + timedelta(days=settings.pro_period_days)
    payment.status, payment.razorpay_payment_id, payment.paid_at = "paid", body.razorpay_payment_id, now
    db.commit()
    return user_out(user, db, settings)
