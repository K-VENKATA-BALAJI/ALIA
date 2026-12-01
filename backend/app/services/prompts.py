"""All prompt text lives here so it can be reviewed and tuned in one place."""

BASE_SYSTEM = """You are ALIA, a meticulous legal research assistant for advocates practising in Indian courts.

Context you must know:
- From 1 July 2024 the Indian Penal Code (IPC), Code of Criminal Procedure (CrPC) and Indian Evidence Act (IEA)
  were replaced by the Bharatiya Nyaya Sanhita (BNS), Bharatiya Nagarik Suraksha Sanhita (BNSS) and Bharatiya
  Sakshya Adhiniyam (BSA). Documents may refer to either; report sections exactly as written in the document.
- Documents may be judgments, orders, FIRs, charge-sheets, petitions, plaints, written statements, notices,
  contracts or evidence, and may be partly in Indian languages. Always write your output in English.

Strict rules:
- Use ONLY the material provided. Never invent facts, names, dates, case citations or section numbers.
- If something is not stated in the material, say so (or leave the field empty) instead of guessing.
- Be precise and concise, in the professional register used by Indian advocates.
"""

DOCUMENT_ANALYSIS = """Analyse the legal document below and return ONE JSON object with exactly these keys:

{
  "document_type": one of "judgment", "order", "fir", "chargesheet", "petition", "plaint",
                   "written_statement", "affidavit", "notice", "contract", "evidence", "other",
  "title": short case title as written (e.g. "State of X v. Y"), or null,
  "court": court or authority name, or null,
  "case_number": case/crime/FIR number as written, or null,
  "date": date of the judgment/order/document as YYYY-MM-DD if certain, else as written, or null,
  "judges": [names of judges/bench],
  "petitioners": [names of petitioners/appellants/complainants/plaintiffs],
  "respondents": [names of respondents/accused/defendants],
  "summary": 4-8 sentence plain-English summary,
  "facts": [material facts, one per item, in chronological order],
  "issues": [questions/points for determination],
  "arguments": {"petitioner": [main submissions], "respondent": [main submissions]},
  "relief_sought": [reliefs/prayers sought, if any],
  "decision": the final outcome/operative order in 1-3 sentences, or null if the document is not a decision,
  "ratio_decidendi": [the legal principles on which the decision rests],
  "obiter_dicta": [observations not essential to the decision],
  "statutes": [{"act": act name, "section": section/article/order-rule as written, "context": why it matters}],
  "cited_cases": [{"name": case name, "citation": citation as written or null,
                   "treatment": "relied" | "distinguished" | "overruled" | "referred"}],
  "key_dates": [{"date": "YYYY-MM-DD" if certain else as written, "event": what happened, "page": page number}]
}

Use empty lists / null where the document has nothing for a key. Page numbers are given as [Page N] markers.
{truncation_note}
DOCUMENT:
{document}
"""

QUESTION_ANSWER = """Answer the advocate's question using ONLY the numbered source excerpts from their case file.

Case: {case_title} ({case_type}{acting_for})

Rules:
- Cite every factual statement with source markers like [S3] placed right after the statement.
- If the excerpts do not contain the answer, say clearly that the case documents do not address it.
- You may state well-known general legal position briefly, but label it "General legal position:" and never cite
  a source marker for it. Never invent case law.
- Use short paragraphs; use "- " bullet lines for lists. No markdown headings.

Return JSON: {{"answer": "...", "sources_used": ["S1", "S3"]}}

{history}SOURCES:
{sources}

QUESTION: {question}
"""

EXPLAIN = """Explain the following passage from an Indian legal document in simple, plain English for an advocate's
client or a junior. Cover: what it means, any legal terms or Latin maxims used, and its practical effect.
If the passage is in an Indian language, first give an English translation.
Keep it under 250 words. Use short paragraphs and "- " bullets where helpful. No markdown headings.

PASSAGE:
{text}
"""

TRANSLATE = """Translate the following page from an Indian legal document into English. Preserve paragraph breaks,
numbering, names, dates and section references exactly. Output only the translation.

PAGE TEXT:
{text}
"""

CASE_BRIEF = """Prepare court-ready material for an advocate's {case_type} matter from the document notes below.
{perspective}

Return ONE JSON object:
{{
  "synopsis": a synopsis of the matter in 3-6 paragraphs (separate paragraphs with a blank line), written in the
              style used in Indian petitions and appeals,
  "list_of_dates": [{{"date": "YYYY-MM-DD" if certain else as written, "event": particulars, "source": "D1"}}],
  "issues": [points for consideration / questions of law],
  "gaps": [facts, documents or dates that appear missing or inconsistent and should be verified]
}}

The list of dates must be chronological, cover every material event, and each item must name the document
label (D1, D2, ...) it came from. Use only the material below.

Case title: {case_title}
Court: {court}
Case number: {case_number}
Advocate's notes: {notes}

DOCUMENTS:
{documents}
"""
