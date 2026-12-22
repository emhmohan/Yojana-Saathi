# Demonstration and project report

## Before the demo

1. Start the app (see the README) and check that `/api/health` shows `"gemini": true`.
2. Log in as admin, check each scheme against its official page, correct it and press **Mark checked**.
3. Prepare a sample income certificate that you made yourself. Never use a real person's document.

## Demo script (about 8 minutes)

1. **Landing page:** state the problem and what the system does.
2. **Register:** show the recovery code.
3. **AI assistant:** "I am a 20 year old SC woman doing B.Sc in Tamil Nadu, family income 1.1 lakh. What can I get?" Point out the tool steps shown above the answer.
4. **Documents:** upload the sample certificate, correct a value, confirm.
5. **My schemes:** show eligible, may be eligible and not eligible, with reasons.
6. **Scheme page:** checklist, "Explain in simple words", switch to Tamil.
7. **Missing information:** clear the income field and show that the result becomes "May be eligible".
8. **Admin:** paste official text, draft rules with AI, review, save; show the audit log.

## Likely viva questions

| Question | Answer |
|---|---|
| Where is the AI? | Gemini runs the assistant through function calling, extracts fields from documents, powers semantic search and explanations, and drafts rules for the admin. |
| Why not let AI decide eligibility? | A language model can be wrong and cannot justify a verdict reliably. Fixed rules give the same, explainable answer every time. |
| What is RAG here? | Relevant scheme text is retrieved by embedding similarity and given to Gemini, which answers only from it and cites it. |
| How is privacy handled? | Files are not stored, ID numbers are masked, passwords are hashed, users can delete everything. Names, income and masked document text are sent to Google's API. |
| What are the limits? | Scheme data needs manual checking; OCR is English only; the search index is in memory. |

## Report structure

1. Abstract
2. Introduction: problem, objectives, scope
3. Literature survey: myScheme, National Scholarship Portal, RAG, OCR
4. System analysis: existing and proposed system, feasibility, requirements
5. Design: architecture, data flow, database, use cases
6. Implementation: one section per module
7. Testing: the automated tests in `backend/tests` and user scenarios
8. Results with screenshots
9. Conclusion and future work
10. References and appendix (selected code)

## Deployment (not done yet)

- **Database:** a MongoDB Atlas cluster; set `MONGO_URL`.
- **Backend:** a container host such as Render, built from `backend/Dockerfile`; set `GEMINI_API_KEY`, `ADMIN_EMAIL`, `ADMIN_PASSWORD`, `JWT_SECRET`.
- **Frontend:** Vercel or Netlify with `frontend` as the root, and a rewrite of `/api/*` to the backend URL.

The rate limiter is per process, so run one instance.
