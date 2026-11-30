# TrueTally

**Your purchases deserve a memory.** TrueTally turns receipts and invoices into purchase records you've checked, then
watches the return, warranty and renewal dates that follow.

**Live demo:** https://truetally.vercel.app

## The problem

People miss return windows, forget warranties, and can't find the receipt when something breaks. Expense trackers record
where the money went, but not the rights that came with the purchase, and those expire quietly.

## The solution

Upload a receipt, see extracted values beside the words they came from, fix anything wrong, and confirm. Nothing becomes a
purchase record until you do. Then:

- **Return Radar** shows return, replacement, warranty and renewal deadlines by urgency. Code calculates the dates, not AI.
- **Money at Risk** shows what you paid for items with a deadline in the next 30 days.
- **Purchase Time Machine** answers questions such as "Which of my warranties expire next month?" from your own records.
- **Claim Assistant** drafts a message from confirmed facts. It never contacts a seller.

AI proposes and code checks: extracted values must be traceable to the document, missing values stay blank, and if the model
is unavailable the app falls back to pattern matching and says so.

## Try it in two minutes

1. Register at the live demo. Any email works; no card or bank connection.
2. Click **Load demo records**, then look at **Overview** and **Return Radar**.
3. Open **Add purchase > Invoice (PDF)**, check the evidence, and confirm.
4. In **AI Purchase Search**, ask "Which of my warranties expire next month?"

## Layout

| Path | Contents |
|---|---|
| `frontend/` | Next.js (App Router), TypeScript, Tailwind, shadcn/ui, installable PWA |
| `backend/` | FastAPI, Pydantic, OCR, agents |
| `database/migrations/` | Postgres schema, RLS, storage policies, functions |
| `dev/local-supabase/` | Docker-free local Supabase for development and tests |
| `docs/` | [Architecture](docs/architecture.md), [API](docs/api.md), [test results](docs/test-results.md) |

## Run it

You need Node 24, Python 3.12 and a Supabase project (or [the local stack](dev/local-supabase/README.md)).

1. **Database.** In the Supabase SQL editor run `database/migrations/0001` to `0004` in order. `0003` creates the private
   `documents` bucket and its policies.
2. **Backend.** Create `backend/.env` from the backend half of `.env.example`, then:
   ```bash
   cd backend && python -m venv .venv && . .venv/bin/activate   # Windows: .venv\Scripts\activate
   pip install -r requirements-paddle.txt                       # or requirements.txt for RapidOCR only
   uvicorn app.main:app --reload
   ```
3. **Frontend.** Create `frontend/.env.local` from the frontend half, then `cd frontend && npm ci && npm run dev`.

Without `LLM_*` values everything still works: extraction and search use pattern matching, claims use a template, and the
UI says so.

## Deploy

**Supabase**
- Run the migrations as above.
- Authentication > URL configuration: set Site URL to your Vercel URL and add `https://YOUR-APP/auth/callback**` to the redirect list.
- Google sign-in (optional): create a Google OAuth web client with redirect URI `https://YOUR-REF.supabase.co/auth/v1/callback`, then enable
  Google under Authentication > Sign In / Providers. The button appears by itself once it is on. Keep email confirmation on with it.
- Supabase's built-in email is rate-limited. Add your own SMTP for real users.
- Token signing: new projects use asymmetric keys, which the backend verifies through JWKS. For legacy projects set `SUPABASE_JWT_SECRET`.

**Render (API).** New > Blueprint, pick this repo (`render.yaml`), fill in the secret values. Health check: `/api/v1/health`.
The blueprint builds with RapidOCR. To use PaddleOCR set the Docker build argument `WITH_PADDLE=true` and use an instance with at least 2 GB RAM.

**Vercel (API, instead of Render).** Import the repo a second time with Root Directory `backend`. Set the backend variables plus
`OCR_ENGINE=rapid` and `MAX_UPLOAD_MB=4` here, and `NEXT_PUBLIC_MAX_UPLOAD_MB=4` on the frontend, since functions accept 4.5 MB bodies.
Set `LLM_API_URL=https://ai-gateway.vercel.sh/v1` and `LLM_MODEL` to use AI Gateway with no key: the API sends the deployment's own identity
(the team needs a payment method on file). The live demo uses Groq instead: `LLM_API_URL=https://api.groq.com/openai/v1`,
`LLM_MODEL=openai/gpt-oss-120b` and an `LLM_API_KEY`. Reading runs inside the request there. Rate limits are per instance.

**Vercel (frontend).** Import the repo, set Root Directory to `frontend`, add the three `NEXT_PUBLIC_*` variables.
Then set `FRONTEND_URL` on Render to the exact Vercel origin (comma-separate several) so CORS allows it.

**Check it.** Open `https://YOUR-API/api/v1/health`, register, load demo records, ask the warranty question, upload a sample.

## Test

```bash
cd backend && pip install -r requirements-dev.txt
pytest tests/test_units.py      # no services needed
pytest                          # plus end-to-end flows; needs the local stack
cd ../frontend && npm run lint && npm run build
```

## Known limits

- Reminders appear in the app. There is no push, email or calendar sync.
- Rate limits and background jobs are in-process. If the API restarts mid-read, the document can be retried after ten minutes.
- OCR models are English/Latin. Other scripts need different PP-OCR models.
- One product per document: a multi-item receipt yields the main item, and the rest can be added by hand.
- Category is inferred from the product name.
- Offline, the PWA shows an offline page. Records aren't stored on the device.

MIT licensed.
