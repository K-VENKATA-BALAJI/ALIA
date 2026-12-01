"""AI features that work across a case: grounded Q&A, explanations, translation and the case brief."""

import re
from datetime import date
from typing import Any

from app.config import Settings
from app.models import Case, ChatMessage, Document
from app.services import prompts
from app.services.llm import LLMClient, LLMError
from app.services.retrieval import Chunk, chunk_document, select_chunks

_SOURCE_MARK_RE = re.compile(r"\[S(\d+)\]")
_DOC_LABEL_RE = re.compile(r"^D(\d+)$")
_HISTORY_TURNS = 6
_EXCERPT_CHARS = 400


def _case_header(case: Case) -> dict[str, str]:
    return {
        "case_title": case.title,
        "case_type": case.case_type,
        "acting_for": f", acting for the {case.acting_for}" if case.acting_for else "",
    }


def answer_question(
    *,
    case: Case,
    documents: list[Document],
    history: list[ChatMessage],
    question: str,
    llm: LLMClient,
    settings: Settings,
) -> tuple[str, list[dict[str, Any]]]:
    chunks: list[Chunk] = []
    for doc in documents:
        chunks.extend(chunk_document(doc.id, doc.filename, doc.pages, start_order=len(chunks)))
    if not chunks:
        raise LLMError("There is no readable text in this case file yet.")

    selected = select_chunks(chunks, question, settings.qa_context_chars)
    labelled = {f"S{i}": chunk for i, chunk in enumerate(selected, start=1)}
    sources_text = "\n\n".join(
        f"[{label}] ({chunk.document_name}, page {chunk.page})\n{chunk.text}" for label, chunk in labelled.items()
    )
    recent = history[-_HISTORY_TURNS:]
    history_text = (
        "PREVIOUS CONVERSATION:\n" + "\n".join(f"{m.role.upper()}: {m.content[:1500]}" for m in recent) + "\n\n"
        if recent
        else ""
    )

    raw = llm.generate_json(
        task="question_answer",
        system=prompts.BASE_SYSTEM,
        prompt=prompts.QUESTION_ANSWER.format(
            **_case_header(case), history=history_text, sources=sources_text, question=question
        ),
        temperature=0.2,
        max_output_tokens=4096,
    )
    answer = str(raw.get("answer") or "").strip()
    if not answer:
        raise LLMError("The AI could not answer this question. Please rephrase it.")

    cited = {f"S{n}" for n in _SOURCE_MARK_RE.findall(answer)}
    cited |= {s for s in raw.get("sources_used") or [] if isinstance(s, str)}
    sources = [
        {
            "label": label,
            "document_id": chunk.document_id,
            "document_name": chunk.document_name,
            "page": chunk.page,
            "excerpt": chunk.text[:_EXCERPT_CHARS],
        }
        for label, chunk in labelled.items()
        if label in cited
    ]
    return answer, sources


def explain_text(text: str, llm: LLMClient) -> str:
    return llm.generate_text(
        task="explain", system=prompts.BASE_SYSTEM, prompt=prompts.EXPLAIN.format(text=text), max_output_tokens=2048
    )


def translate_page(text: str, llm: LLMClient) -> str:
    return llm.generate_text(
        task="translate",
        system=prompts.BASE_SYSTEM,
        prompt=prompts.TRANSLATE.format(text=text),
        temperature=0.0,
        max_output_tokens=8192,
    )


def _document_notes(label: str, doc: Document) -> str:
    insights = (doc.analysis or {}).get("insights")
    if not insights:
        text = "\n".join(doc.pages)[:6000]
        return f"[{label}] {doc.filename} (no AI analysis available; raw text follows)\n{text}"
    dates = "\n".join(f"  - {d['date']}: {d['event']}" for d in insights.get("key_dates", []))
    facts = "\n".join(f"  - {f}" for f in insights.get("facts", []))
    issues = "\n".join(f"  - {i}" for i in insights.get("issues", []))
    return (
        f"[{label}] {doc.filename}\n"
        f"Type: {insights.get('document_type')}; Court: {insights.get('court')}; Date: {insights.get('date')}\n"
        f"Summary: {insights.get('summary')}\n"
        f"Facts:\n{facts}\nIssues:\n{issues}\nDecision: {insights.get('decision')}\nKey dates:\n{dates}"
    )


def _sort_key(item: dict[str, Any]) -> tuple[int, str]:
    try:
        return (0, date.fromisoformat(item["date"]).isoformat())
    except (ValueError, TypeError):
        return (1, str(item.get("date", "")))


def generate_brief(case: Case, documents: list[Document], llm: LLMClient) -> dict[str, Any]:
    labels = {f"D{i}": doc for i, doc in enumerate(documents, start=1)}
    perspective = (
        f"The advocate is acting for the {case.acting_for}; frame the synopsis from that side while staying factual."
        if case.acting_for
        else "Write the synopsis neutrally."
    )
    raw = llm.generate_json(
        task="case_brief",
        system=prompts.BASE_SYSTEM,
        prompt=prompts.CASE_BRIEF.format(
            case_type=case.case_type,
            perspective=perspective,
            case_title=case.title,
            court=case.court or "not specified",
            case_number=case.case_number or "not specified",
            notes=(case.notes or "none")[:3000],
            documents="\n\n".join(_document_notes(label, doc) for label, doc in labels.items()),
        ),
        temperature=0.2,
    )

    list_of_dates = []
    for item in raw.get("list_of_dates") or []:
        if not isinstance(item, dict) or not item.get("event"):
            continue
        source_doc = labels.get(str(item.get("source", "")).strip())
        list_of_dates.append(
            {
                "date": str(item.get("date") or ""),
                "event": str(item["event"]),
                "document_id": source_doc.id if source_doc else None,
                "document_name": source_doc.filename if source_doc else None,
            }
        )
    list_of_dates.sort(key=_sort_key)

    def str_list(key: str) -> list[str]:
        return [str(x) for x in raw.get(key) or [] if x]

    synopsis = str(raw.get("synopsis") or "").strip()
    if not synopsis:
        raise LLMError("The AI could not prepare the brief. Please retry.")
    return {
        "synopsis": synopsis,
        "list_of_dates": list_of_dates,
        "issues": str_list("issues"),
        "gaps": str_list("gaps"),
    }
