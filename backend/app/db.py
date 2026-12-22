from pymongo import MongoClient

from . import config

_db = None


def get_db():
    global _db
    if _db is None:
        _db = MongoClient(config.MONGO_URL, serverSelectionTimeoutMS=5000)[config.DB_NAME]
    return _db


def set_db(db):
    """Used by tests to inject an in-memory database."""
    global _db
    _db = db
