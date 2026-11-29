from dataclasses import dataclass
from typing import Annotated

import jwt
from fastapi import Depends, Request
from starlette.concurrency import run_in_threadpool

from app.config import get_settings
from app.services.supabase import Db
from app.utils.dates import today
from app.utils.errors import ApiError

_jwks: jwt.PyJWKClient | None = None


def decode_token(token: str) -> dict:
    """Verify signature, expiry, audience and issuer. Identity comes only from here."""
    global _jwks
    s = get_settings()
    alg = jwt.get_unverified_header(token).get("alg")
    if alg == "HS256" and s.supabase_jwt_secret:
        key = s.supabase_jwt_secret
    elif alg in ("ES256", "RS256", "EdDSA"):
        if _jwks is None:
            _jwks = jwt.PyJWKClient(f"{s.supabase_url.rstrip('/')}/auth/v1/.well-known/jwks.json", cache_keys=True)
        key = _jwks.get_signing_key_from_jwt(token).key
    else:
        raise jwt.InvalidTokenError("unsupported algorithm")
    return jwt.decode(token, key, algorithms=[alg], audience="authenticated",
                      issuer=f"{s.supabase_url.rstrip('/')}/auth/v1",
                      options={"require": ["exp", "sub"]}, leeway=10)


@dataclass
class User:
    id: str
    email: str | None
    token: str
    db: Db
    timezone: str = "Asia/Kolkata"
    currency: str = "INR"
    display_name: str | None = None

    @property
    def today(self):
        return today(self.timezone)


async def current_user(request: Request) -> User:
    scheme, _, token = request.headers.get("authorization", "").partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise ApiError(401, "unauthorized", "Log in to continue.")
    try:
        claims = await run_in_threadpool(decode_token, token)
    except jwt.PyJWKClientConnectionError:
        raise ApiError(503, "auth_unavailable", "Can't verify your session right now. Try again shortly.")
    except jwt.PyJWTError:
        raise ApiError(401, "unauthorized", "Your session has expired. Log in again.")
    if claims.get("role") != "authenticated":
        raise ApiError(401, "unauthorized", "Log in to continue.")
    db = Db(token, claims["sub"])
    profile = await db.one("profiles", {"user_id": f"eq.{db.user_id}"})
    if profile is None:
        profile = (await db.upsert("profiles", {"user_id": db.user_id}, "user_id"))[0]
    return User(db.user_id, claims.get("email"), token, db, profile["timezone"], profile["currency"], profile["display_name"])


CurrentUser = Annotated[User, Depends(current_user)]
