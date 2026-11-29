# Architecture

```
Browser (Next.js PWA on Vercel)
  |-- Supabase Auth ............ sign up, log in, reset; session in cookies
  '-- FastAPI (Render) ......... every read and write, with the user's JWT
        |-- PostgREST .......... the same JWT, so RLS applies
        |-- Storage ............ private bucket, the same JWT, short-lived signed URLs
        |-- OCR ................ PDF text layer, then PaddleOCR, then RapidOCR
        '-- LLM endpoint ....... OpenAI-compatible, optional
```

## Trust boundaries

1. **Identity** comes only from the verified token (`app/dependencies.py`): signature, expiry, audience, issuer and role.
   No request body has a `user_id`; unknown fields are refused.
2. **Two ownership checks.** Services filter by `user_id`, and Postgres RLS checks again because the backend forwards the
   user's own token. The service-role key is used in one place, `DELETE /account`, for the id in the token.
3. **Model output is untrusted input.** Agents return data. They have no database, storage or network tools.
4. **Document text is untrusted input.** It is delimited in prompts, and whatever the model returns must be found in the
   document again by code before it is shown.

## Document pipeline

`Upload -> OCR -> Purchase agent -> validate -> Policy agent -> validate -> compute dates -> Action agent -> validate -> draft -> user review -> confirm`

* Nothing becomes a purchase until `POST /purchases`. That call runs `save_purchase()`, one transaction that writes the
  purchase, warranty, return policy, reminders, history and document link, all under RLS.
* `app/agents/grounding.py` drops any value whose evidence isn't in the document. Amounts must appear on a line. Dates
  must parse from the text. Warranty months and return days are re-read from the quoted line, so a model can point at
  evidence but can't change a number.
* A total on a labelled line ("Grand Total") outranks the model's choice. Conflicts lower confidence and raise a warning.
* Windows counted from delivery are marked inexact, since the delivery date isn't known.
* `verification_status` is `source_verified` only if the confirmed dates equal those the document evidenced exactly.
  Otherwise it is `user_confirmed`.

## Agents

| Agent | Model does | Code does |
|---|---|---|
| Purchase Intelligence | Locates fields and evidence | Grounding, totals, categories, dates |
| Policy Intelligence | Locates warranty and return terms | Re-reads numbers, rejects upsells and negations |
| Action Planning | Wording and choice of reminder types | Allowed types, dates, priority, de-duplication |
| Purchase Search | Intent and product words | Dates, prices, merchants, queries and the answer text |
| Claim Assistant | Drafts the message | Confirmed/unverified facts; rejects drafts with new numbers or legal or coverage claims |

If the endpoint is missing, slow or returns invalid JSON twice, each step falls back to rules or a template and the UI says so.
`agent_runs` records each run with a size-only input summary.

## Dates

`app/utils/dates.py` owns all date arithmetic. Reminders store `due_date` (calendar day) and `due_at` (end of that day in the
user's timezone). Changing timezone recomputes `due_at`. Subscription renewals roll from their original anchor so a plan
billed on the 31st doesn't drift. A warranty of N months ends on the same day N months after it starts.

## Money at risk

The sum paid for active purchases with an open return, replacement or warranty deadline in the next 30 days, counted once
per purchase and kept separate per currency. It is not recoverable money.
