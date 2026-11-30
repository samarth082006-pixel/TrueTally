# API

Base path `/api/v1`. Send `Authorization: Bearer <Supabase access token>` on everything except `/health`.
Interactive docs are at `/docs` outside production.

Errors: `{"error": {"code": "not_found", "message": "Purchase not found.", "details": []}}`

| Method and path | Purpose |
|---|---|
| `POST /documents/upload` | multipart `file`, optional `document_type`, optional `purchase_id` to attach to a saved purchase. JPG, PNG, PDF up to 10 MB |
| `POST /documents/{id}/analyze` | 202. Starts reading in the background |
| `GET /documents/{id}/status` | `uploaded, reading, extracting, checking_policies, planning, ready, failed, confirmed` |
| `GET /documents/{id}` | Document with its draft and extracted text |
| `GET /documents/{id}/url?download=` | Signed URL, valid five minutes |
| `GET /documents` | Uploads awaiting confirmation |
| `DELETE /documents/{id}` | Delete the document and its file |
| `GET /purchases` | `q, category, merchant, status, sort, page, page_size` |
| `GET /purchases/facets` | Categories and merchants in use |
| `POST /purchases` | Create. `document_id` confirms a draft |
| `GET, PATCH, DELETE /purchases/{id}` | Detail, edit (`status`: active, archived, returned), delete |
| `GET /reminders?status=` | With `days_left`, `priority`, `overdue` |
| `POST /reminders` | Own reminder (`maintenance` or `custom`) |
| `PATCH /reminders/{id}` | Complete, dismiss, reopen. Dates of derived reminders are edited on their source |
| `GET, POST /subscriptions`, `PATCH, DELETE /subscriptions/{id}` | Subscriptions and estimated recurring spend |
| `POST /ai/search` | `{"question"}` to an answer plus matching records |
| `POST /ai/claim-draft` | `{"purchase_id", "issue", "kind"}` to a draft plus confirmed and unverified facts |
| `GET /ai/status` | Which OCR engines and model are configured |
| `GET /dashboard/summary` | Overview figures |
| `GET, PATCH /profile` | Name, timezone, currency |
| `POST, DELETE /demo` | Add or remove labelled fictional records |
| `DELETE /account` | `{"confirm": "<the account's email>"}` |
| `GET /health` | Public |

Limits per user per minute: upload 20, analyze 10, search 30, claim 10, demo 5. They are held in memory, so they apply per instance.
