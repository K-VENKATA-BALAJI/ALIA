import hashlib
import hmac

from fastapi.testclient import TestClient

from tests.conftest import FIR_TEXT, make_pdf, register


def create_case(client: TestClient, **overrides) -> dict:
    body = {"title": "State v. Ravi Kumar", "case_type": "criminal", "acting_for": "accused", **overrides}
    response = client.post("/api/cases", json=body)
    assert response.status_code == 201, response.text
    return response.json()


def upload(client: TestClient, case_id: str, data: bytes | None = None, name: str = "fir.pdf"):
    return client.post(
        f"/api/cases/{case_id}/documents",
        files={"file": (name, data if data is not None else make_pdf(FIR_TEXT), "application/pdf")},
        data={"language": "eng"},
    )


def test_auth_flow(client: TestClient):
    assert client.get("/api/auth/me").status_code == 401
    user = register(client)
    assert user["plan"] == "free"
    assert client.get("/api/auth/me").json()["email"] == "advocate@example.com"

    client.post("/api/auth/logout")
    assert client.get("/api/auth/me").status_code == 401
    bad = client.post("/api/auth/login", json={"email": "advocate@example.com", "password": "wrong-pass"})
    assert bad.status_code == 401
    ok = client.post("/api/auth/login", json={"email": "ADVOCATE@example.com", "password": "s3cure-pass!"})
    assert ok.status_code == 200


def test_duplicate_registration_rejected(client: TestClient):
    register(client)
    again = client.post(
        "/api/auth/register", json={"email": "advocate@example.com", "password": "another-pass", "full_name": "X"}
    )
    assert again.status_code == 409


def test_upload_analyse_and_ask(authed: TestClient, fake_llm):
    case = create_case(authed)
    response = upload(authed, case["id"])
    assert response.status_code == 202, response.text
    doc_id = response.json()["id"]

    doc = authed.get(f"/api/documents/{doc_id}").json()
    assert doc["status"] == "ready"
    assert doc["page_count"] == 2
    assert doc["document_type"] == "fir"
    analysis = doc["analysis"]
    assert analysis["insights"]["judges"] == []  # null coerced to list
    mapped = {(m["old_section"], (m["mapping"] or {}).get("new_section")) for m in analysis["law_mappings"]}
    assert ("420", "318(4)") in mapped and ("34", "3(5)") in mapped
    assert {c["citation"] for c in analysis["citations_detected"]} == {"(2014) 8 SCC 273", "AIR 1973 SC 1461"}

    pages = authed.get(f"/api/documents/{doc_id}/pages").json()["pages"]
    assert "Crime No. 12 of 2024" in pages[0]

    messages = authed.post(f"/api/cases/{case['id']}/messages", json={"question": "When was the FIR registered?"})
    assert messages.status_code == 200, messages.text
    user_msg, reply = messages.json()
    assert user_msg["role"] == "user"
    assert reply["sources"][0]["document_id"] == doc_id
    assert reply["sources"][0]["page"] == 1
    assert len(authed.get(f"/api/cases/{case['id']}/messages").json()) == 2

    laws = authed.get(f"/api/cases/{case['id']}/laws").json()
    assert any(item["old_section"] == "406" and item["mapping"]["new_section"] == "316(2)" for item in laws)


def test_brief_generation_and_export(authed: TestClient):
    case = create_case(authed)
    upload(authed, case["id"])
    brief = authed.post(f"/api/cases/{case['id']}/brief").json()["brief"]
    assert [d["date"] for d in brief["list_of_dates"]] == ["2024-01-01", "2024-03-05"]  # sorted
    assert brief["list_of_dates"][0]["document_name"] == "fir.pdf"

    export = authed.get(f"/api/cases/{case['id']}/brief.docx")
    assert export.status_code == 200
    assert export.content[:2] == b"PK"  # docx is a zip


def test_rejects_non_pdf_and_bad_language(authed: TestClient):
    case = create_case(authed)
    assert upload(authed, case["id"], data=b"not a pdf").status_code == 415
    bad_lang = authed.post(
        f"/api/cases/{case['id']}/documents",
        files={"file": ("a.pdf", make_pdf(["x" * 50]), "application/pdf")},
        data={"language": "xx"},
    )
    assert bad_lang.status_code == 400


def test_corrupt_pdf_marks_document_failed(authed: TestClient):
    case = create_case(authed)
    doc = upload(authed, case["id"], data=b"%PDF-1.4 garbage").json()
    detail = authed.get(f"/api/documents/{doc['id']}").json()
    assert detail["status"] == "failed"
    assert "could not be read" in detail["error"]


def test_users_cannot_access_each_others_data(client: TestClient):
    register(client, "first@example.com")
    case = create_case(client)
    doc_id = upload(client, case["id"]).json()["id"]
    client.post("/api/auth/logout")

    register(client, "second@example.com")
    assert client.get(f"/api/cases/{case['id']}").status_code == 404
    assert client.get(f"/api/documents/{doc_id}").status_code == 404
    assert client.get(f"/api/documents/{doc_id}/pages").status_code == 404
    assert client.delete(f"/api/cases/{case['id']}").status_code == 404
    assert client.post(f"/api/cases/{case['id']}/messages", json={"question": "anything?"}).status_code == 404
    assert client.get("/api/cases").json() == []


def test_monthly_document_quota(authed: TestClient):
    case = create_case(authed)
    for _ in range(3):
        assert upload(authed, case["id"]).status_code == 202
    blocked = upload(authed, case["id"])
    assert blocked.status_code == 402
    # Deleting documents must not reset the quota.
    for doc in authed.get(f"/api/cases/{case['id']}").json()["documents"]:
        authed.delete(f"/api/documents/{doc['id']}")
    assert upload(authed, case["id"]).status_code == 402


def test_explain_and_translate(authed: TestClient):
    assert authed.post("/api/explain", json={"text": "res judicata"}).json()["explanation"] == "explain result"
    case = create_case(authed)
    doc_id = upload(authed, case["id"]).json()["id"]
    first = authed.post(f"/api/documents/{doc_id}/pages/1/translate").json()
    assert first["text"] == "translate result"
    assert authed.post(f"/api/documents/{doc_id}/pages/9/translate").status_code == 404


def test_law_lookup_endpoint(authed: TestClient):
    assert authed.get("/api/laws/lookup", params={"code": "IPC", "section": "302"}).json()["new_section"] == "103(1)"
    assert authed.get("/api/laws/lookup", params={"code": "IPC", "section": "9999"}).status_code == 404


def test_payment_verification(authed: TestClient, monkeypatch):
    from app.services import billing

    monkeypatch.setattr(billing, "create_order", lambda settings, amount_paise, receipt: "order_TEST123")
    order = authed.post("/api/billing/orders").json()
    assert order["order_id"] == "order_TEST123"

    bad = authed.post(
        "/api/billing/verify",
        json={"razorpay_order_id": "order_TEST123", "razorpay_payment_id": "pay_1", "razorpay_signature": "forged"},
    )
    assert bad.status_code == 400

    signature = hmac.new(b"test_secret", b"order_TEST123|pay_1", hashlib.sha256).hexdigest()
    good = authed.post(
        "/api/billing/verify",
        json={"razorpay_order_id": "order_TEST123", "razorpay_payment_id": "pay_1", "razorpay_signature": signature},
    )
    assert good.status_code == 200
    assert good.json()["plan"] == "pro"


def test_delete_account_removes_data(authed: TestClient):
    case = create_case(authed)
    upload(authed, case["id"])
    assert authed.request("DELETE", "/api/auth/me", json={"password": "wrong"}).status_code == 403
    assert authed.request("DELETE", "/api/auth/me", json={"password": "s3cure-pass!"}).status_code == 204
    assert authed.get("/api/auth/me").status_code == 401
    login = authed.post("/api/auth/login", json={"email": "advocate@example.com", "password": "s3cure-pass!"})
    assert login.status_code == 401
