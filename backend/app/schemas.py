"""Request and response models (the public API contract)."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class _Out(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---------- Auth ----------


class RegisterIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=1, max_length=120)

    @field_validator("password")
    @classmethod
    def _bcrypt_limit(cls, value: str) -> str:
        if len(value.encode()) > 72:
            raise ValueError("Password is too long (max 72 bytes).")
        return value

    @field_validator("full_name")
    @classmethod
    def _strip(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Name is required.")
        return value


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class DeleteAccountIn(BaseModel):
    password: str = Field(min_length=1, max_length=128)


class UsageOut(BaseModel):
    documents_used: int
    documents_limit: int
    ai_requests_used: int
    ai_requests_limit: int


class UserOut(BaseModel):
    id: str
    email: str
    full_name: str
    plan: str
    plan_expires_at: datetime | None
    usage: UsageOut


# ---------- Cases ----------

CaseType = Literal["criminal", "civil"]


class CaseIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    case_type: CaseType
    court: str | None = Field(default=None, max_length=200)
    case_number: str | None = Field(default=None, max_length=100)
    acting_for: str | None = Field(default=None, max_length=100)
    notes: str | None = Field(default=None, max_length=5000)


class CaseUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    case_type: CaseType | None = None
    court: str | None = Field(default=None, max_length=200)
    case_number: str | None = Field(default=None, max_length=100)
    acting_for: str | None = Field(default=None, max_length=100)
    notes: str | None = Field(default=None, max_length=5000)


class DocumentSummaryOut(_Out):
    id: str
    case_id: str
    filename: str
    language: str
    status: str
    error: str | None
    page_count: int
    ocr_pages: list[int]
    created_at: datetime
    document_type: str | None = None


class CaseSummaryOut(_Out):
    id: str
    title: str
    case_type: str
    court: str | None
    case_number: str | None
    acting_for: str | None
    created_at: datetime
    updated_at: datetime
    document_count: int = 0


class CaseOut(CaseSummaryOut):
    notes: str | None
    brief: dict[str, Any] | None
    brief_generated_at: datetime | None
    documents: list[DocumentSummaryOut]


# ---------- Documents ----------


class DocumentOut(DocumentSummaryOut):
    analysis: dict[str, Any] | None


class PagesOut(BaseModel):
    pages: list[str]
    ocr_pages: list[int]


class TranslationOut(BaseModel):
    page: int
    text: str


# ---------- Assistant ----------


class QuestionIn(BaseModel):
    question: str = Field(min_length=2, max_length=2000)


class SourceOut(BaseModel):
    label: str
    document_id: str
    document_name: str
    page: int
    excerpt: str


class MessageOut(_Out):
    id: str
    role: str
    content: str
    sources: list[SourceOut]
    created_at: datetime


class ExplainIn(BaseModel):
    text: str = Field(min_length=2, max_length=4000)


class ExplainOut(BaseModel):
    explanation: str


# ---------- Laws ----------


class LawMappingOut(BaseModel):
    old_code: str
    old_section: str
    new_code: str
    new_section: str | None
    subject: str
    note: str | None


class CaseLawRefOut(BaseModel):
    old_code: str
    old_section: str
    mapping: LawMappingOut | None
    occurrences: list[dict[str, Any]]  # [{document_id, document_name, page}]


# ---------- Billing ----------


class PlanInfoOut(BaseModel):
    billing_enabled: bool
    razorpay_key_id: str | None
    pro_price_inr: int
    pro_period_days: int
    limits: dict[str, dict[str, int]]


class OrderOut(BaseModel):
    order_id: str
    amount_paise: int
    currency: str
    key_id: str


class VerifyPaymentIn(BaseModel):
    razorpay_order_id: str = Field(max_length=64)
    razorpay_payment_id: str = Field(max_length=64)
    razorpay_signature: str = Field(max_length=128)
