import re

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import Settings
from app.deps import get_current_user, get_db, get_llm, get_owned_case, get_settings
from app.models import Case, Document, User, utcnow
from app.rate_limit import rate_limit
from app.schemas import CaseIn, CaseLawRefOut, CaseOut, CaseSummaryOut, CaseUpdate, DocumentSummaryOut
from app.services import assistant, law_mapping
from app.services.analysis import mark_if_stale
from app.services.export_docx import build_brief_docx
from app.services.llm import LLMClient
from app.services.usage import ensure_quota, record_usage

router = APIRouter(prefix="/cases", tags=["cases"])


def document_summary(doc: Document) -> DocumentSummaryOut:
    out = DocumentSummaryOut.model_validate(doc)
    insights = (doc.analysis or {}).get("insights") or {}
    out.document_type = insights.get("document_type")
    return out


def case_out(case: Case, db: Session, settings: Settings) -> CaseOut:
    if any(mark_if_stale(d, settings.processing_timeout_minutes) for d in case.documents):
        db.commit()
    out = CaseOut.model_validate(case, from_attributes=True)
    out.documents = [document_summary(d) for d in case.documents]
    out.document_count = len(case.documents)
    return out


@router.get("", response_model=list[CaseSummaryOut])
def list_cases(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> list[CaseSummaryOut]:
    counts = select(Document.case_id, func.count(Document.id).label("n")).group_by(Document.case_id).subquery()
    rows = db.execute(
        select(Case, func.coalesce(counts.c.n, 0))
        .outerjoin(counts, counts.c.case_id == Case.id)
        .where(Case.owner_id == user.id)
        .order_by(Case.updated_at.desc())
    ).all()
    result = []
    for case, n in rows:
        item = CaseSummaryOut.model_validate(case)
        item.document_count = n
        result.append(item)
    return result


@router.post("", response_model=CaseOut, status_code=status.HTTP_201_CREATED)
def create_case(
    body: CaseIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> CaseOut:
    case = Case(owner_id=user.id, **body.model_dump())
    db.add(case)
    db.commit()
    return case_out(case, db, settings)


@router.get("/{case_id}", response_model=CaseOut)
def get_case(
    case: Case = Depends(get_owned_case), db: Session = Depends(get_db), settings: Settings = Depends(get_settings)
) -> CaseOut:
    return case_out(case, db, settings)


@router.patch("/{case_id}", response_model=CaseOut)
def update_case(
    body: CaseUpdate,
    case: Case = Depends(get_owned_case),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> CaseOut:
    for field, value in body.model_dump(exclude_unset=True).items():
        if field in {"title", "case_type"} and value is None:
            continue
        setattr(case, field, value)
    db.commit()
    return case_out(case, db, settings)


@router.delete("/{case_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_case(case: Case = Depends(get_owned_case), db: Session = Depends(get_db)) -> None:
    db.delete(case)
    db.commit()


@router.post("/{case_id}/brief", response_model=CaseOut, dependencies=[Depends(rate_limit("brief", 10, 300))])
def generate_brief(
    case: Case = Depends(get_owned_case),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    llm: LLMClient = Depends(get_llm),
    settings: Settings = Depends(get_settings),
) -> CaseOut:
    ready = [d for d in case.documents if d.status == "ready"]
    if not ready:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Upload at least one processed document first.")
    ensure_quota(db, user, "ai_request", settings)
    case.brief = assistant.generate_brief(case, ready, llm)
    case.brief_generated_at = utcnow()
    record_usage(db, user, "ai_request")
    db.commit()
    return case_out(case, db, settings)


@router.get("/{case_id}/brief.docx")
def export_brief(case: Case = Depends(get_owned_case)) -> Response:
    if not case.brief:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Generate the brief first.")
    safe_name = re.sub(r"[^A-Za-z0-9._-]+", "_", case.title)[:80] or "case"
    return Response(
        build_brief_docx(case, case.brief),
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": f'attachment; filename="{safe_name}_brief.docx"'},
    )


@router.get("/{case_id}/laws", response_model=list[CaseLawRefOut])
def case_law_references(case: Case = Depends(get_owned_case)) -> list[CaseLawRefOut]:
    """Every old-law (IPC/CrPC/IEA) reference across the case, with its new-law equivalent."""
    grouped: dict[tuple[str, str], CaseLawRefOut] = {}
    for doc in case.documents:
        for ref in (doc.analysis or {}).get("law_mappings", []):
            key = (ref["old_code"], law_mapping.normalise_section(ref["old_section"]))
            if key not in grouped:
                grouped[key] = CaseLawRefOut(
                    old_code=ref["old_code"], old_section=ref["old_section"], mapping=ref["mapping"], occurrences=[]
                )
            grouped[key].occurrences.append({"document_id": doc.id, "document_name": doc.filename, "page": ref["page"]})
    return list(grouped.values())
