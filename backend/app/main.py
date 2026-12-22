import json
import logging
import os
import secrets
from collections import Counter
from contextlib import asynccontextmanager
import hashlib
from datetime import date
from pathlib import Path

from bson import ObjectId
from fastapi import Depends, FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pymongo.errors import DuplicateKeyError

from . import account, config, extras
from .auth import admin_user, current_user, hash_password, make_token, verify_password
from .db import get_db
from .models import ChatIn, ConfirmIn, DraftIn, LanguageIn, Login, Profile, Register, Scheme, TextIn
from .security import audit, looks_like_document, now_iso, rate_limit
from .services import agent, application, assistant, evaluation, eligibility, extract, gemini, ocr, rag

log = logging.getLogger("scheme-app")
ACTIVE = {"active": {"$ne": False}}
SEED_FILE = Path(__file__).resolve().parent.parent / "data" / "schemes.json"


def seed():
    db = get_db()
    if not os.getenv("JWT_SECRET"):  # keep logins valid across restarts
        db.settings.update_one({"_id": "jwt"}, {"$setOnInsert": {"value": secrets.token_hex(32)}}, upsert=True)
        config.JWT_SECRET = db.settings.find_one({"_id": "jwt"})["value"]
    db.users.create_index("email", unique=True)
    db.schemes.create_index("slug", unique=True)
    # Seed corrections reach existing databases; schemes an admin has touched are left alone.
    for s in json.loads(SEED_FILE.read_text(encoding="utf-8")):
        data = Scheme(**s).model_dump()
        if not db.schemes.find_one({"slug": s["slug"]}):
            db.schemes.update_one({"slug": s["slug"]}, {"$setOnInsert": data}, upsert=True)
        elif not db.audit_logs.find_one({"target": s["slug"]}):
            db.schemes.update_one({"slug": s["slug"], "last_verified": None}, {"$set": data})
    db.documents.create_index([("user_id", 1)])
    db.rate_limits.create_index("at", expireAfterSeconds=3600)
    db.eligibility_results.create_index([("user_id", 1), ("at", -1)])
    db.chat_history.create_index([("user_id", 1), ("at", -1)])
    if config.ADMIN_EMAIL and len(config.ADMIN_PASSWORD) >= 8:
        db.users.update_one(
            {"email": config.ADMIN_EMAIL.lower()},
            {"$setOnInsert": {"password": hash_password(config.ADMIN_PASSWORD), "role": "admin", "profile": {"full_name": "Administrator"}}},
            upsert=True,
        )


@asynccontextmanager
async def lifespan(_app):
    seed()
    rag.rebuild()
    yield


app = FastAPI(title="Government Scheme Intelligence System", lifespan=lifespan)
app.include_router(account.router)
app.include_router(extras.router)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)


def public_scheme(s):
    s.pop("_id", None)
    return s


def user_view(u):
    return {"email": u["email"], "role": u.get("role", "user"), "profile": u.get("profile", {})}


@app.get("/api/health")
def health():
    return {"ok": True, "gemini": gemini.available(), "search": rag.mode(), "schemes": get_db().schemes.count_documents(ACTIVE)}


# ---- Users and profile ----
@app.post("/api/auth/register", dependencies=[Depends(rate_limit(10))])
def register(body: Register):
    code = account.new_recovery_code()
    doc = {"email": body.email.lower(), "password": hash_password(body.password), "role": "user", "profile": {"full_name": body.full_name}, "recovery": hash_password(code), "created_at": now_iso()}
    try:
        uid = get_db().users.insert_one(doc).inserted_id
    except DuplicateKeyError:
        raise HTTPException(409, "This email is already registered")
    return {"token": make_token(str(uid)), "user": user_view(doc), "recovery_code": code}


@app.post("/api/auth/login", dependencies=[Depends(rate_limit(10))])
def login(body: Login):
    u = get_db().users.find_one({"email": body.email.lower()})
    if not u or not verify_password(body.password, u["password"]):
        raise HTTPException(401, "Wrong email or password")
    return {"token": make_token(str(u["_id"])), "user": user_view(u)}


@app.get("/api/me")
def me(user=Depends(current_user)):
    return user_view(user)


@app.put("/api/profile")
def update_profile(profile: Profile, user=Depends(current_user)):
    data = profile.model_dump()
    get_db().users.update_one({"_id": user["_id"]}, {"$set": {"profile": data}})
    return data


# ---- Schemes, eligibility, search ----
@app.get("/api/schemes")
def list_schemes():
    return [public_scheme(s) for s in get_db().schemes.find(ACTIVE).sort("name")]


@app.get("/api/schemes/{slug}")
def get_scheme(slug: str):
    s = get_db().schemes.find_one({"slug": slug})
    if not s:
        raise HTTPException(404, "Scheme not found")
    return public_scheme(s)


def uploaded_types(user):
    """{document type: best status} for the checklist."""
    rank = {"available": 3, "unverified": 2, "expired": 1}
    out = {}
    for d in get_db().documents.find({"user_id": user["_id"]}):
        status = document_status(d)
        if rank[status] > rank.get(out.get(d["doc_type"]), 0):
            out[d["doc_type"]] = status
    return out


def document_status(d):
    if d.get("expires") and d["expires"] < date.today().isoformat():
        return "expired"
    return "available" if d.get("confirmed") else "unverified"


@app.get("/api/eligibility")
def check_eligibility(user=Depends(current_user)):
    results = eligibility.evaluate_all(list(get_db().schemes.find(ACTIVE)), user.get("profile", {}), uploaded_types(user))
    account.save_check(user, results)
    return results


@app.get("/api/search")
def search(q: str, user=Depends(current_user)):
    """Natural language search; each hit carries the user's rule-based status."""
    slugs = list(dict.fromkeys(h["slug"] for h in rag.retrieve(q[:300], k=12)))
    by_slug = {s["slug"]: s for s in get_db().schemes.find({"slug": {"$in": slugs}, **ACTIVE})}
    docs = uploaded_types(user)
    return [eligibility.evaluate_scheme(by_slug[s], user.get("profile", {}), docs) for s in slugs if s in by_slug]


@app.post("/api/chat", dependencies=[Depends(rate_limit(20))])
def chat(body: ChatIn, user=Depends(current_user)):
    return rag.answer(body.question, body.language, [t.model_dump() for t in body.history])


# ---- Gemini features ----
AI_DOWN = "The AI service is not available right now. Check the Gemini key and try again."


@app.post("/api/agent", dependencies=[Depends(rate_limit(15))])
def run_agent(body: ChatIn, user=Depends(current_user)):
    """AI assistant that calls tools to finish the task; falls back to plain retrieval."""
    history = [t.model_dump() for t in body.history]
    question = extract.mask(body.question)
    result = agent.run(user, uploaded_types(user), question, body.language, history)
    if not result:
        fallback = rag.answer(question, body.language, history)
        result = {**fallback, "steps": ["The assistant is unavailable, so this is a database search"], "suggested_fields": {}}
    account.save_chat(user, question, result)
    return result


def ai_text(text):
    if not text:
        raise HTTPException(503, AI_DOWN)
    return {"text": text}


@app.post("/api/profile/from-text", dependencies=[Depends(rate_limit(15))])
def profile_from_text(body: TextIn, user=Depends(current_user)):
    """Suggests profile values; the user confirms them before they are saved."""
    fields = assistant.profile_from_text(extract.mask(body.text))
    if fields is None:
        raise HTTPException(503, AI_DOWN)
    return {"fields": fields}


@app.post("/api/schemes/{slug}/explain", dependencies=[Depends(rate_limit(15))])
def explain(slug: str, body: LanguageIn, user=Depends(current_user)):
    scheme = get_db().schemes.find_one({"slug": slug})
    if not scheme:
        raise HTTPException(404, "Scheme not found")
    result = eligibility.evaluate_scheme(scheme, user.get("profile", {}), uploaded_types(user))
    return ai_text(assistant.explain_scheme(scheme, result, body.language))


@app.post("/api/schemes/{slug}/prepare", dependencies=[Depends(rate_limit(15))])
def prepare_application(slug: str, body: LanguageIn, user=Depends(current_user)):
    scheme = get_db().schemes.find_one({"slug": slug, **ACTIVE})
    if not scheme:
        raise HTTPException(404, "Scheme not found")
    profile = user.get("profile", {})
    result = eligibility.evaluate_scheme(scheme, profile, uploaded_types(user))
    return application.build(scheme, result, profile, body.language)


@app.post("/api/advice", dependencies=[Depends(rate_limit(15))])
def advice(body: LanguageIn, user=Depends(current_user)):
    return ai_text(assistant.action_plan(check_eligibility(user), body.language))


# ---- Documents and OCR ----
def doc_view(d):
    keys = ("doc_type", "filename", "fields", "text", "uploaded_at", "confidence", "expires")
    return {"id": str(d["_id"]), "status": document_status(d), **{k: d.get(k) for k in keys}}


@app.post("/api/documents", dependencies=[Depends(rate_limit(15))])
def upload_document(file: UploadFile = File(...), doc_type: str = "", user=Depends(current_user)):
    name = (file.filename or "document")[-100:]
    ext = name.lower().rsplit(".", 1)[-1]
    if ext not in {"png", "jpg", "jpeg", "pdf", "webp", "bmp", "tif", "tiff"}:
        raise HTTPException(400, "Upload an image or PDF")
    data = file.file.read(config.MAX_UPLOAD_MB * 1024 * 1024 + 1)
    if len(data) > config.MAX_UPLOAD_MB * 1024 * 1024:
        raise HTTPException(413, f"File is larger than {config.MAX_UPLOAD_MB} MB")
    if not looks_like_document(data):
        raise HTTPException(400, "This file is not a real image or PDF")
    digest = hashlib.sha256(data).hexdigest()
    if get_db().documents.find_one({"user_id": user["_id"], "sha256": digest}):
        raise HTTPException(409, "You have already uploaded this file")
    try:
        text, confidence = ocr.read_text(data, data.startswith(b"%PDF-"))
    except Exception:
        log.exception("OCR failed")
        raise HTTPException(422, "Could not read this file. Try a clearer scan.")

    kind = doc_type if doc_type in eligibility.DOCUMENT_LABELS else extract.classify(text)
    # Only the OCR text (with ID numbers masked) is kept or sent to Gemini, never the uploaded file.
    masked = extract.mask(text)
    fields = {**assistant.fields_from_document(masked, kind), **extract.extract_fields(text, kind)}
    record = {
        "user_id": user["_id"],
        "doc_type": kind,
        "filename": name,
        "fields": fields,
        "text": masked[:4000],
        "confidence": confidence,
        "expires": extract.expiry_date(text),
        "sha256": digest,
        "confirmed": False,
        "uploaded_at": now_iso(),
    }
    record["_id"] = get_db().documents.insert_one(record).inserted_id
    return doc_view(record)


@app.get("/api/documents")
def list_documents(user=Depends(current_user)):
    return [doc_view(d) for d in get_db().documents.find({"user_id": user["_id"]})]


@app.post("/api/documents/{doc_id}/verify")
def confirm_document(doc_id: str, body: ConfirmIn, user=Depends(current_user)):
    """The user checks or corrects what was read; only then does it reach the profile."""
    query = {"_id": ObjectId(doc_id) if ObjectId.is_valid(doc_id) else None, "user_id": user["_id"]}
    if not get_db().documents.find_one(query):
        raise HTTPException(404, "Document not found")
    fields = assistant.clean_fields(body.fields)
    get_db().documents.update_one(query, {"$set": {"fields": fields, "confirmed": True}})
    profile = {**user.get("profile", {}), **fields}
    get_db().users.update_one({"_id": user["_id"]}, {"$set": {"profile": profile}})
    return profile


@app.delete("/api/documents/{doc_id}")
def delete_document(doc_id: str, user=Depends(current_user)):
    if not ObjectId.is_valid(doc_id) or not get_db().documents.delete_one({"_id": ObjectId(doc_id), "user_id": user["_id"]}).deleted_count:
        raise HTTPException(404, "Document not found")
    return {"ok": True}


# ---- Admin ----
@app.put("/api/admin/schemes/{slug}")
def save_scheme(slug: str, scheme: Scheme, user=Depends(admin_user)):
    if slug != scheme.slug:
        raise HTTPException(400, "Slug in URL and body differ")
    problem = assistant.rule_problem(scheme)
    if problem:
        raise HTTPException(400, problem)
    existed = get_db().schemes.find_one({"slug": slug})
    get_db().schemes.replace_one({"slug": slug}, scheme.model_dump(), upsert=True)
    audit(user, "updated" if existed else "added", slug)
    rag.changed()
    return scheme


@app.post("/api/admin/draft-scheme")
def draft_scheme(body: DraftIn, user=Depends(admin_user)):
    """AI reads official text and proposes a scheme with rules. Nothing is saved here."""
    scheme, problem = assistant.draft_scheme(body.text, body.source_url)
    if not scheme:
        raise HTTPException(422, problem)
    return scheme


@app.delete("/api/admin/schemes/{slug}")
def remove_scheme(slug: str, user=Depends(admin_user)):
    if not get_db().schemes.update_one({"slug": slug}, {"$set": {"active": False}}).matched_count:
        raise HTTPException(404, "Scheme not found")
    audit(user, "archived", slug)
    rag.changed()
    return {"ok": True}


@app.get("/api/admin/schemes")
def all_schemes(user=Depends(admin_user)):
    return [public_scheme(s) for s in get_db().schemes.find().sort("name")]


@app.get("/api/admin/stats")
def stats(user=Depends(admin_user)):
    db = get_db()
    checks = list(db.eligibility_results.find({}, {"matches": 1}).sort("at", -1).limit(500))
    matched = Counter(m["name"] for c in checks for m in c["matches"] if m["status"] == "eligible")
    categories = Counter(s["category"] for s in db.schemes.find(ACTIVE))
    return {
        "users": db.users.count_documents({"role": "user"}),
        "schemes": db.schemes.count_documents(ACTIVE),
        "archived": db.schemes.count_documents({"active": False}),
        "documents": db.documents.count_documents({}),
        "checks": db.eligibility_results.count_documents({}),
        "questions": db.chat_history.count_documents({}),
        "top_matched": matched.most_common(6),
        "categories": categories.most_common(),
    }


@app.post("/api/admin/accuracy", dependencies=[Depends(rate_limit(3))])
def accuracy(user=Depends(admin_user)):
    return evaluation.run()


@app.get("/api/admin/audit-logs")
def audit_logs(user=Depends(admin_user)):
    return [{k: v for k, v in d.items() if k != "_id"} for d in get_db().audit_logs.find().sort("at", -1).limit(100)]
