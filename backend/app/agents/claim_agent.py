"""Drafts a support message from confirmed facts. Falls back to a template; never sends anything."""
import json
import re
from datetime import date

from app.agents import llm, prompts
from app.schemas.agents import ClaimDraft
from app.utils.money import fmt

ASK = {"warranty": "a warranty repair or replacement", "return": "a return", "replacement": "a replacement", "support": "help with this item"}
SOURCE = {"source_verified": "Stated on your document", "user_confirmed": "Confirmed by you"}


def nice(v) -> str | None:
    if not v:
        return None
    day = date.fromisoformat(str(v)[:10])
    return f"{day.day} {day:%B %Y}"


def facts(p: dict, kind: str, today: date) -> dict:
    """Sort what we know into confirmed / needs checking. Pure code, shown to the user as is."""
    confirmed: list[dict] = []
    verify: list[str] = []
    w, r = p["warranty"], p["return_policy"]
    for label, v in (("Product", p["product_name"]), ("Seller", p["merchant"]), ("Purchase date", nice(p["purchase_date"])),
                     ("Invoice number", p["invoice_number"]),
                     ("Price paid", fmt(p["purchase_price"], p["currency"]) if p["purchase_price"] is not None else None)):
        if v:
            confirmed.append({"label": label, "value": v})
        else:
            verify.append(f"{label} isn't recorded.")
    if p["documents"]:
        confirmed.append({"label": "Proof of purchase", "value": ", ".join(x["file_name"] for x in p["documents"])})
    else:
        verify.append("No invoice or receipt is stored for this purchase.")
    status = "needs verification"
    if kind == "warranty":
        if not w:
            verify.append("No warranty is recorded. Ask the seller whether one applies.")
        elif not w["end_date"]:
            verify.append("The warranty end date isn't recorded.")
        elif date.fromisoformat(w["end_date"]) < today:
            status = "expired"
            verify.append(f"The recorded warranty ended on {nice(w['end_date'])}.")
        elif w["verification_status"] == "unverified":
            verify.append("The recorded warranty hasn't been confirmed.")
        else:
            status = "confirmed"
            confirmed.append({"label": "Warranty until", "value": nice(w["end_date"]), "source": SOURCE[w["verification_status"]]})
        if w and w["provider"]:
            confirmed.append({"label": "Warranty provider", "value": w["provider"]})
        verify.append("Whether this particular fault is covered. Only the warranty provider can decide that.")
    elif kind in ("return", "replacement"):
        day = (r or {}).get(f"{kind}_deadline")
        if not day:
            verify.append(f"No {kind} deadline is recorded.")
        elif date.fromisoformat(day) < today:
            status = "expired"
            verify.append(f"The recorded {kind} deadline passed on {nice(day)}.")
        elif r["verification_status"] == "unverified":
            verify.append(f"The recorded {kind} deadline hasn't been confirmed.")
        else:
            status = "confirmed"
            confirmed.append({"label": f"{kind.capitalize()} deadline", "value": nice(day), "source": SOURCE[r["verification_status"]]})
        verify.append("Whether the item meets the seller's conditions.")
    ev = []
    if w and w["coverage_details"] and kind == "warranty":
        ev.append({"label": "Warranty terms on record", "text": w["coverage_details"]})
    if r and r["policy_text"] and kind in ("return", "replacement"):
        ev.append({"label": "Return terms on record", "text": r["policy_text"]})
    return {"status": status, "confirmed": confirmed, "needs_verification": verify, "evidence": ev}


def template(p: dict, kind: str, issue: str, f: dict) -> ClaimDraft:
    rows = "\n".join(f"{x['label']}: {x['value']}" for x in f["confirmed"] if x["label"] != "Proof of purchase")
    ask = f"I would like to request {ASK[kind]}." if f["status"] == "confirmed" or kind == "support" \
        else f"Could you please confirm whether this qualifies for {ASK[kind]}?"
    proof = "I can share a copy of the proof of purchase.\n\n" if p["documents"] else ""
    title = {"warranty": "Warranty request", "return": "Return request", "replacement": "Replacement request", "support": "Support request"}[kind]
    hello = f"Hello {p['merchant']} team" if p["merchant"] else "Hello"
    return ClaimDraft(subject=f"{title}: {p['product_name']}"[:200], body=(
        f"{hello},\n\nI am writing about a product I bought. Here are the details:\n\n{rows}\n\nThe issue: {issue.strip()}\n\n"
        f"{ask} Please let me know the next steps and anything else you need from me.\n\n{proof}Thank you,\n[Your name]"))


_LEGAL = re.compile(r"consumer (protection|court|rights)|legal|lawyer|lawsuit|by law|already (submitted|filed)", re.I)
_ASSERTS = re.compile(r"(is|still|remains|are) (\w+ )?(covered|under warranty|within (the |its )?(warranty|return))", re.I)


PROOF = "I can share a copy of the proof of purchase."
_ATTACHED = re.compile(
    r"[^.!?\n]*?\b(?:(?:i|we)(?:\s+have|'ve|\u2019ve|\s+am|'m|\u2019m|\s+are)?(?:\s+also)?\s+(?:attach|enclos)\w*|please\s+(?:find|see)\b[^.!?\n]{0,40}\b(?:attach|enclos)\w*"
    r"|(?:^|(?<=[.!?]\s)|(?<=\n))(?:attached|enclosed)\b|(?:is|are)\s+(?:also\s+)?(?:attached|enclosed)\b)"
    r"(?:[^.!?\n]|[.](?=\S))*[.!?]?", re.I)


def unattached(body: str, has_proof: bool) -> str:
    """TrueTally sends nothing, so a draft may offer the proof of purchase but not say it is attached."""
    offered = not has_proof or PROOF in body

    def swap(_):
        nonlocal offered
        text, offered = ("" if offered else PROOF), True
        return text
    body = re.sub(r"[ \t]+", " ", _ATTACHED.sub(lambda m: (" " if m.group(0)[:1] == " " else "") + swap(m), body))
    return re.sub(r"\n{3,}", "\n\n", re.sub(r" *\n *", "\n", body)).strip()


def figures(s: str) -> set[str]:
    return {n.lstrip("0") or "0" for n in re.findall(r"\d+", s.replace(",", ""))}


def safe(draft: ClaimDraft, p: dict, issue: str, f: dict) -> bool:
    """No number, and no legal or coverage assertion, that the facts or the user didn't supply."""
    allowed = figures(json.dumps([f["confirmed"], p["product_name"], p["merchant"], issue], ensure_ascii=False))
    allowed |= figures(str(p["purchase_date"] or "")) | figures(str(p["purchase_price"] or ""))
    text = f"{draft.subject}\n{draft.body}"
    if not figures(text) <= allowed or (_LEGAL.search(text) and not _LEGAL.search(issue)):
        return False
    return f["status"] == "confirmed" or not _ASSERTS.search(text)


async def run(p: dict, kind: str, issue: str, today: date) -> tuple[ClaimDraft, dict, str, str | None]:
    f = facts(p, kind, today)
    try:
        payload = {"request": ASK[kind], "status": f["status"], "confirmed": {x["label"]: x["value"] for x in f["confirmed"]}}
        draft = await llm.complete(prompts.CLAIM, f"FACTS: {json.dumps(payload, ensure_ascii=False)}\n<issue>{issue}</issue>", ClaimDraft, max_tokens=1200)
        draft.body = unattached(draft.body, bool(p["documents"]))
        if safe(draft, p, issue, f):
            return draft, f, "model", None
        return template(p, kind, issue, f), f, "rules", "unsupported_statement"
    except llm.LLMUnavailable as e:
        return template(p, kind, issue, f), f, "rules", str(e)
