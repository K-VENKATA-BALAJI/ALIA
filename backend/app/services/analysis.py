"""Document processing pipeline: extract text -> deterministic parsing -> AI insights."""

import logging
from datetime import timedelta
from typing import Annotated, Any

from pydantic import BaseModel, BeforeValidator, ConfigDict, ValidationError
from sqlalchemy.orm import Session, sessionmaker

from app.config import Settings
from app.models import Document, as_utc, utcnow
from app.services import law_mapping, legal_parser, prompts
from app.services.llm import LLMClient, LLMError
from app.services.pdf_extractor import PdfError, extract_pdf

log = logging.getLogger(__name__)


def _none_to_list(value: Any) -> Any:
    return [] if value is None else value


def _none_to_str(value: Any) -> Any:
    return "" if value is None else value


StrList = Annotated[list[str], BeforeValidator(_none_to_list)]


class _Lenient(BaseModel):
    model_config = ConfigDict(extra="ignore", coerce_numbers_to_str=True)


class StatuteCited(_Lenient):
    act: str = ""
    section: str = ""
    context: str | None = None


class CaseCited(_Lenient):
    name: str = ""
    citation: str | None = None
    treatment: str | None = None


class KeyDate(_Lenient):
    date: Annotated[str, BeforeValidator(_none_to_str)] = ""
    event: str = ""
    page: int | None = None


class Arguments(_Lenient):
    petitioner: StrList = []
    respondent: StrList = []


class DocumentInsights(_Lenient):
    document_type: Annotated[str, BeforeValidator(lambda v: v or "other")] = "other"
    title: str | None = None
    court: str | None = None
    case_number: str | None = None
    date: str | None = None
    judges: StrList = []
    petitioners: StrList = []
    respondents: StrList = []
    summary: Annotated[str, BeforeValidator(_none_to_str)] = ""
    facts: StrList = []
    issues: StrList = []
    arguments: Annotated[Arguments, BeforeValidator(lambda v: v or {})] = Arguments()
    relief_sought: StrList = []
    decision: str | None = None
    ratio_decidendi: StrList = []
    obiter_dicta: StrList = []
    statutes: Annotated[list[StatuteCited], BeforeValidator(_none_to_list)] = []
    cited_cases: Annotated[list[CaseCited], BeforeValidator(_none_to_list)] = []
    key_dates: Annotated[list[KeyDate], BeforeValidator(_none_to_list)] = []


def mark_if_stale(doc: Document, timeout_minutes: int) -> bool:
    """Background jobs die with the process on restart; surface those as failed instead of spinning forever."""
    created = as_utc(doc.created_at)
    if doc.status == "processing" and created and utcnow() - created > timedelta(minutes=timeout_minutes):
        doc.status, doc.error = "failed", "Processing was interrupted. Please upload the file again."
        return True
    return False


def format_pages(pages: list[str], max_chars: int) -> tuple[str, bool]:
    parts: list[str] = []
    used = 0
    for number, text in enumerate(pages, start=1):
        block = f"[Page {number}]\n{text}\n"
        if used + len(block) > max_chars:
            return "".join(parts), True
        parts.append(block)
        used += len(block)
    return "".join(parts), False


def ai_insights(pages: list[str], llm: LLMClient, settings: Settings) -> dict[str, Any]:
    document, truncated = format_pages(pages, settings.llm_max_input_chars)
    note = "NOTE: the document was too long and has been cut off; analyse the part provided.\n" if truncated else ""
    raw = llm.generate_json(
        task="document_analysis",
        system=prompts.BASE_SYSTEM,
        prompt=prompts.DOCUMENT_ANALYSIS.replace("{truncation_note}", note).replace("{document}", document),
    )
    try:
        return DocumentInsights.model_validate(raw).model_dump()
    except ValidationError:
        log.warning("Document analysis JSON did not match schema")
        raise LLMError("The AI analysis came back incomplete. Please retry.") from None


def analyse_pages(pages: list[str], llm: LLMClient, settings: Settings) -> dict[str, Any]:
    statute_refs = legal_parser.find_statute_refs(pages)
    result: dict[str, Any] = {
        "title_guess": legal_parser.guess_case_title(pages),
        "statutes_detected": [{"code": r.code, "section": r.section, "page": r.page} for r in statute_refs],
        "citations_detected": [{"citation": c.citation, "page": c.page} for c in legal_parser.find_citations(pages)],
        "law_mappings": law_mapping.map_references(statute_refs),
        "insights": None,
        "insights_error": None,
    }
    try:
        result["insights"] = ai_insights(pages, llm, settings)
    except LLMError as exc:
        result["insights_error"] = str(exc)
    return result


def process_document(
    document_id: str, data: bytes, session_factory: sessionmaker[Session], llm: LLMClient, settings: Settings
) -> None:
    """Background job. Never raises: failures are recorded on the document."""
    with session_factory() as db:
        doc = db.get(Document, document_id)
        if doc is None:  # deleted before processing started
            return
        try:
            extracted = extract_pdf(
                data,
                language=doc.language,
                max_pages=settings.max_pages,
                ocr_enabled=settings.ocr_enabled,
                ocr_dpi=settings.ocr_dpi,
            )
        except PdfError as exc:
            doc.status, doc.error = "failed", str(exc)
            db.commit()
            return
        except Exception:
            log.exception("Unexpected error extracting document %s", document_id)
            doc.status, doc.error = "failed", "We could not process this file. Please try again."
            db.commit()
            return

        doc.pages = extracted.pages
        doc.page_count = len(extracted.pages)
        doc.ocr_pages = extracted.ocr_pages
        db.commit()

        try:
            doc.analysis = analyse_pages(extracted.pages, llm, settings)
            doc.status, doc.error = "ready", None
        except Exception:
            log.exception("Unexpected error analysing document %s", document_id)
            doc.status, doc.error = "failed", "Analysis failed. Please retry."
        db.commit()


def reanalyse_document(
    document_id: str, session_factory: sessionmaker[Session], llm: LLMClient, settings: Settings
) -> None:
    with session_factory() as db:
        doc = db.get(Document, document_id)
        if doc is None:
            return
        try:
            doc.analysis = analyse_pages(doc.pages, llm, settings)
            doc.status, doc.error = "ready", None
        except Exception:
            log.exception("Unexpected error re-analysing document %s", document_id)
            doc.status, doc.error = "failed", "Analysis failed. Please retry."
        db.commit()
