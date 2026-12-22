# Accuracy test

Run it from **Manage schemes, Accuracy test**, or with the backend tests. The cases are in `backend/app/services/evaluation.py`.

## Result on 22 December 2026 (local, Gemini search)

| Test | Passed |
|---|---|
| Eligibility decisions | 20 of 20 |
| Document type recognition | 7 of 7 |
| Values read from documents | 7 of 7 |
| Search finds the scheme in the top 5 | 10 of 10 |

## How to present this

- These are small, hand-written test sets made by the same team that built the system. They show it behaves as designed, not that it is accurate for every user.
- The documents are clean, typed, generated images. Real photographs will score lower.
- Eligibility "correct" means it matches the conditions as recorded here, which still need checking against official sources.
- To strengthen the report, add sample documents photographed with a phone and record those results separately.
