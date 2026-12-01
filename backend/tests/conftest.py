from typing import Any

import pymupdf
import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.db import Base
from app.main import create_app

FIR_TEXT = [
    "IN THE COURT OF THE METROPOLITAN MAGISTRATE, VISAKHAPATNAM\n\nState of Andhra Pradesh vs Ravi Kumar\n\n"
    "Crime No. 12 of 2024 registered on 01.01.2024 under Sections 420 and 406 IPC read with Section 34 IPC.",
    "The complainant alleged that the accused collected money promising a job.\n\n"
    "The charge-sheet was filed on 05.03.2024. Reliance placed on (2014) 8 SCC 273 and AIR 1973 SC 1461.",
]


def make_pdf(pages: list[str]) -> bytes:
    doc = pymupdf.open()
    for text in pages:
        page = doc.new_page()
        page.insert_textbox(pymupdf.Rect(50, 50, 550, 800), text, fontsize=10)
    data = doc.tobytes()
    doc.close()
    return data


class FakeLLM:
    def __init__(self) -> None:
        self.calls: list[str] = []

    def generate_json(self, *, task: str, system: str, prompt: str, **_: Any) -> dict[str, Any]:
        self.calls.append(task)
        if task == "document_analysis":
            return {
                "document_type": "fir",
                "title": "State of Andhra Pradesh vs Ravi Kumar",
                "court": "Metropolitan Magistrate, Visakhapatnam",
                "judges": None,
                "summary": "FIR alleging cheating.",
                "facts": ["Accused collected money promising a job."],
                "arguments": None,
                "key_dates": [{"date": "2024-01-01", "event": "FIR registered", "page": 1}],
            }
        if task == "question_answer":
            return {"answer": "The FIR was registered on 01.01.2024 [S1].", "sources_used": ["S1"]}
        if task == "case_brief":
            return {
                "synopsis": "The accused is alleged to have cheated the complainant.\n\nThe matter is at trial.",
                "list_of_dates": [
                    {"date": "2024-03-05", "event": "Charge-sheet filed", "source": "D1"},
                    {"date": "2024-01-01", "event": "FIR registered", "source": "D1"},
                ],
                "issues": ["Whether the ingredients of Section 420 IPC are made out"],
                "gaps": [],
            }
        raise AssertionError(f"unexpected task {task}")

    def generate_text(self, *, task: str, system: str, prompt: str, **_: Any) -> str:
        self.calls.append(task)
        return f"{task} result"


@pytest.fixture
def fake_llm() -> FakeLLM:
    return FakeLLM()


@pytest.fixture
def settings(tmp_path) -> Settings:
    return Settings(
        _env_file=None,
        environment="test",
        database_url=f"sqlite:///{tmp_path / 'test.db'}",
        ocr_enabled=False,
        free_documents_per_month=3,
        razorpay_key_id="rzp_test_key",
        razorpay_key_secret="test_secret",
    )


@pytest.fixture
def client(settings: Settings, fake_llm: FakeLLM):
    app = create_app(settings, llm=fake_llm)
    Base.metadata.create_all(app.state.session_factory.kw["bind"])
    with TestClient(app) as test_client:
        yield test_client


def register(client: TestClient, email: str = "advocate@example.com") -> dict:
    response = client.post(
        "/api/auth/register", json={"email": email, "password": "s3cure-pass!", "full_name": "Test Advocate"}
    )
    assert response.status_code == 201, response.text
    return response.json()


@pytest.fixture
def authed(client: TestClient) -> TestClient:
    register(client)
    return client
