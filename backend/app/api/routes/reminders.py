from typing import Literal
from uuid import UUID

from fastapi import APIRouter

from app.dependencies import CurrentUser
from app.schemas.api import ReminderIn, ReminderPatch
from app.services import reminder_service
from app.utils import dates
from app.utils.errors import ApiError, not_found

router = APIRouter(prefix="/reminders", tags=["reminders"])


@router.get("")
async def list_(u: CurrentUser, status: Literal["pending", "completed", "dismissed"] | None = None):
    await reminder_service.roll_subscriptions(u.db, u.today, u.timezone)
    await reminder_service.roll_maintenance(u.db, u.today, u.timezone)
    items = await reminder_service.list_reminders(u.db, u.today, status)
    return {"items": items, "today": u.today.isoformat(), "timezone": u.timezone}


@router.post("", status_code=201)
async def create(body: ReminderIn, u: CurrentUser):
    if body.purchase_id and not await u.db.one("purchases", {"id": f"eq.{body.purchase_id}", "user_id": f"eq.{u.id}", "select": "id"}):
        raise not_found("Purchase")
    row = await u.db.insert("reminders", {**body.model_dump(mode="json"), "user_id": u.id, "source": "user",
                                          "due_at": dates.due_at(body.due_date, u.timezone)})
    return reminder_service.present(row, u.today)


@router.patch("/{reminder_id}")
async def patch(reminder_id: UUID, body: ReminderPatch, u: CurrentUser):
    where = {"id": f"eq.{reminder_id}", "user_id": f"eq.{u.id}"}
    cur = await u.db.one("reminders", where)
    if not cur:
        raise not_found("Reminder")
    values = {k: v for k, v in body.model_dump(mode="json", exclude_unset=True).items() if v is not None or k == "description"}
    if cur["source"] == "system" and set(values) - {"status"}:
        raise ApiError(422, "derived_reminder", "This date comes from the purchase or subscription. Edit it there.")
    if "due_date" in values:
        values["due_at"] = dates.due_at(body.due_date, u.timezone)
    if not values:
        return reminder_service.present(cur, u.today)
    row = (await u.db.update("reminders", where, values))[0]
    if cur["purchase_id"] and values.get("status") in ("completed", "dismissed") and values["status"] != cur["status"]:
        await u.db.insert("purchase_events", {"purchase_id": cur["purchase_id"], "event_type": f"reminder_{values['status']}",
                                              "description": f"{values['status'].capitalize()}: {cur['title']}"})
    return reminder_service.present(row, u.today)
