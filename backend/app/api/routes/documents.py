import re
from datetime import UTC, datetime, timedelta
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import APIRouter, BackgroundTasks, File, Form, UploadFile
from starlette.concurrency import run_in_threadpool

from app.agents import orchestrator
from app.config import get_settings
from app.dependencies import CurrentUser, User
from app.services import pdf_service, storage_service
from app.utils import rate_limit
from app.utils.errors import ApiError, not_found

router = APIRouter(prefix="/documents", tags=["documents"])
BUSY = ("reading", "extracting", "checking_policies", "planning")
STALE = timedelta(minutes=10)
TYPES = ("receipt", "invoice", "order_confirmation", "warranty", "other")


def stale(doc: dict) -> bool:
    if doc["processing_status"] not in BUSY:
        return False
    started = doc.get("processing_started_at")
    return not started or datetime.now(UTC) - datetime.fromisoformat(started) > STALE


async def load(u: User, document_id) -> dict:
    doc = await u.db.one("documents", {"id": f"eq.{document_id}", "user_id": f"eq.{u.id}"})
    if not doc:
        raise not_found("Document")
    return doc


def present(doc: dict) -> dict:
    out = {k: v for k, v in doc.items() if k not in ("file_path", "user_id", "processing_started_at")}
    if stale(doc):
        out["processing_status"], out["error_message"] = "failed", "Reading this document took too long. Try again."
    return out


@router.get("")
async def pending(u: CurrentUser):
    """Uploads not yet confirmed, so an interrupted review can be picked up."""
    rows = await u.db.select("documents", {"user_id": f"eq.{u.id}", "purchase_id": "is.null", "order": "created_at.desc", "limit": 20,
                                           "select": "id,file_name,mime_type,processing_status,processing_started_at,error_message,created_at"})
    return {"items": [present(r) for r in rows]}


@router.post("/upload", status_code=201)
async def upload(u: CurrentUser, file: Annotated[UploadFile, File()], document_type: Annotated[str, Form()] = "receipt",
                 purchase_id: Annotated[UUID | None, Form()] = None):
    rate_limit.check(u.id, "upload", 20)
    data = await file.read(get_settings().max_upload_mb * 1024 * 1024 + 1)
    mime = await run_in_threadpool(pdf_service.validate_upload, data, file.content_type)
    if document_type not in TYPES:
        raise ApiError(422, "validation_error", "document_type isn't recognised.")
    if purchase_id and not await u.db.one("purchases", {"id": f"eq.{purchase_id}", "user_id": f"eq.{u.id}", "select": "id"}):
        raise not_found("Purchase")
    doc_id, ext = str(uuid4()), pdf_service.EXTENSIONS[mime]
    path = f"{u.id}/{doc_id}.{ext}"
    name = re.sub(r"[^\w .()\-]+", "_", (file.filename or "document").replace("\\", "/").split("/")[-1])[-200:] or f"document.{ext}"
    await storage_service.upload(u.db, path, data, mime)
    try:
        doc = await u.db.insert("documents", {
            "id": doc_id, "user_id": u.id, "purchase_id": str(purchase_id) if purchase_id else None, "file_name": name, "file_path": path,
            "mime_type": mime, "size_bytes": len(data), "document_type": document_type,
            "processing_status": "confirmed" if purchase_id else "uploaded"})
    except ApiError:
        await storage_service.remove(u.db, [path])
        raise
    if purchase_id:
        await u.db.insert("purchase_events", {"purchase_id": str(purchase_id), "event_type": "document_added", "description": f"Added {name}"})
    return present(doc)


@router.post("/{document_id}/analyze", status_code=202)
async def analyze(document_id: UUID, u: CurrentUser, jobs: BackgroundTasks):
    rate_limit.check(u.id, "analyze", 10)
    doc = await load(u, document_id)
    if doc["purchase_id"]:
        raise ApiError(409, "conflict", "This document is already saved to a purchase.")
    if doc["processing_status"] in BUSY and not stale(doc):
        return present(doc)
    doc = (await u.db.update("documents", {"id": f"eq.{document_id}", "user_id": f"eq.{u.id}"}, {
        "processing_status": "reading", "error_message": None, "draft": None, "processing_started_at": orchestrator.now()}))[0]
    if get_settings().vercel:
        await orchestrator.analyze(u, doc)
        return present(await load(u, document_id))
    jobs.add_task(orchestrator.analyze, u, doc)
    return present(doc)


@router.get("/{document_id}")
async def get(document_id: UUID, u: CurrentUser):
    return present(await load(u, document_id))


@router.get("/{document_id}/status")
async def status(document_id: UUID, u: CurrentUser):
    doc = present(await load(u, document_id))
    return {"id": doc["id"], "status": doc["processing_status"], "error": doc["error_message"], "purchase_id": doc["purchase_id"]}


@router.get("/{document_id}/url")
async def url(document_id: UUID, u: CurrentUser, download: bool = False):
    doc = await load(u, document_id)
    return {"url": await storage_service.signed_url(u.db, doc["file_path"], doc["file_name"] if download else None), "mime_type": doc["mime_type"]}


@router.delete("/{document_id}", status_code=204)
async def delete(document_id: UUID, u: CurrentUser):
    doc = await load(u, document_id)
    await u.db.delete("documents", {"id": f"eq.{document_id}", "user_id": f"eq.{u.id}"})
    await storage_service.remove(u.db, [doc["file_path"]])
