"""Account security, saved history and account deletion."""
import secrets

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from .auth import current_user, hash_password, verify_password
from .db import get_db
from .security import now_iso, rate_limit

router = APIRouter(prefix="/api")


class PasswordChange(BaseModel):
    current_password: str = Field(max_length=72)
    new_password: str = Field(min_length=8, max_length=72)


class PasswordReset(BaseModel):
    email: str = Field(max_length=200)
    recovery_code: str = Field(max_length=40)
    new_password: str = Field(min_length=8, max_length=72)


class DeleteAccount(BaseModel):
    password: str = Field(max_length=72)


def new_recovery_code():
    return "-".join(secrets.token_hex(2) for _ in range(4))


@router.post("/auth/reset-password", dependencies=[Depends(rate_limit(5))])
def reset_password(body: PasswordReset):
    """No email service is needed: the user keeps a one-time recovery code."""
    db = get_db()
    user = db.users.find_one({"email": body.email.lower()})
    if not user or not user.get("recovery") or not verify_password(body.recovery_code.strip().lower(), user["recovery"]):
        raise HTTPException(400, "Email or recovery code is wrong")
    code = new_recovery_code()
    db.users.update_one({"_id": user["_id"]}, {"$set": {"password": hash_password(body.new_password), "recovery": hash_password(code)}})
    return {"recovery_code": code}


@router.post("/account/password", dependencies=[Depends(rate_limit(5))])
def change_password(body: PasswordChange, user=Depends(current_user)):
    if not verify_password(body.current_password, user["password"]):
        raise HTTPException(400, "Current password is wrong")
    get_db().users.update_one({"_id": user["_id"]}, {"$set": {"password": hash_password(body.new_password)}})
    return {"ok": True}


@router.post("/account/recovery-code")
def recovery_code(user=Depends(current_user)):
    code = new_recovery_code()
    get_db().users.update_one({"_id": user["_id"]}, {"$set": {"recovery": hash_password(code)}})
    return {"recovery_code": code}


@router.post("/account/delete", dependencies=[Depends(rate_limit(5))])
def delete_account(body: DeleteAccount, user=Depends(current_user)):
    if user.get("role") == "admin":
        raise HTTPException(400, "The administrator account cannot be deleted here")
    if not verify_password(body.password, user["password"]):
        raise HTTPException(400, "Password is wrong")
    db = get_db()
    for collection in (db.documents, db.eligibility_results, db.chat_history, db.family, db.saved, db.feedback):
        collection.delete_many({"user_id": user["_id"]})
    db.users.delete_one({"_id": user["_id"]})
    return {"ok": True}


# ---- History ----
def save_chat(user, question, reply):
    get_db().chat_history.insert_one(
        {"user_id": user["_id"], "question": question, "answer": reply["answer"], "sources": reply.get("sources", []), "at": now_iso()}
    )


def save_check(user, results):
    matches = [{"slug": r["slug"], "name": r["name"], "status": r["status"]} for r in results if r["status"] != "ineligible"]
    db = get_db()
    last = db.eligibility_results.find_one({"user_id": user["_id"]}, sort=[("at", -1)])
    if not last or last["matches"] != matches:  # record only when the outcome changes
        db.eligibility_results.insert_one({"user_id": user["_id"], "matches": matches, "checked": len(results), "at": now_iso()})


def _recent(collection, user):
    return [{k: v for k, v in d.items() if k not in ("_id", "user_id")} for d in collection.find({"user_id": user["_id"]}).sort("at", -1).limit(30)]


@router.get("/history")
def history(user=Depends(current_user)):
    db = get_db()
    return {"checks": _recent(db.eligibility_results, user), "questions": _recent(db.chat_history, user)}


@router.delete("/history")
def clear_history(user=Depends(current_user)):
    db = get_db()
    db.eligibility_results.delete_many({"user_id": user["_id"]})
    db.chat_history.delete_many({"user_id": user["_id"]})
    return {"ok": True}
