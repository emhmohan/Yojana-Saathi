# SchemeSense: AI-Powered Government Scheme Eligibility and Application Intelligence System

## Run

Needs Docker Desktop (running) and Node.js.

1. Copy `.env.example` to `.env`. Set `ADMIN_EMAIL`, `ADMIN_PASSWORD` and, optionally, `GEMINI_API_KEY`.
2. `docker compose up -d --build`
3. `npm install --prefix frontend`
4. `npm run dev --prefix frontend`
5. Open http://localhost:5173. API documentation (usable instead of Postman) is at http://localhost:8000/docs.

Stop with `docker compose down`. The database is kept in a Docker volume.

## Test

`docker compose run --rm --no-deps backend python -m pytest -q`

The tests use an in-memory database (mongomock) and no Gemini key.

## How it works

| Module | Where | Method |
|---|---|---|
| Registration and profile | `backend/app/auth.py`, `account.py` | bcrypt password hashes, JWT, recovery code |
| AI assistant | `services/agent.py` | Gemini function calling over the rule engine and search |
| Scheme data | `backend/data/schemes.json` | Loaded into MongoDB on first start |
| OCR | `services/ocr.py` | Tesseract, PyMuPDF for PDF |
| NLP extraction | `services/extract.py` | Keyword classification and regular expressions |
| Eligibility | `services/eligibility.py` | Deterministic rules; unanswered fields give "potentially eligible" |
| Search and Q&A (RAG) | `services/rag.py` | Gemini embeddings and cosine similarity; TF-IDF without a key |
| Admin | `/api/admin/*` | Add, edit, delete and mark schemes verified |

Gemini never decides eligibility. It understands requests, chooses tools, reads documents, searches, explains and drafts.

More: [architecture](docs/architecture.md), [demo, viva and report guide](docs/demo-and-report.md).

The search index is held in memory and rebuilt at start-up and after every admin change. This suits a few hundred schemes; a larger set would need a vector database.

## Before the demo or viva

There are 23 schemes (19 central, 4 Tamil Nadu). The central ones were entered from memory and the Tamil Nadu ones from mostly unofficial web pages. Check each one against its official link, correct it in the Admin page, then press **Mark checked**.

## Privacy

Uploaded files are not stored. The OCR text is stored with Aadhaar and PAN numbers masked. With a Gemini key, questions, stated details and masked document text are sent to Google. Use sample documents, not real ones, in demonstrations.

## Viewing the database

Open MongoDB Compass and connect to `mongodb://127.0.0.1:27017`, then choose `scheme_intelligence`. The database has no password and accepts connections from this PC only; remove the `ports` lines for `mongo` in `docker-compose.yml` to close it.
