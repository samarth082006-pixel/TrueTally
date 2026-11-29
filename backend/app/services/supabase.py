"""Thin Supabase client. Every user request carries that user's JWT, so Postgres RLS
applies on top of the explicit ownership filters in the services."""
from typing import Any

import httpx

from app.config import get_settings
from app.utils.errors import ApiError

_client: httpx.AsyncClient | None = None


def client() -> httpx.AsyncClient:
    global _client
    if _client is None or _client.is_closed:
        _client = httpx.AsyncClient(timeout=30)
    return _client


async def close() -> None:
    global _client
    if _client and not _client.is_closed:
        await _client.aclose()
    _client = None


async def send(method: str, path: str, token: str, **kw) -> httpx.Response:
    s = get_settings()
    headers = {"apikey": s.api_key, "Authorization": f"Bearer {token}", **kw.pop("headers", {})}
    try:
        return await client().request(method, s.supabase_url.rstrip("/") + path, headers=headers, **kw)
    except httpx.HTTPError:
        raise ApiError(503, "database_unavailable", "Can't reach the database right now. Try again shortly.")


def _raise(r: httpx.Response) -> None:
    if r.status_code < 400:
        return
    try:
        code = r.json().get("code") or ""
    except Exception:
        code = ""
    if r.status_code == 401:
        raise ApiError(401, "unauthorized", "Your session has expired. Log in again.")
    if code == "42501" or r.status_code == 403:
        raise ApiError(403, "forbidden", "You don't have access to that.")
    if code == "P0002":
        raise ApiError(409, "conflict", "That record no longer exists or was already saved.")
    if code == "23505":
        raise ApiError(409, "conflict", "That already exists.")
    if code.startswith(("22", "23")):
        raise ApiError(422, "invalid_value", "One of the values isn't valid.")
    raise ApiError(502, "database_error", "The database rejected the request.")


class Db:
    def __init__(self, token: str, user_id: str):
        self.token, self.user_id = token, user_id

    async def select(self, table: str, params=None, count: bool = False):
        r = await send("GET", f"/rest/v1/{table}", self.token, params=params or {},
                       headers={"Prefer": "count=exact"} if count else {})
        if count and r.status_code == 416:  # page past the end
            return [], int(r.headers.get("content-range", "*/0").split("/")[-1])
        _raise(r)
        if count:
            return r.json(), int(r.headers.get("content-range", "*/0").split("/")[-1])
        return r.json()

    async def one(self, table: str, params: dict[str, Any]):
        rows = await self.select(table, {**params, "limit": 1})
        return rows[0] if rows else None

    async def insert(self, table: str, row: dict):
        r = await send("POST", f"/rest/v1/{table}", self.token, json=row, headers={"Prefer": "return=representation"})
        _raise(r)
        return r.json()[0]

    async def upsert(self, table: str, row: dict | list, on_conflict: str):
        r = await send("POST", f"/rest/v1/{table}", self.token, json=row, params={"on_conflict": on_conflict},
                       headers={"Prefer": "resolution=merge-duplicates,return=representation"})
        _raise(r)
        return r.json()

    async def update(self, table: str, params: dict[str, Any], values: dict) -> list[dict]:
        r = await send("PATCH", f"/rest/v1/{table}", self.token, params=params, json=values,
                       headers={"Prefer": "return=representation"})
        _raise(r)
        return r.json()

    async def delete(self, table: str, params: dict[str, Any]) -> list[dict]:
        r = await send("DELETE", f"/rest/v1/{table}", self.token, params=params, headers={"Prefer": "return=representation"})
        _raise(r)
        return r.json()

    async def rpc(self, name: str, args: dict):
        r = await send("POST", f"/rest/v1/rpc/{name}", self.token, json=args)
        _raise(r)
        return r.json()
