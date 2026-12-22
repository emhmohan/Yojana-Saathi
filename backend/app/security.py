"""Rate limiting, audit logging and upload validation."""
import hashlib
import time
from datetime import datetime, timezone

from fastapi import HTTPException, Request
from pymongo import ReturnDocument

from .db import get_db

def rate_limit(limit, window=60):
    """At most `limit` calls per `window` seconds for one client and route, counted in the database."""

    def check(request: Request):
        forwarded = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
        who = request.headers.get("authorization") or forwarded or (request.client.host if request.client else "?")
        route = request.scope.get("route")
        raw = f"{who}|{getattr(route, 'path', request.url.path)}|{int(time.time() // window)}"
        hit = get_db().rate_limits.find_one_and_update(
            {"_id": hashlib.sha256(raw.encode()).hexdigest()},
            {"$inc": {"n": 1}, "$setOnInsert": {"at": datetime.now(timezone.utc)}},
            upsert=True,
            return_document=ReturnDocument.AFTER,
        )
        if hit["n"] > limit:
            raise HTTPException(429, "Too many requests. Wait a minute and try again.")

    return check


def now_iso():
    return datetime.now(timezone.utc).isoformat()


def audit(admin, action, target):
    get_db().audit_logs.insert_one({"admin": admin["email"], "action": action, "target": target, "at": now_iso()})


SIGNATURES = (b"%PDF-", b"\x89PNG", b"\xff\xd8\xff", b"BM", b"II*\x00", b"MM\x00*", b"RIFF")


def looks_like_document(data: bytes) -> bool:
    """Check the file's own header rather than trusting its name."""
    return data.startswith(SIGNATURES)
