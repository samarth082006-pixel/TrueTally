from collections import defaultdict
from decimal import Decimal

from fastapi import APIRouter

from app.api.routes.subscriptions import present as present_sub
from app.api.routes.subscriptions import recurring
from app.dependencies import CurrentUser
from app.services import purchase_service, reminder_service

router = APIRouter(prefix="/dashboard", tags=["dashboard"])
AT_RISK = ("return_deadline", "replacement_deadline", "warranty_expiry")


def money(d: dict) -> list[dict]:
    return [{"currency": c, "amount": float(v)} for c, v in sorted(d.items())]


@router.get("/summary")
async def summary(u: CurrentUser):
    await reminder_service.roll_subscriptions(u.db, u.today, u.timezone)
    rows = await u.db.select("purchases", {"user_id": f"eq.{u.id}", "status": "eq.active", "limit": 5000,
                                           "order": "created_at.desc", "select": purchase_service.EMBED})
    purchases = [purchase_service.present(r, u.today) for r in rows]
    pending = await reminder_service.list_reminders(u.db, u.today, "pending")
    subs = [present_sub(s, u.today) for s in
            await u.db.select("subscriptions", {"user_id": f"eq.{u.id}", "status": "eq.active", "order": "next_renewal.asc"})]
    value: dict[str, Decimal] = defaultdict(Decimal)
    for p in purchases:
        if p["purchase_price"] is not None:
            value[p["currency"]] += Decimal(str(p["purchase_price"]))
    soon = [r for r in pending if 0 <= r["days_left"] <= 30]
    risk: dict[str, Decimal] = defaultdict(Decimal)
    risky: dict[str, dict] = {}
    for r in soon:
        p = r.get("purchases")
        if r["reminder_type"] in AT_RISK and p and p["status"] == "active" and p["id"] not in risky:
            risky[p["id"]] = {"id": p["id"], "product_name": p["product_name"], "reminder_type": r["reminder_type"], "days_left": r["days_left"]}
            if p["purchase_price"] is not None:
                risk[p["currency"]] += Decimal(str(p["purchase_price"]))
    return {
        "purchase_value": money(value), "purchase_count": len(purchases),
        "unpriced_count": sum(p["purchase_price"] is None for p in purchases),
        "active_warranties": sum(p["warranty_status"] in ("active", "expiring") for p in purchases),
        "upcoming_deadlines": len(soon), "overdue": sum(r["overdue"] for r in pending),
        "renewals": subs[:5], "renewals_due": sum(0 <= s["days_left"] <= 30 for s in subs), "recurring": recurring(subs),
        "money_at_risk": money(risk), "at_risk": list(risky.values()), "recent_purchases": purchases[:5],
        "reminders": [r for r in pending if r["days_left"] >= 0][:6],
        "has_demo": any(p["is_demo"] for p in purchases) or any(s["is_demo"] for s in subs),
        "today": u.today.isoformat(), "display_name": u.display_name}
