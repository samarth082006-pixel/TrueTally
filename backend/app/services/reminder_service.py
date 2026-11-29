"""Deterministic deadlines and reminders. Dates in, dates out, no model involved."""
from datetime import date

from app.services.supabase import Db
from app.utils import dates

LABELS = {"return_deadline": "Return deadline", "replacement_deadline": "Replacement deadline",
          "warranty_expiry": "Warranty expires", "maintenance": "Maintenance due"}


def d(v) -> date | None:
    return v if isinstance(v, date) or v is None else date.fromisoformat(str(v)[:10])


def priority(due: date, today: date) -> str:
    left = (due - today).days
    return "critical" if left <= 7 else "upcoming" if left <= 30 else "normal"


def deadline_dates(purchase: dict, warranty: dict | None, policy: dict | None, today: date) -> dict[str, date]:
    out: dict[str, date] = {}
    if policy and policy.get("return_deadline"):
        out["return_deadline"] = d(policy["return_deadline"])
    if policy and policy.get("replacement_deadline"):
        out["replacement_deadline"] = d(policy["replacement_deadline"])
    if warranty and warranty.get("end_date"):
        out["warranty_expiry"] = d(warranty["end_date"])
    interval = (purchase.get("metadata") or {}).get("maintenance_interval_months")
    if interval and purchase.get("purchase_date"):
        out["maintenance"] = dates.next_interval(d(purchase["purchase_date"]), int(interval), today)
    return out


def desired(purchase: dict, warranty: dict | None, policy: dict | None, today: date, tz: str) -> list[dict]:
    """The full set of system reminders a confirmed purchase should have."""
    if purchase.get("status", "active") != "active":
        return []
    skip = set((purchase.get("metadata") or {}).get("skip_reminders") or [])
    out = []
    for kind, day in deadline_dates(purchase, warranty, policy, today).items():
        source = {"warranty_expiry": warranty, "maintenance": None}.get(kind, policy) or {}
        if kind in skip or source.get("verification_status") == "unverified":
            continue
        out.append({"reminder_type": kind, "title": f"{LABELS[kind]}: {purchase['product_name']}"[:300],
                    "description": None, "due_date": day.isoformat(), "due_at": dates.due_at(day, tz)})
    return out


def present(r: dict, today: date) -> dict:
    due = d(r["due_date"])
    left = (due - today).days
    return {**r, "days_left": left, "priority": priority(due, today), "overdue": r["status"] == "pending" and left < 0}


async def list_reminders(db: Db, today: date, status: str | None = None, limit: int = 500) -> list[dict]:
    params = {"user_id": f"eq.{db.user_id}", "order": "due_at.asc", "limit": limit,
              "select": "*,purchases(id,product_name,category,merchant,purchase_price,currency,status,is_demo),"
                        "subscriptions(id,service_name,amount,currency,is_demo)"}
    if status:
        params["status"] = f"eq.{status}"
    return [present(r, today) for r in await db.select("reminders", params)]


async def sync_subscription(db: Db, sub: dict, tz: str) -> None:
    key = f"subscription:{sub['id']}"
    mine = {"user_id": f"eq.{db.user_id}", "dedupe_key": f"eq.{key}"}
    if sub["status"] != "active":
        await db.delete("reminders", mine)
        return
    day = d(sub["next_renewal"])
    row = {"title": f"{'Renews' if sub['auto_renewal'] else 'Renewal due'}: {sub['service_name']}",
           "due_date": day.isoformat(), "due_at": dates.due_at(day, tz)}
    existing = await db.one("reminders", mine)
    if existing:
        if existing["due_date"] != row["due_date"]:
            row["status"] = "pending"
        await db.update("reminders", mine, row)
    else:
        await db.upsert("reminders", {**row, "user_id": db.user_id, "subscription_id": sub["id"], "dedupe_key": key,
                                      "reminder_type": "subscription_renewal", "source": "system"}, "user_id,dedupe_key")


async def roll_subscriptions(db: Db, today: date, tz: str) -> None:
    """Auto-renewing plans whose date has passed move to their next cycle."""
    rows = await db.select("subscriptions", {"user_id": f"eq.{db.user_id}", "status": "eq.active", "auto_renewal": "is.true",
                                             "next_renewal": f"lt.{today}"})
    for s in rows:
        nxt = dates.roll_renewal(d(s["billing_anchor"]), s["billing_cycle"], today)
        got = await db.update("subscriptions", {"id": f"eq.{s['id']}", "user_id": f"eq.{db.user_id}"}, {"next_renewal": nxt.isoformat()})
        if got:
            await sync_subscription(db, got[0], tz)


async def roll_maintenance(db: Db, today: date, tz: str) -> None:
    """A handled maintenance reminder comes back at its next interval."""
    rows = await db.select("reminders", {"user_id": f"eq.{db.user_id}", "reminder_type": "eq.maintenance", "source": "eq.system",
                                         "status": "neq.pending", "due_date": f"lt.{today}",
                                         "select": "id,purchases(purchase_date,metadata,status)"})
    for r in rows:
        p = r.get("purchases") or {}
        interval = (p.get("metadata") or {}).get("maintenance_interval_months")
        if interval and p.get("purchase_date") and p.get("status") == "active":
            day = dates.next_interval(d(p["purchase_date"]), int(interval), today)
            await db.update("reminders", {"id": f"eq.{r['id']}", "user_id": f"eq.{db.user_id}"},
                            {"due_date": day.isoformat(), "due_at": dates.due_at(day, tz), "status": "pending"})


async def retime(db: Db, tz: str) -> None:
    """After a timezone change, keep each reminder on the same calendar day."""
    rows = await db.select("reminders", {"user_id": f"eq.{db.user_id}", "status": "eq.pending", "select": "id,due_date"})
    for r in rows:
        await db.update("reminders", {"id": f"eq.{r['id']}", "user_id": f"eq.{db.user_id}"}, {"due_at": dates.due_at(d(r["due_date"]), tz)})
