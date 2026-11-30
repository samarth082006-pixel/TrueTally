# Test results

Run on 30 November 2026, Windows 11, Python 3.12, Node 24, against the [local stack](../dev/local-supabase/README.md).

| Suite | Result |
|---|---|
| `pytest tests/test_units.py` | 93 passed |
| `pytest tests/test_flows.py` | 30 passed |
| `dev/e2e/flow.mjs` in Edge: desktop, tablet, phone | all 44 steps passed, three runs in a row |
| `ruff check` | clean |
| `npm run lint` | 0 errors, 2 warnings (deliberate full-page redirects) |
| `npm run build` | passes |

| Flow | Covered by |
|---|---|
| 1 New user | API and browser |
| 2 Receipt upload to vault | API (PDF and image) and browser. PaddleOCR and RapidOCR each read the sample image correctly |
| 3 Reminder | API and browser: create, complete, undo, dismiss, re-date, no duplicates |
| 4 Time Machine | API and browser, against database rows, including no-match answers |
| 5 Claim Assistant | API and browser: edit, copy, download |
| 6 Privacy | API, Data API with RLS alone, and Storage policies: another user is denied everywhere |

Also covered: invalid, oversized, damaged and mislabelled files; missing dates and warranty; unreadable images; OCR crash; model
endpoint down, returning bad JSON, hallucinating or stretching values; wrong fields edited before saving; API failure in the
browser; empty states; offline page; password recovery link; account deletion.

## Live deployment

Checked by hand in Chrome on https://truetally.vercel.app with the API on Vercel and hosted Supabase (real Auth and Storage):
sign-up, image upload with RapidOCR, PDF upload, review, save with two reminders, dashboard, Return Radar, the warranty question,
a no-match question, claim draft, duplicate warning. Anonymous access is refused by every table checked and by the API.
A different user id, tested in SQL under the `authenticated` role, reads 0 rows from all nine tables and 0 files while the owner's exist.

Account deletion ran on the live site on 2026-11-30: key check, files, then account, all 200 in the Supabase logs, and no rows or files left.
It was the only account, so no second user was present. Confirming by email was added afterwards. Locally it is tested end to end in the API and the browser, with a second account that keeps its records and files.
On the live site only the dialog was checked: it shows the email and stays disabled for `DELETE`.

## Not tested

- **A real Google sign-in.** The button, redirect and cancelled flow are tested against a stubbed provider.
- **Render.** The blueprint has not been run.

- **Model accuracy at scale.** On 2026-11-30 the live site used Groq `openai/gpt-oss-120b`: one sample PDF was read correctly (three agents)
  and four search questions were answered, two of them wrongly because everyday wording was taken for product names. That is fixed and tested.
- **Delivery of emails** for confirmation and password reset. The recovery link itself was tested.
- **The Docker image.** Docker wasn't available.
- **Real photographs of receipts.** The image sample is synthetic. Installing the PWA and camera capture weren't tried on a phone.
