import re
from datetime import date

from app.dependencies import User
from app.schemas.api import PurchaseIn, PurchasePatch
from app.services import reminder_service, storage_service
from app.utils import dates
from app.utils.errors import ApiError, not_found

EMBED = "*,warranties(*),return_policies(*),documents!documents_purchase_id_fkey(id,file_name,mime_type,document_type,created_at)"
CORE = ("product_name", "category", "merchant", "purchase_price", "currency", "purchase_date", "invoice_number")
EXTRA = ("maintenance_interval_months", "notes", "skip_reminders")


def _one(v):
    return (v[0] if v else None) if isinstance(v, list) else v


def present(p: dict, today: date) -> dict:
    p = dict(p)
    w, r = _one(p.pop("warranties", None)), _one(p.pop("return_policies", None))

    def left(src, key):
        day = reminder_service.d(src[key]) if src and src.get(key) else None
        return (day - today).days if day else None
    days = left(w, "end_date")
    state = "none" if not w else "unknown" if days is None else "expired" if days < 0 else "expiring" if days <= 30 else "active"
    return {**p, "warranty": w, "return_policy": r, "warranty_status": state, "warranty_days_left": days,
            "return_days_left": left(r, "return_deadline"), "replacement_days_left": left(r, "replacement_deadline")}


def pattern(q: str) -> str:
    """User text -> a safely quoted PostgREST ilike value."""
    return '"*' + re.sub(r'[%*_\\"]', " ", q).strip() + '*"'


async def list_purchases(u: User, *, q=None, category=None, merchant=None, status="active", sort="date_desc", page=1, page_size=24):
    params: dict = {"user_id": f"eq.{u.id}", "select": EMBED, "limit": page_size, "offset": (page - 1) * page_size}
    params["order"] = {"date_desc": "purchase_date.desc.nullslast,created_at.desc", "date_asc": "purchase_date.asc.nullslast,created_at.asc",
                       "price_desc": "purchase_price.desc.nullslast,id", "price_asc": "purchase_price.asc.nullslast,id"}[sort]
    if status != "all":
        params["status"] = f"eq.{status}"
    if category:
        params["category"] = f"eq.{category}"
    if merchant:
        params["merchant"] = f"eq.{merchant}"
    if q and q.strip():
        p = pattern(q)
        params["or"] = f"(product_name.ilike.{p},merchant.ilike.{p},invoice_number.ilike.{p},category.ilike.{p})"
    rows, total = await u.db.select("purchases", params, count=True)
    return {"items": [present(r, u.today) for r in rows], "total": total, "page": page, "page_size": page_size}


async def facets(u: User) -> dict:
    rows = await u.db.select("purchases", {"user_id": f"eq.{u.id}", "select": "category,merchant", "limit": 5000})
    return {"categories": sorted({r["category"] for r in rows}), "merchants": sorted({r["merchant"] for r in rows if r["merchant"]})}


async def get(u: User, purchase_id) -> dict:
    row = await u.db.one("purchases", {"id": f"eq.{purchase_id}", "user_id": f"eq.{u.id}", "select": EMBED})
    if not row:
        raise not_found("Purchase")
    return present(row, u.today)


async def detail(u: User, purchase_id) -> dict:
    p = await get(u, purchase_id)
    rem = await u.db.select("reminders", {"purchase_id": f"eq.{purchase_id}", "user_id": f"eq.{u.id}", "order": "due_at.asc"})
    events = await u.db.select("purchase_events", {"purchase_id": f"eq.{purchase_id}", "order": "event_date.desc", "limit": 100})
    return {**p, "reminders": [reminder_service.present(r, u.today) for r in rem], "events": events}


def finish_warranty(w: dict | None, purchase_date: date | None) -> dict | None:
    """Fill in whichever of start and end follows from what was confirmed."""
    if not w or not any(v not in (None, "") for k, v in w.items() if k not in ("verification_status", "source_document_id")):
        return None
    w = dict(w)
    start, end = reminder_service.d(w.get("start_date")) or purchase_date, reminder_service.d(w.get("end_date"))
    if end is None and start and w.get("duration_months"):
        end = dates.add_months(start, int(w["duration_months"]))
    if start and end and end < start:
        raise ApiError(422, "invalid_value", "The warranty can't end before it starts.")
    w["start_date"], w["end_date"] = start.isoformat() if start else None, end.isoformat() if end else None
    return w


def finish_policy(r: dict | None, purchase_date: date | None) -> dict | None:
    if not r:
        return None
    r = dict(r)
    for key in ("return", "replacement"):
        window = r.pop(f"{key}_window_days", None)
        if window and not r.get(f"{key}_deadline") and purchase_date:
            r[f"{key}_deadline"] = dates.add_days(purchase_date, int(window)).isoformat()
    return r if any(r.get(k) for k in ("return_deadline", "replacement_deadline", "policy_text")) else None


def _check_deadlines(p: dict, r: dict | None) -> None:
    bought = reminder_service.d(p.get("purchase_date"))
    for k, label in (("return_deadline", "return"), ("replacement_deadline", "replacement")):
        day = reminder_service.d((r or {}).get(k))
        if bought and day and day < bought:
            raise ApiError(422, "invalid_value", f"The {label} deadline can't be before the purchase date.")


async def _save(u: User, purchase_id, fields: dict, warranty, policy, event: dict, document_id=None) -> dict:
    _check_deadlines(fields, policy)
    new_id = await u.db.rpc("save_purchase", {
        "p_purchase_id": str(purchase_id) if purchase_id else None, "p_fields": fields, "p_warranty": warranty, "p_return": policy,
        "p_reminders": reminder_service.desired(fields, warranty, policy, u.today, u.timezone), "p_event": event,
        "p_document_id": str(document_id) if document_id else None})
    return await detail(u, new_id)


def _verification(doc: dict | None, keys: dict[str, str], saved: dict) -> str:
    """source_verified only when every confirmed date equals the one the document evidenced."""
    computed = ((doc or {}).get("draft") or {}).get("computed") or {}
    exact = computed.get("exact") or {}
    given = [(saved[k], c) for k, c in keys.items() if saved.get(k)]
    return "source_verified" if given and all(v == computed.get(c) and exact.get(c) for v, c in given) else "user_confirmed"


async def create(u: User, body: PurchaseIn, demo: bool = False) -> dict:
    data = body.model_dump(mode="json")
    doc = None
    if body.document_id:
        doc = await u.db.one("documents", {"id": f"eq.{body.document_id}", "user_id": f"eq.{u.id}"})
        if not doc:
            raise not_found("Document")
        if doc["purchase_id"]:
            raise ApiError(409, "conflict", "This document is already saved to a purchase.")
    warranty = finish_warranty(data["warranty"], body.purchase_date)
    policy = finish_policy(data["return_policy"], body.purchase_date)
    if warranty:
        warranty |= {"verification_status": _verification(doc, {"end_date": "warranty_end"}, warranty), "source_document_id": doc["id"] if doc else None}
    if policy:
        policy["verification_status"] = _verification(doc, {k: k for k in ("return_deadline", "replacement_deadline")}, policy)
        policy["policy_source"] = policy.get("policy_source") or (doc["file_name"][:200] if doc else "Entered by you")
    fields = {k: data[k] for k in CORE} | {
        "status": "active", "extraction_status": "user_confirmed" if doc else "manual", "is_demo": demo,
        "metadata": {k: data[k] for k in EXTRA if data[k]}}
    event = {"event_type": "created", "description": "Confirmed from an uploaded document" if doc else "Added by hand"}
    return await _save(u, None, fields, warranty, policy, event, body.document_id)


async def update(u: User, purchase_id, body: PurchasePatch) -> dict:
    cur = await get(u, purchase_id)
    sent, data = body.model_fields_set, body.model_dump(mode="json")
    fields = {k: data[k] if k in sent else cur[k] for k in (*CORE, "status")}
    meta = dict(cur["metadata"] or {})
    for k in EXTRA:
        if k in sent:
            meta.pop(k, None)
            if data[k]:
                meta[k] = data[k]
    fields["metadata"] = meta
    warranty, policy = cur["warranty"], cur["return_policy"]
    if "warranty" in sent:
        new = finish_warranty(data["warranty"], reminder_service.d(fields["purchase_date"]))
        if new:
            same = warranty and all(warranty.get(k) == new.get(k) for k in ("start_date", "end_date", "duration_months"))
            new |= {"verification_status": warranty["verification_status"] if same else "user_confirmed",
                    "source_document_id": (warranty or {}).get("source_document_id")}
        warranty = new
    if "return_policy" in sent:
        new = finish_policy(data["return_policy"], reminder_service.d(fields["purchase_date"]))
        if new:
            same = policy and all(policy.get(k) == new.get(k) for k in ("return_deadline", "replacement_deadline"))
            new["verification_status"] = policy["verification_status"] if same else "user_confirmed"
            new["policy_source"] = new.get("policy_source") or (policy or {}).get("policy_source") or "Entered by you"
        policy = new
    kind, text = "updated", "Details edited"
    if fields["status"] != cur["status"]:
        kind, text = {"archived": ("archived", "Archived"), "returned": ("returned", "Marked as returned"),
                      "active": ("restored", "Moved back to active")}[fields["status"]]
    return await _save(u, purchase_id, fields, warranty, policy, {"event_type": kind, "description": text})


async def delete(u: User, purchase_id) -> None:
    docs = await u.db.select("documents", {"purchase_id": f"eq.{purchase_id}", "user_id": f"eq.{u.id}", "select": "file_path"})
    if not await u.db.delete("purchases", {"id": f"eq.{purchase_id}", "user_id": f"eq.{u.id}"}):
        raise not_found("Purchase")
    await storage_service.remove(u.db, [x["file_path"] for x in docs])
