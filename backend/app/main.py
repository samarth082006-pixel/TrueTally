import logging
from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.agents import llm
from app.api.routes import account, ai, dashboard, documents, purchases, reminders, subscriptions
from app.config import get_settings
from app.services import supabase
from app.utils import errors

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s %(message)s")
logging.getLogger("httpx").setLevel(logging.WARNING)  # request URLs carry search terms


@asynccontextmanager
async def lifespan(_: FastAPI):
    yield
    await supabase.close()


settings = get_settings()
DOCS = None if settings.environment == "production" else "/docs"
app = FastAPI(title="TrueTally API", version="1.0.0", lifespan=lifespan, docs_url=DOCS, redoc_url=None,
              openapi_url="/openapi.json" if DOCS else None)
errors.install(app)


if settings.vercel:
    @app.middleware("http")
    async def deployment_identity(request: Request, call_next):
        token = llm.vercel_oidc.set(request.headers.get("x-vercel-oidc-token", ""))
        try:
            return await call_next(request)
        finally:
            llm.vercel_oidc.reset(token)


app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_methods=["GET", "POST", "PATCH", "DELETE"],
                   allow_headers=["Authorization", "Content-Type"], max_age=600)

api = APIRouter(prefix="/api/v1")
for module in (documents, purchases, reminders, subscriptions, ai, dashboard, account):
    api.include_router(module.router)


@api.get("/health", tags=["system"])
async def health():
    return {"status": "ok", "environment": settings.environment, "model_configured": settings.llm_configured}


app.include_router(api)
app.add_api_route("/health", health, include_in_schema=False)
