# ALIA — AI case-file assistant for Indian advocates

Upload a case bundle (FIR, charge-sheet, plaint, orders, judgments) and ALIA prepares:

- **List of Dates & Events + Synopsis** — court-ready, from your client's side, exportable to Word.
- **Document breakdown** — facts, issues, arguments, decision, ratio decidendi, obiter, statutes, cited cases.
- **Ask the case file** — answers grounded only in your documents, every claim linked to its page.
- **IPC → BNS / CrPC → BNSS / Evidence Act → BSA** — old sections found in your documents, mapped from a curated table (never AI-guessed), plus a section converter.
- **Indian languages** — OCR for scanned Hindi, Telugu, Tamil, Kannada, Malayalam, Marathi, Bengali, Gujarati; page translation.
- **Select-to-explain** — highlight any passage for a plain-English explanation.
- **Plans & payments** — Free / Pro quotas, Razorpay (UPI, cards).

## Architecture

```
frontend/   React 19 + TypeScript + Vite + Tailwind 4 + TanStack Query
backend/    FastAPI + SQLAlchemy 2 + Alembic
  app/
    main.py            app factory, security headers, SPA serving
    config.py          all settings (env vars)
    models.py          User, Case, Document, ChatMessage, UsageEvent, Payment
    routers/           auth, cases, documents, assistant, laws, billing
    services/
      pdf_extractor.py   PyMuPDF text + Tesseract OCR fallback
      legal_parser.py    regex: sections (IPC/CrPC/BNS/CPC Order-Rule/Articles), citations
      law_mapping.py     curated old->new criminal law table (data/law_mappings.json)
      analysis.py        background pipeline: extract -> parse -> AI insights
      retrieval.py       chunking + BM25 (no vector DB needed at case-file scale)
      assistant.py       grounded Q&A, explain, translate, case brief
      llm.py             provider-agnostic LLM interface (Gemini implementation)
      usage.py           plans & monthly quotas
      billing.py         Razorpay orders + signature verification
```

The production image is a single container: FastAPI serves the API under `/api` and the built React app at `/`, so
there is no CORS and the session cookie is first-party.

### Security & privacy decisions

- Session in an **httpOnly, SameSite=Lax cookie** (Secure in production); bcrypt password hashing; login timing equalised.
- **Every case/document query is scoped to its owner** (tests cover cross-user access).
- **Original PDFs are never stored** — only extracted text and analysis. Users can delete documents, cases or their whole account.
- Upload limits (size, page count, PDF magic bytes), filenames never used as paths.
- Rate limiting on auth and AI endpoints; monthly quotas cap AI spend per user.
- CSP, HSTS, X-Frame-Options, no-store on API responses; API docs disabled in production.
- No secrets in code: everything comes from environment variables. The app refuses to start in production with a weak `JWT_SECRET` or without `COOKIE_SECURE=true`.

## Run locally (development)

Prerequisites: Python 3.11+, Node 20+. Optional: [Tesseract](https://github.com/UB-Mannheim/tesseract/wiki) for scanned PDFs.

```bash
# Backend
cd backend
python -m venv .venv
.venv\Scripts\activate            # macOS/Linux: source .venv/bin/activate
pip install -r requirements-dev.txt
copy .env.example .env             # then set JWT_SECRET and GEMINI_API_KEY
alembic upgrade head
uvicorn app.main:create_app --factory --reload --port 8000

# Frontend (second terminal)
cd frontend
npm install
npm run dev                        # http://localhost:5173 (proxies /api to :8000)
```

Without `GEMINI_API_KEY` the app still runs: text extraction, section/citation detection and IPC→BNS mapping work;
AI features return a clear "not configured" message.

### Tests & checks

```bash
cd backend && pytest && ruff check .
cd frontend && npm run build
```

## Deploy

```bash
cp .env.example .env    # fill in real values
docker compose up --build -d
```

For a managed host (Render, Railway, Fly.io, AWS App Runner / ECS): build the root `Dockerfile`, attach a managed
PostgreSQL, and set the env vars from `.env.example` plus `DATABASE_URL=postgresql+psycopg://...`.
**Choose an India region** (e.g. AWS `ap-south-1` Mumbai) — advocates will ask where client data lives.

Production checklist:

- [ ] HTTPS in front of the app, `COOKIE_SECURE=true`, strong random `JWT_SECRET` from a secret manager.
- [ ] Rotate any Gemini key that was ever shared or committed; restrict the key to the Generative Language API.
- [ ] Use a paid Gemini tier for production — free-tier data may be used by Google to improve its products,
      which is not acceptable for client documents.
- [ ] Razorpay: switch from `rzp_test_` to live keys after KYC; add a webhook for payment reconciliation.
- [ ] Have a practising advocate review `backend/app/data/law_mappings.json` and the prompts in `services/prompts.py`.
- [ ] Publish a Privacy Policy and Terms (DPDP Act, 2023) before onboarding real users.
- [ ] Daily PostgreSQL backups; uptime monitoring on `/api/health`.

## Roadmap (v2)

Email verification & password reset · drafting (bail application, legal notice, written statement) to Word ·
hearing-date reminders on WhatsApp · citation verification against a judgment database · chamber/firm seats ·
Redis-backed job queue and rate limiter for multi-instance scaling.

## License

Copyright (C) 2026 Venkata Balaji Kambala

ALIA is free software: you can redistribute it and/or modify it under the terms of the
[GNU Affero General Public License v3.0](LICENSE). If you run a modified version as a
network service, you must make your modified source code available to its users.
