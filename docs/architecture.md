# Architecture

## System

```mermaid
flowchart LR
  U[Browser: React + Vite] -->|REST /api| A[FastAPI]
  A --> M[(MongoDB)]
  A --> R[Rule engine]
  A --> O[Tesseract + PyMuPDF]
  A --> V[Vector index in memory]
  A --> G[Gemini API]
  G -->|tool calls| R
  G -->|tool calls| V
```

## How the modules communicate

- **AI assistant** (`services/agent.py`): Gemini gets four tools (record details, check eligibility, search schemes, read a scheme) and decides which to run. Verdicts come only from the rule engine.
- **Documents:** upload, file-header and duplicate checks, OCR with a confidence score, Aadhaar and PAN masking, field extraction (patterns and Gemini), then the user corrects and confirms.
- **Search and questions** (`services/rag.py`): scheme text is chunked, embedded with Gemini and ranked by cosine similarity; TF-IDF is the fallback without a key.
- **Admin:** Gemini drafts rules from pasted official text; the admin reviews and saves; the index is rebuilt and the change is written to the audit log.

## Database

```mermaid
erDiagram
  users ||--o{ documents : uploads
  users ||--o{ eligibility_results : has
  users ||--o{ chat_history : asks
  users ||--o{ audit_logs : "admin writes"
  schemes ||--o{ audit_logs : "is changed in"
```

| Collection | Main fields |
|---|---|
| users | email, password (bcrypt), recovery (bcrypt), role, profile |
| schemes | slug, rules, documents, steps, level, state, source_url, last_verified, active |
| documents | user_id, doc_type, fields, text (masked), confidence, confirmed, expires, sha256 |
| eligibility_results | user_id, matches, checked, at |
| chat_history | user_id, question, answer, sources, at |
| audit_logs | admin, action, target, at |
| settings | login signing key |

The live API reference is at `http://localhost:8000/docs`.

## Choices that differ from the written specification

| Specification | Built | Reason |
|---|---|---|
| Tailwind, Axios, React Router, Recharts | Plain CSS, `fetch`, hash routes, CSS bars | Fewer dependencies to install and explain |
| FAISS or ChromaDB, LangChain | NumPy cosine search, Gemini SDK | Enough for a few hundred schemes |
| `admins` and `recommendations` collections | `role` on users; results ranked on request | No duplicated data |
| Email password reset | One-time recovery code | No email service needed |
| Refresh tokens | 24-hour access token | Smaller scope |

## Not built

- Uploading official PDFs into the knowledge base (paste the text into the admin AI drafter instead).
- Managing other users' accounts, search-term analytics.
- Hindi interface text (AI answers support Hindi).
- Tamil translation of scheme names, rules and steps (kept in the official English).
