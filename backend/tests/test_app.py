import io

import mongomock
import pytest
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw, ImageFont

from app import config, db
from app.main import app
from app.services import agent, eligibility, extract, gemini, rag


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(config, "GEMINI_API_KEY", "")
    monkeypatch.setattr(config, "ADMIN_EMAIL", "admin@example.com")
    monkeypatch.setattr(config, "ADMIN_PASSWORD", "test-admin-pass")
    db.set_db(mongomock.MongoClient().test)
    with TestClient(app) as c:
        yield c


def login(client, email, password, register=False):
    body = {"email": email, "password": password, "full_name": "Test"}
    res = client.post(f"/api/auth/{'register' if register else 'login'}", json=body)
    assert res.status_code == 200, res.text
    return {"Authorization": f"Bearer {res.json()['token']}"}


def by_slug(results):
    return {r["slug"]: r for r in results}


def test_rule_engine_three_states():
    scheme = {"slug": "x", "name": "X", "category": "c", "benefits": "b", "source_url": "https://x",
              "rules": [{"label": "adult", "field": "age", "op": "gte", "value": 18},
                        {"label": "woman or sc", "any": [{"label": "w", "field": "gender", "op": "eq", "value": "female"},
                                                         {"label": "sc", "field": "category", "op": "eq", "value": "sc"}]}]}
    status = lambda p: eligibility.evaluate_scheme(scheme, p)["status"]
    assert status({"age": 20, "gender": "female"}) == "eligible"
    assert status({"age": 20}) == "potentially_eligible"
    assert status({"age": 20, "gender": "male", "category": "general"}) == "ineligible"
    assert status({"age": 10}) == "ineligible"


def test_farmer_flow(client):
    auth = login(client, "farmer@example.com", "test-password", register=True)
    profile = {"age": 30, "occupation": "farmer", "land_hectares": 1.5, "is_income_tax_payer": False, "is_govt_employee": False}
    assert client.put("/api/profile", json=profile, headers=auth).status_code == 200
    results = by_slug(client.get("/api/eligibility", headers=auth).json())
    assert results["pm-kisan"]["status"] == "eligible"
    assert results["post-matric-sc"]["status"] == "ineligible"
    assert results["atal-pension"]["status"] == "potentially_eligible"
    assert not results["pm-kisan"]["documents"][0]["uploaded"]


def test_search_and_chat_without_gemini(client):
    auth = login(client, "a@example.com", "test-password", register=True)
    hits = client.get("/api/search", params={"q": "scholarship for scheduled caste students"}, headers=auth).json()
    assert "post-matric-sc" in by_slug(hits)
    reply = client.post("/api/chat", json={"question": "What documents are needed for PM-KISAN?"}, headers=auth).json()
    assert reply["sources"] and not reply["generated"]


def test_extraction_and_masking():
    text = "INCOME CERTIFICATE\nName: Ravi Kumar\nAnnual family income: Rs. 1,80,000\nAadhaar 1234 5678 9012"
    assert extract.classify(text) == "income_certificate"
    assert extract.extract_fields(text)["annual_income"] == 180000
    assert "1234 5678" not in extract.mask(text)


def test_ocr_upload(client):
    auth = login(client, "b@example.com", "test-password", register=True)
    image = Image.new("RGB", (1600, 500), "white")
    draw = ImageDraw.Draw(image)
    font = ImageFont.load_default(size=56)
    for i, line in enumerate(["INCOME CERTIFICATE", "Name: Ravi Kumar", "Annual family income: Rs. 180000"]):
        draw.text((60, 60 + i * 110), line, fill="black", font=font)
    buf = io.BytesIO()
    image.save(buf, "PNG")
    res = client.post("/api/documents", files={"file": ("income.png", buf.getvalue(), "image/png")}, headers=auth)
    assert res.status_code == 200, res.text
    assert res.json()["doc_type"] == "income_certificate"
    assert res.json()["fields"]["annual_income"] == 180000


def test_admin_protection_and_rule_validation(client):
    user = login(client, "c@example.com", "test-password", register=True)
    assert client.get("/api/admin/stats", headers=user).status_code == 403
    assert client.get("/api/eligibility").status_code == 401
    admin = login(client, "admin@example.com", "test-admin-pass")
    scheme = client.get("/api/schemes/pmsby").json()
    scheme["rules"] = [{"label": "bad", "field": "nope", "op": "eq", "value": 1}]
    assert client.put("/api/admin/schemes/pmsby", json=scheme, headers=admin).status_code == 400


def test_gemini_features_validate_output(client, monkeypatch):
    auth = login(client, "d@example.com", "test-password", register=True)
    body = {"text": "I am a 30 year old farmer"}
    assert client.post("/api/profile/from-text", json=body, headers=auth).status_code == 503
    monkeypatch.setattr(gemini, "generate", lambda prompt, as_json=False: '{"age": 30, "occupation": "farmer", "gender": "robot", "role": "admin"}')
    assert client.post("/api/profile/from-text", json=body, headers=auth).json() == {"fields": {"age": 30, "occupation": "farmer"}}
    monkeypatch.setattr(gemini, "generate", lambda prompt, as_json=False: "Simple answer")
    assert client.post("/api/schemes/pm-kisan/explain", json={"language": "Tamil"}, headers=auth).json() == {"text": "Simple answer"}
    assert client.post("/api/advice", json={}, headers=auth).json() == {"text": "Simple answer"}
    assert client.post("/api/advice", json={"language": "Klingon"}, headers=auth).status_code == 422


def test_agent_tools_use_rule_engine(client):
    box = agent.Toolbox({"profile": {}}, [])
    box.record_user_details('{"age": 30, "occupation": "farmer", "land_hectares": 1, "is_income_tax_payer": false, "is_govt_employee": false, "role": "admin"}')
    matches = by_slug(box.check_eligibility()["matches"])
    assert matches["pm-kisan"]["status"] == "eligible"
    assert "role" not in box.suggested
    auth = login(client, "e@example.com", "test-password", register=True)
    reply = client.post("/api/agent", json={"question": "documents for PM-KISAN"}, headers=auth).json()
    assert reply["sources"] and reply["suggested_fields"] == {}


def test_ai_scheme_draft_is_validated(client, monkeypatch):
    admin = login(client, "admin@example.com", "test-admin-pass")
    body = {"text": "Eligibility: every adult citizen of India. " * 5, "source_url": "https://example.gov.in"}
    draft = '{"slug":"demo","name":"Demo","ministry":"M","category":"C","description":"D","benefits":"B","rules":[{"label":"Adult","field":"age","op":"gte","value":18}]}'
    monkeypatch.setattr(gemini, "generate", lambda prompt, as_json=False: draft)
    assert client.post("/api/admin/draft-scheme", json=body, headers=admin).json()["last_verified"] is None
    monkeypatch.setattr(gemini, "generate", lambda prompt, as_json=False: draft.replace('"age"', '"shoe_size"'))
    assert client.post("/api/admin/draft-scheme", json=body, headers=admin).status_code == 422
    assert client.get("/api/schemes/demo").status_code == 404


def make_image(lines):
    image = Image.new("RGB", (1600, 100 + 110 * len(lines)), "white")
    draw = ImageDraw.Draw(image)
    for i, line in enumerate(lines):
        draw.text((60, 60 + i * 110), line, fill="black", font=ImageFont.load_default(size=56))
    buf = io.BytesIO()
    image.save(buf, "PNG")
    return buf.getvalue()


def test_document_confirmation_duplicate_and_expiry(client):
    auth = login(client, "f@example.com", "test-password", register=True)
    png = make_image(["INCOME CERTIFICATE", "Annual family income: Rs. 90000", "Valid until 01/01/2020"])
    upload = lambda data: client.post("/api/documents", files={"file": ("a.png", data, "image/png")}, headers=auth)
    doc = upload(png).json()
    assert doc["status"] == "expired" and doc["confidence"] > 50
    assert upload(png).status_code == 409
    assert upload(b"not an image").status_code == 400
    fresh = upload(make_image(["INCOME CERTIFICATE", "Annual family income: Rs. 90000"])).json()
    assert fresh["status"] == "unverified"
    profile = client.post(f"/api/documents/{fresh['id']}/verify", json={"fields": {"annual_income": 95000, "role": "admin"}}, headers=auth).json()
    assert profile["annual_income"] == 95000 and "role" not in profile
    cmchis = by_slug(client.get("/api/eligibility", headers=auth).json())["tn-cmchis"]
    assert {d["id"]: d["status"] for d in cmchis["documents"]}["income_certificate"] == "available"


def test_state_rule_history_and_account(client):
    body = {"email": "g@example.com", "password": "test-password", "full_name": "G"}
    res = client.post("/api/auth/register", json=body).json()
    auth = {"Authorization": f"Bearer {res['token']}"}
    client.put("/api/profile", json={"annual_income": 100000, "state": "kerala"}, headers=auth)
    assert by_slug(client.get("/api/eligibility", headers=auth).json())["tn-cmchis"]["status"] == "ineligible"
    client.put("/api/profile", json={"annual_income": 100000, "state": "tamil nadu"}, headers=auth)
    assert by_slug(client.get("/api/eligibility", headers=auth).json())["tn-cmchis"]["status"] == "eligible"
    assert len(client.get("/api/history", headers=auth).json()["checks"]) == 2
    reset = {"email": body["email"], "recovery_code": res["recovery_code"], "new_password": "another-password"}
    assert client.post("/api/auth/reset-password", json=reset).status_code == 200
    assert client.post("/api/auth/reset-password", json=reset).status_code == 400
    assert client.post("/api/account/delete", json={"password": "another-password"}, headers=auth).status_code == 200
    assert client.get("/api/me", headers=auth).status_code == 401


def test_archive_audit_and_rate_limit(client):
    admin = login(client, "admin@example.com", "test-admin-pass")
    assert client.delete("/api/admin/schemes/pmsby", headers=admin).status_code == 200
    assert "pmsby" not in by_slug(client.get("/api/schemes").json())
    assert client.get("/api/admin/audit-logs", headers=admin).json()[0]["action"] == "archived"
    assert client.get("/api/admin/stats", headers=admin).json()["archived"] == 1
    codes = [client.post("/api/auth/login", json={"email": "x@example.com", "password": "nope-nope"}).status_code for _ in range(12)]
    assert codes[-1] == 429


def test_search_survives_embedding_rate_limit(client, monkeypatch):
    calls = []

    def limited(texts, task):
        calls.append(len(texts))
        if len(calls) > 2:
            raise RuntimeError("429")
        return [[1.0, 0.0]] * len(texts)

    monkeypatch.setattr(config, "GEMINI_API_KEY", "test")
    monkeypatch.setattr(gemini, "embed", limited)
    rag.rebuild()
    assert rag.mode() == "tfidf" and rag.retrieve("scholarship for scheduled caste students")
    assert db.get_db().embeddings.count_documents({}) == 2 * rag.BATCH  # progress was kept
    monkeypatch.setattr(gemini, "embed", lambda texts, task: [[1.0, 0.0]] * len(texts))
    rag.rebuild()
    assert rag.mode() == "gemini"


def test_application_pack(client):
    auth = login(client, "h@example.com", "test-password", register=True)
    client.put("/api/profile", json={"full_name": "Ravi", "age": 30, "occupation": "farmer"}, headers=auth)
    pack = client.post("/api/schemes/pm-kisan/prepare", json={}, headers=auth).json()
    assert "Ravi" in pack["letter"] and not pack["ai_letter"]
    assert pack["to_confirm"] and all(d["where"] and d["status"] == "missing" for d in pack["documents"])
    assert client.post("/api/schemes/nope/prepare", json={}, headers=auth).status_code == 404


def test_family_saved_feedback_and_next_steps(client):
    auth = login(client, "i@example.com", "test-password", register=True)
    other = login(client, "j@example.com", "test-password", register=True)
    member = client.post("/api/family", json={"name": "Amma", "relation": "mother"}, headers=auth).json()
    url = f"/api/family/{member['id']}"
    client.put(url + "/profile", json={"age": 16, "has_bank_account": True}, headers=auth)
    results = by_slug(client.get(url + "/eligibility", headers=auth).json())
    assert "Opens at age 18, in 2 year(s)" in results["pmsby"]["next_steps"]
    assert any(s.startswith("Get and upload") for s in results["pmsby"]["next_steps"])
    assert client.get(url + "/eligibility", headers=other).status_code == 404

    assert client.put("/api/saved/pmsby", json={"remind_on": "2000-01-01"}, headers=auth).status_code == 200
    assert client.get("/api/saved", headers=auth).json()[0]["days_left"] < 0
    assert client.get("/api/saved", headers=other).json() == []

    body = {"question": "q", "answer": "a", "helpful": False, "comment": "Aadhaar 1234 5678 9012"}
    assert client.post("/api/feedback", json=body, headers=auth).status_code == 200
    assert client.get("/api/admin/feedback", headers=auth).status_code == 403
    admin = login(client, "admin@example.com", "test-admin-pass")
    data = client.get("/api/admin/feedback", headers=admin).json()
    assert data["not_helpful"] == 1 and "1234 5678" not in data["recent"][0]["comment"]


def test_accuracy_report_and_tamil_text(client):
    user = login(client, "k@example.com", "test-password", register=True)
    assert client.post("/api/admin/accuracy", headers=user).status_code == 403
    admin = login(client, "admin@example.com", "test-admin-pass")
    report = client.post("/api/admin/accuracy", headers=admin).json()
    for section in report["sections"]:
        print(section["name"], section["passed"], section["total"], section["failures"])
    rules = report["sections"][0]
    assert rules["passed"] == rules["total"], rules["failures"]
    text = "வருமானச் சான்றிதழ்\nஆண்டு வருமானம் ரூ. 1,20,000"
    assert extract.classify(text) == "income_certificate"
    assert extract.extract_fields(text)["annual_income"] == 120000
