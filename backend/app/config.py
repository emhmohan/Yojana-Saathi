import os
import secrets

# MONGODB_URI is the name the Vercel MongoDB Atlas integration sets.
MONGO_URL = os.getenv("MONGO_URL") or os.getenv("MONGODB_URI") or "mongodb://localhost:27017"
DB_NAME = os.getenv("DB_NAME", "scheme_intelligence")
# A random secret per start is safe; set JWT_SECRET to keep users logged in across restarts.
JWT_SECRET = os.getenv("JWT_SECRET") or secrets.token_hex(32)
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
GEMINI_EMBED_MODEL = os.getenv("GEMINI_EMBED_MODEL", "gemini-embedding-001")
ADMIN_EMAIL = os.getenv("ADMIN_EMAIL", "")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "")
MAX_UPLOAD_MB = 4  # Vercel limits request bodies to about 4.5 MB
