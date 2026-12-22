"""Family profiles, saved schemes with reminders, and feedback on AI answers."""
from datetime import date
from typing import Optional

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from .auth import admin_user, current_user
from .db import get_db
from .models import Profile
from .security import now_iso, rate_limit
from .services import eligibility, extract

router = APIRouter(prefix="/api")
MAX_FAMILY = 8


class Member(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    relation: str = Field(min_length=1, max_length=30)


class Reminder(BaseModel):
    remind_on: Optional[date] = None


class Feedback(BaseModel):
    question: str = Field(max_length=500)
    answer: str = Field(max_length=4000)
    helpful: bool
    comment: str = Field("", max_length=500)


def _member(member_id, user):
    query = {"_id": ObjectId(member_id) if ObjectId.is_valid(member_id) else None, "user_id": user["_id"]}
    member = get_db().family.find_one(query)
    if not member:
        raise HTTPException(404, "Family member not found")
    return member


def _view(m):
    return {"id": str(m["_id"]), "name": m["name"], "relation": m["relation"], "profile": m.get("profile", {})}


# ---- Family ----
@router.get("/family")
def family(user=Depends(current_user)):
    return [_view(m) for m in get_db().family.find({"user_id": user["_id"]})]


@router.post("/family")
def add_member(body: Member, user=Depends(current_user)):
    db = get_db()
    if db.family.count_documents({"user_id": user["_id"]}) >= MAX_FAMILY:
        raise HTTPException(400, f"You can add up to {MAX_FAMILY} family members")
    member = {"user_id": user["_id"], **body.model_dump(), "profile": {}}
    member["_id"] = db.family.insert_one(member).inserted_id
    return _view(member)


@router.put("/family/{member_id}/profile")
def update_member(member_id: str, profile: Profile, user=Depends(current_user)):
    member = _member(member_id, user)
    data = profile.model_dump()
    get_db().family.update_one({"_id": member["_id"]}, {"$set": {"profile": data}})
    return data


@router.get("/family/{member_id}/eligibility")
def member_eligibility(member_id: str, user=Depends(current_user)):
    member = _member(member_id, user)
    schemes = list(get_db().schemes.find({"active": {"$ne": False}}))
    return eligibility.evaluate_all(schemes, member.get("profile", {}))


@router.delete("/family/{member_id}")
def remove_member(member_id: str, user=Depends(current_user)):
    get_db().family.delete_one({"_id": _member(member_id, user)["_id"]})
    return {"ok": True}


# ---- Saved schemes and reminders ----
def _days_left(value):
    """Days until an ISO date, or None when the text is not a date."""
    try:
        return (date.fromisoformat(value) - date.today()).days
    except (TypeError, ValueError):
        return None


@router.get("/saved")
def saved(user=Depends(current_user)):
    db = get_db()
    rows = list(db.saved.find({"user_id": user["_id"]}))
    schemes = {s["slug"]: s for s in db.schemes.find({"slug": {"$in": [r["slug"] for r in rows]}, "active": {"$ne": False}})}
    out = []
    for r in rows:
        s = schemes.get(r["slug"])
        if not s:
            continue
        dates = [d for d in (r.get("remind_on"), s.get("deadline")) if _days_left(d) is not None]
        out.append(
            {
                "slug": s["slug"],
                "name": s["name"],
                "remind_on": r.get("remind_on"),
                "deadline": s.get("deadline", ""),
                "days_left": min((_days_left(d) for d in dates), default=None),
            }
        )
    out.sort(key=lambda x: (x["days_left"] is None, x["days_left"] or 0, x["name"]))
    return out


@router.put("/saved/{slug}")
def save_scheme(slug: str, body: Reminder, user=Depends(current_user)):
    db = get_db()
    if not db.schemes.find_one({"slug": slug}):
        raise HTTPException(404, "Scheme not found")
    remind = body.remind_on.isoformat() if body.remind_on else None
    db.saved.update_one({"user_id": user["_id"], "slug": slug}, {"$set": {"remind_on": remind}}, upsert=True)
    return {"ok": True}


@router.delete("/saved/{slug}")
def unsave(slug: str, user=Depends(current_user)):
    get_db().saved.delete_one({"user_id": user["_id"], "slug": slug})
    return {"ok": True}


# ---- Feedback ----
@router.post("/feedback", dependencies=[Depends(rate_limit(20))])
def give_feedback(body: Feedback, user=Depends(current_user)):
    get_db().feedback.insert_one(
        {
            "user_id": user["_id"],
            "question": extract.mask(body.question),
            "answer": extract.mask(body.answer),
            "helpful": body.helpful,
            "comment": extract.mask(body.comment),
            "at": now_iso(),
        }
    )
    return {"ok": True}


@router.get("/admin/feedback")
def read_feedback(user=Depends(admin_user)):
    db = get_db()
    recent = [{k: v for k, v in d.items() if k not in ("_id", "user_id")} for d in db.feedback.find().sort("at", -1).limit(50)]
    return {"helpful": db.feedback.count_documents({"helpful": True}), "not_helpful": db.feedback.count_documents({"helpful": False}), "recent": recent}
