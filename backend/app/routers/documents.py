import re
import unicodedata

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, Request, UploadFile, status
from sqlalchemy.orm import Session

from app.config import Settings
from app.deps import get_current_user, get_db, get_llm, get_owned_case, get_owned_document, get_settings
from app.models import Case, Document, User
from app.rate_limit import rate_limit
from app.routers.cases import document_summary
from app.schemas import DocumentOut, PagesOut, TranslationOut
from app.services import assistant
from app.services.analysis import mark_if_stale, process_document, reanalyse_document
from app.services.llm import LLMClient
from app.services.pdf_extractor import SUPPORTED_LANGUAGES, is_pdf
from app.services.usage import ensure_quota, record_usage

router = APIRouter(tags=["documents"])


def _display_filename(name: str | None) -> str:
    """The filename is only ever displayed, never used as a path."""
    base = re.split(r"[\\/]", name or "")[-1]
    base = "".join(ch for ch in base if unicodedata.category(ch)[0] != "C").strip()
    return base[:200] or "document.pdf"


def document_out(doc: Document) -> DocumentOut:
    return DocumentOut(**document_summary(doc).model_dump(), analysis=doc.analysis)


@router.post(
    "/cases/{case_id}/documents",
    response_model=DocumentOut,
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[Depends(rate_limit("upload", 30, 600))],
)
def upload_document(
    request: Request,
    background: BackgroundTasks,
    file: UploadFile = File(...),
    language: str = Form("eng"),
    case: Case = Depends(get_owned_case),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    llm: LLMClient = Depends(get_llm),
    settings: Settings = Depends(get_settings),
) -> DocumentOut:
    if language not in SUPPORTED_LANGUAGES:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Unsupported document language.")
    ensure_quota(db, user, "document", settings)

    data = file.file.read(settings.max_upload_bytes + 1)
    if len(data) > settings.max_upload_bytes:
        raise HTTPException(
            status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, f"Files must be under {settings.max_upload_mb} MB."
        )
    if not is_pdf(data):
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, "Only PDF files are supported.")

    doc = Document(case_id=case.id, filename=_display_filename(file.filename), language=language, status="processing")
    db.add(doc)
    record_usage(db, user, "document")
    db.commit()

    background.add_task(process_document, doc.id, data, request.app.state.session_factory, llm, settings)
    return document_out(doc)


@router.get("/documents/{document_id}", response_model=DocumentOut)
def get_document(
    doc: Document = Depends(get_owned_document),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> DocumentOut:
    if mark_if_stale(doc, settings.processing_timeout_minutes):
        db.commit()
    return document_out(doc)


@router.get("/documents/{document_id}/pages", response_model=PagesOut)
def get_pages(doc: Document = Depends(get_owned_document)) -> PagesOut:
    return PagesOut(pages=doc.pages or [], ocr_pages=doc.ocr_pages or [])


@router.delete("/documents/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(doc: Document = Depends(get_owned_document), db: Session = Depends(get_db)) -> None:
    db.delete(doc)
    db.commit()


@router.post(
    "/documents/{document_id}/reanalyse",
    response_model=DocumentOut,
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[Depends(rate_limit("reanalyse", 10, 600))],
)
def reanalyse(
    request: Request,
    background: BackgroundTasks,
    doc: Document = Depends(get_owned_document),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    llm: LLMClient = Depends(get_llm),
    settings: Settings = Depends(get_settings),
) -> DocumentOut:
    if doc.status == "processing":
        raise HTTPException(status.HTTP_409_CONFLICT, "This document is still being processed.")
    if not doc.pages:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, "No text was extracted from this file. Please upload it again."
        )
    ensure_quota(db, user, "ai_request", settings)
    record_usage(db, user, "ai_request")
    doc.status, doc.error = "processing", None
    db.commit()
    background.add_task(reanalyse_document, doc.id, request.app.state.session_factory, llm, settings)
    return document_out(doc)


@router.post(
    "/documents/{document_id}/pages/{page}/translate",
    response_model=TranslationOut,
    dependencies=[Depends(rate_limit("translate", 30, 300))],
)
def translate_page(
    page: int,
    doc: Document = Depends(get_owned_document),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    llm: LLMClient = Depends(get_llm),
    settings: Settings = Depends(get_settings),
) -> TranslationOut:
    pages = doc.pages or []
    if not 1 <= page <= len(pages):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Page not found.")
    cached = (doc.translations or {}).get(str(page))
    if cached:
        return TranslationOut(page=page, text=cached)
    if not pages[page - 1].strip():
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "This page has no text to translate.")
    ensure_quota(db, user, "ai_request", settings)
    text = assistant.translate_page(pages[page - 1], llm)
    doc.translations = {**(doc.translations or {}), str(page): text}
    record_usage(db, user, "ai_request")
    db.commit()
    return TranslationOut(page=page, text=text)
