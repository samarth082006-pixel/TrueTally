"""OCR -> Purchase agent -> Policy agent -> dates (code) -> Action agent -> editable draft.
Agents return data only. Nothing here creates a purchase or a reminder."""
import base64
import io
import logging
from datetime import UTC, date, datetime

from starlette.concurrency import run_in_threadpool

from app.agents import action_agent, policy_agent, purchase_agent
from app.config import get_settings
from app.dependencies import User
from app.schemas.agents import POLICY_FIELDS, PolicyExtraction, PurchaseExtraction
from app.services import ocr_service, pdf_service, storage_service
from app.utils import dates
from app.utils.errors import ApiError

log = logging.getLogger("truetally")
PASSED = {"return_deadline": "The return deadline on this document has already passed.",
          "replacement_deadline": "The replacement deadline on this document has already passed.",
          "warranty_expiry": "The warranty on this document has already ended."}
NEED_DATE = "Add the purchase date to work this out"


def now() -> str:
    return datetime.now(UTC).isoformat()


def compute_deadlines(p: PurchaseExtraction, pol: PolicyExtraction) -> dict:
    """Every date the draft proposes. `exact` marks dates that needed no assumption."""
    bought = date.fromisoformat(p.purchase_date.value) if p.purchase_date.value else None
    out: dict = {"warranty_start": None, "warranty_end": None, "return_deadline": None, "replacement_deadline": None}
    exact: dict[str, bool] = {}
    notes: dict[str, str] = {}
    if pol.warranty_end.value:
        out["warranty_end"], exact["warranty_end"] = pol.warranty_end.value, True
    elif pol.warranty_months.value and bought:
        out["warranty_start"], out["warranty_end"] = bought.isoformat(), dates.add_months(bought, pol.warranty_months.value).isoformat()
        exact["warranty_end"] = True
        notes["warranty_end"] = f"Purchase date plus {pol.warranty_months.value} months"
    elif pol.warranty_months.value:
        notes["warranty_end"] = NEED_DATE
    for key in ("return", "replacement"):
        printed, window, name = getattr(pol, f"{key}_deadline"), getattr(pol, f"{key}_window_days"), f"{key}_deadline"
        if printed.value:
            out[name], exact[name] = printed.value, True
        elif window.value and bought:
            from_delivery = policy_agent.delivery_based(window)
            out[name], exact[name] = dates.add_days(bought, window.value).isoformat(), not from_delivery
            notes[name] = f"Purchase date plus {window.value} days" if not from_delivery else \
                f"{window.value} days from purchase. The document counts from delivery, so change this if your delivery date differs"
        elif window.value:
            notes[name] = NEED_DATE
    return {**out, "exact": exact, "notes": notes}


async def build_draft(text: str, u: User, ocr_engine: str, image_url: str | None = None, on_stage=None) -> tuple[dict, list[dict]]:
    runs: list[dict] = []

    def ran(agent, err, output, summary):
        runs.append({"agent_name": agent, "status": "fallback" if err else "succeeded",
                     "input_summary": summary, "output_data": output, "error_message": err})

    async def stage(s):
        if on_stage:
            await on_stage(s)

    size = f"{len(text)} characters of document text"
    await stage("extracting")
    p, p_engine, warnings, err = await purchase_agent.run(text, u.today, image_url)
    fields = {k: getattr(p, k).model_dump() for k in PurchaseExtraction.model_fields}
    ran("purchase_intelligence", err, fields, size)

    await stage("checking_policies")
    pol, pol_engine, err = await policy_agent.run(text)
    policy = {k: getattr(pol, k).model_dump() for k in POLICY_FIELDS}
    ran("policy_intelligence", err, {**policy, "ambiguities": pol.ambiguities}, size)

    computed = compute_deadlines(p, pol)
    await stage("planning")
    available = {k: date.fromisoformat(computed[c]) for k, c in (("return_deadline", "return_deadline"),
                 ("replacement_deadline", "replacement_deadline"), ("warranty_expiry", "warranty_end")) if computed[c]}
    if pol.maintenance_interval_months.value and p.purchase_date.value:
        available["maintenance"] = dates.next_interval(date.fromisoformat(p.purchase_date.value), pol.maintenance_interval_months.value, u.today)
    left = {k: (v - u.today).days for k, v in available.items()}
    warnings += [PASSED[k] for k, days in left.items() if days < 0 and k in PASSED]
    plan, a_engine, err = await action_agent.run(p.product_name.value, left)
    suggestions = [{**s.model_dump(), "due_date": available[s.reminder_type].isoformat()} for s in plan]
    ran("action_planning", err, {"suggestions": suggestions}, f"{len(available)} computed deadlines")

    missing = [k for k in ("merchant", "product_name", "purchase_date", "total_amount") if getattr(p, k).value is None]
    return {"fields": fields, "policy": policy, "ambiguities": pol.ambiguities, "computed": computed, "suggestions": suggestions,
            "warnings": warnings, "missing": missing,
            "engines": {"ocr": ocr_engine, "extraction": p_engine, "policy": pol_engine, "actions": a_engine}}, runs


def _vision_url(data: bytes, mime: str) -> str | None:
    if not get_settings().llm_vision_model:
        return None
    img = pdf_service.images(data, mime)[0]
    img.thumbnail((1600, 1600))
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=85)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


async def analyze(u: User, doc: dict) -> None:
    """Background job. Always leaves the document in `ready` or `failed`."""
    async def stage(s: str, **more):
        await u.db.update("documents", {"id": f"eq.{doc['id']}", "user_id": f"eq.{u.id}"}, {"processing_status": s, **more})

    async def fail(message: str):
        try:
            await stage("failed", error_message=message)
            await u.db.insert("agent_runs", {"user_id": u.id, "agent_name": "document_pipeline", "status": "failed", "error_message": message})
        except Exception as e:
            log.error("could not record failure: %s", type(e).__name__)

    try:
        data = await storage_service.download(u.db, doc["file_path"])
        result = await run_in_threadpool(ocr_service.read, data, doc["mime_type"])
        image_url = await run_in_threadpool(_vision_url, data, doc["mime_type"])
        await stage("extracting", extracted_text=result.text[:50000], ocr_engine=result.engine)
        draft, runs = await build_draft(result.text, u, result.engine, image_url, stage)
        invoice = draft["fields"]["invoice_number"]["value"]
        dup = invoice and await u.db.one("purchases", {"user_id": f"eq.{u.id}", "invoice_number": f"eq.{invoice}", "select": "id,product_name"})
        if dup:
            draft["duplicate"] = dup
            draft["warnings"].append(f"Invoice {invoice} is already saved as “{dup['product_name']}”.")
        for r in runs:
            await u.db.insert("agent_runs", {"user_id": u.id, **r})
        await stage("ready", draft=draft, error_message=None)
    except ocr_service.OcrError as e:
        await fail(str(e))
    except ApiError as e:
        await fail(e.message)
    except Exception as e:
        log.error("analysis failed doc=%s %s", doc["id"], type(e).__name__)
        await fail("Something went wrong while reading this document. Try again or enter the details by hand.")
