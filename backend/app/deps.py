"""FastAPI dependencies: settings, DB session, AI client, current user and ownership checks."""

from collections.abc import Iterator

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings
from app.models import Case, Document, User
from app.security import decode_access_token
from app.services.llm import LLMClient

SESSION_COOKIE = "alia_session"


def get_settings(request: Request) -> Settings:
    return request.app.state.settings


def get_db(request: Request) -> Iterator[Session]:
    with request.app.state.session_factory() as db:
        yield db


def get_llm(request: Request) -> LLMClient:
    return request.app.state.llm


def get_current_user(
    request: Request, db: Session = Depends(get_db), settings: Settings = Depends(get_settings)
) -> User:
    token = request.cookies.get(SESSION_COOKIE)
    user_id = decode_access_token(token, settings) if token else None
    user = db.get(User, user_id) if user_id else None
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Please sign in.")
    return user


def get_owned_case(case_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> Case:
    case = db.scalar(select(Case).where(Case.id == case_id, Case.owner_id == user.id))
    if case is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Case not found.")
    return case


def get_owned_document(
    document_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> Document:
    doc = db.scalar(select(Document).join(Case).where(Document.id == document_id, Case.owner_id == user.id))
    if doc is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Document not found.")
    return doc
