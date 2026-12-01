from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.config import Settings
from app.deps import get_current_user, get_db, get_llm, get_owned_case, get_settings
from app.models import Case, ChatMessage, User
from app.rate_limit import rate_limit
from app.schemas import ExplainIn, ExplainOut, MessageOut, QuestionIn
from app.services import assistant
from app.services.llm import LLMClient
from app.services.usage import ensure_quota, record_usage

router = APIRouter(tags=["assistant"])


@router.get("/cases/{case_id}/messages", response_model=list[MessageOut])
def list_messages(case: Case = Depends(get_owned_case)) -> list[ChatMessage]:
    return case.messages


@router.post(
    "/cases/{case_id}/messages",
    response_model=list[MessageOut],
    dependencies=[Depends(rate_limit("ask", 20, 60))],
)
def ask_question(
    body: QuestionIn,
    case: Case = Depends(get_owned_case),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    llm: LLMClient = Depends(get_llm),
    settings: Settings = Depends(get_settings),
) -> list[ChatMessage]:
    """Answers a question from the case documents. Returns the new [question, answer] pair."""
    ready = [d for d in case.documents if d.status == "ready"]
    if not ready:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Upload at least one processed document first.")
    ensure_quota(db, user, "ai_request", settings)

    question = body.question.strip()
    answer, sources = assistant.answer_question(
        case=case, documents=ready, history=list(case.messages), question=question, llm=llm, settings=settings
    )
    user_msg = ChatMessage(case_id=case.id, role="user", content=question, sources=[])
    reply = ChatMessage(case_id=case.id, role="assistant", content=answer, sources=sources)
    db.add_all([user_msg, reply])
    record_usage(db, user, "ai_request")
    db.commit()
    return [user_msg, reply]


@router.delete("/cases/{case_id}/messages", status_code=status.HTTP_204_NO_CONTENT)
def clear_messages(case: Case = Depends(get_owned_case), db: Session = Depends(get_db)) -> None:
    db.execute(delete(ChatMessage).where(ChatMessage.case_id == case.id))
    db.commit()


@router.post("/explain", response_model=ExplainOut, dependencies=[Depends(rate_limit("explain", 30, 60))])
def explain(
    body: ExplainIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    llm: LLMClient = Depends(get_llm),
    settings: Settings = Depends(get_settings),
) -> ExplainOut:
    ensure_quota(db, user, "ai_request", settings)
    explanation = assistant.explain_text(body.text.strip(), llm)
    record_usage(db, user, "ai_request")
    db.commit()
    return ExplainOut(explanation=explanation)
