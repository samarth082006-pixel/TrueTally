# Test results

Run on 30 November 2026, Windows 11, Python 3.12, Node 24, against the [local stack](../dev/local-supabase/README.md).

| Suite | Result |
|---|---|
| `pytest tests/test_units.py` | 65 passed |
| `pytest tests/test_flows.py` | 29 passed |
| `dev/e2e/flow.mjs` in Edge: desktop, tablet, phone | all steps passed |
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

## Not tested

- **A live language model.** The model path ran against scripted replies and a local HTTP stub, not a real Qwen endpoint.
  Extraction accuracy with a model is unmeasured.
- **Hosted Supabase, Render and Vercel.** Nothing is deployed. Auth, PostgREST and Postgres were the real software; Storage was
  a stand-in that evaluates the real policies.
- **Delivery of emails** for confirmation and password reset. The recovery link itself was tested.
- **The Docker image.** Docker wasn't available.
- **Real photographs of receipts.** The image sample is synthetic. Installing the PWA and camera capture weren't tried on a phone.
