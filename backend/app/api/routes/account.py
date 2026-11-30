from fastapi import APIRouter

from app.config import get_settings
from app.dependencies import CurrentUser
from app.schemas.api import DeleteAccountIn, ProfilePatch
from app.services import demo_service, reminder_service, storage_service
from app.services.supabase import send
from app.utils import rate_limit
from app.utils.errors import ApiError

router = APIRouter(tags=["account"])


@router.get("/profile")
async def profile(u: CurrentUser):
    return {"email": u.email, "display_name": u.display_name, "timezone": u.timezone, "currency": u.currency}


@router.patch("/profile")
async def patch_profile(body: ProfilePatch, u: CurrentUser):
    values = body.model_dump(exclude_unset=True)
    if values:
        row = (await u.db.update("profiles", {"user_id": f"eq.{u.id}"}, values))[0]
        if row["timezone"] != u.timezone:
            await reminder_service.retime(u.db, row["timezone"])
        u.display_name, u.timezone, u.currency = row["display_name"], row["timezone"], row["currency"]
    return await profile(u)


@router.post("/demo", status_code=201)
async def add_demo(u: CurrentUser):
    rate_limit.check(u.id, "demo", 5)
    return await demo_service.seed(u)


@router.delete("/demo", status_code=204)
async def remove_demo(u: CurrentUser):
    await demo_service.clear(u)


@router.delete("/account", status_code=204)
async def delete_account(body: DeleteAccountIn, u: CurrentUser):
    """The only use of the service-role key, and only for the id in the verified token."""
    if body.confirm.strip().lower() != (u.email or "DELETE").lower():
        raise ApiError(422, "confirmation_mismatch", "That isn't the email of the account you're logged in to. Nothing was deleted.")
    key = get_settings().supabase_service_role_key
    if not key:
        raise ApiError(503, "not_configured", "Account deletion isn't configured on this server.")
    admin = {"path": f"/auth/v1/admin/users/{u.id}", "token": key, "headers": {"apikey": key}}
    # Prove the key works before anything is deleted; a bad key must not cost the user their files.
    check = await send("GET", **admin)
    if check.status_code in (401, 403):
        raise ApiError(503, "not_configured", "Account deletion isn't configured correctly on this server. Nothing was deleted.")
    if check.status_code >= 400:
        raise ApiError(502, "auth_error", "Your account couldn't be deleted. Nothing was deleted. Try again.")
    docs = await u.db.select("documents", {"user_id": f"eq.{u.id}", "select": "file_path", "limit": 10000})
    for i in range(0, len(docs), 100):
        await storage_service.remove(u.db, [x["file_path"] for x in docs[i:i + 100]])
    r = await send("DELETE", **admin)
    if r.status_code >= 400:
        raise ApiError(502, "auth_error", "Your account couldn't be deleted. Try again.")
