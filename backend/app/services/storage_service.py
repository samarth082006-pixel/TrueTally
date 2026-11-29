from urllib.parse import quote

from app.config import get_settings
from app.services.supabase import Db, send
from app.utils.errors import ApiError


def _obj(path: str) -> str:
    return f"{get_settings().supabase_bucket}/{quote(path)}"


async def upload(db: Db, path: str, data: bytes, mime: str) -> None:
    r = await send("POST", f"/storage/v1/object/{_obj(path)}", db.token, content=data,
                   headers={"Content-Type": mime, "x-upsert": "false"})
    if r.status_code >= 400:
        raise ApiError(502, "storage_error", "The file couldn't be stored. Try uploading again.")


async def download(db: Db, path: str) -> bytes:
    r = await send("GET", f"/storage/v1/object/authenticated/{_obj(path)}", db.token)
    if r.status_code >= 400:
        raise ApiError(404, "file_missing", "The original file couldn't be found in storage.")
    return r.content


async def signed_url(db: Db, path: str, download_name: str | None = None, seconds: int = 300) -> str:
    r = await send("POST", f"/storage/v1/object/sign/{_obj(path)}", db.token, json={"expiresIn": seconds})
    if r.status_code >= 400:
        raise ApiError(404, "file_missing", "The original file couldn't be found in storage.")
    url = f"{get_settings().supabase_url.rstrip('/')}/storage/v1{r.json()['signedURL']}"
    return url + (f"&download={quote(download_name)}" if download_name else "")


async def remove(db: Db, paths: list[str]) -> None:
    if not paths:
        return
    r = await send("DELETE", f"/storage/v1/object/{get_settings().supabase_bucket}", db.token, json={"prefixes": paths})
    if r.status_code >= 400:
        raise ApiError(502, "storage_error", "The stored file couldn't be deleted. Try again.")
