from decimal import Decimal
from uuid import UUID

from fastapi import APIRouter

from app.dependencies import CurrentUser
from app.schemas.api import SubscriptionIn, SubscriptionPatch
from app.services import reminder_service
from app.utils.errors import not_found

router = APIRouter(prefix="/subscriptions", tags=["subscriptions"])
PER_YEAR = {"weekly": 52, "monthly": 12, "quarterly": 4, "yearly": 1}


def recurring(rows: list[dict]) -> list[dict]:
    """Estimated spend per currency. Different currencies are never added together."""
    year: dict[str, Decimal] = {}
    for s in rows:
        if s["status"] == "active":
            year[s["currency"]] = year.get(s["currency"], Decimal(0)) + Decimal(str(s["amount"])) * PER_YEAR[s["billing_cycle"]]
    return [{"currency": c, "monthly": float(round(v / 12, 2)), "yearly": float(round(v, 2))} for c, v in sorted(year.items())]


def present(s: dict, today) -> dict:
    return {**s, "days_left": (reminder_service.d(s["next_renewal"]) - today).days}


@router.get("")
async def list_(u: CurrentUser):
    await reminder_service.roll_subscriptions(u.db, u.today, u.timezone)
    rows = await u.db.select("subscriptions", {"user_id": f"eq.{u.id}", "order": "status.asc,next_renewal.asc"})
    return {"items": [present(s, u.today) for s in rows], "recurring": recurring(rows)}


@router.post("", status_code=201)
async def create(body: SubscriptionIn, u: CurrentUser):
    data = body.model_dump(mode="json")
    row = await u.db.insert("subscriptions", {**data, "user_id": u.id, "billing_anchor": data["next_renewal"]})
    await reminder_service.sync_subscription(u.db, row, u.timezone)
    return present(row, u.today)


@router.patch("/{subscription_id}")
async def patch(subscription_id: UUID, body: SubscriptionPatch, u: CurrentUser):
    where = {"id": f"eq.{subscription_id}", "user_id": f"eq.{u.id}"}
    cur = await u.db.one("subscriptions", where)
    if not cur:
        raise not_found("Subscription")
    values = body.model_dump(mode="json", exclude_unset=True)
    if values.get("next_renewal", cur["next_renewal"]) != cur["next_renewal"]:
        values["billing_anchor"] = values["next_renewal"]
    row = (await u.db.update("subscriptions", where, values))[0] if values else cur
    await reminder_service.sync_subscription(u.db, row, u.timezone)
    return present(row, u.today)


@router.delete("/{subscription_id}", status_code=204)
async def delete(subscription_id: UUID, u: CurrentUser):
    if not await u.db.delete("subscriptions", {"id": f"eq.{subscription_id}", "user_id": f"eq.{u.id}"}):
        raise not_found("Subscription")
