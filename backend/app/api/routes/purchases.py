from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Query

from app.dependencies import CurrentUser
from app.schemas.api import PurchaseIn, PurchasePatch
from app.services import purchase_service

router = APIRouter(prefix="/purchases", tags=["purchases"])


@router.get("")
async def list_(u: CurrentUser, q: Annotated[str | None, Query(max_length=120)] = None,
                category: Annotated[str | None, Query(max_length=60)] = None, merchant: Annotated[str | None, Query(max_length=200)] = None,
                status: Literal["active", "archived", "returned", "all"] = "active",
                sort: Literal["date_desc", "date_asc", "price_desc", "price_asc"] = "date_desc",
                page: Annotated[int, Query(ge=1, le=10000)] = 1, page_size: Annotated[int, Query(ge=1, le=100)] = 24):
    return await purchase_service.list_purchases(u, q=q, category=category, merchant=merchant, status=status, sort=sort, page=page, page_size=page_size)


@router.get("/facets")
async def facets(u: CurrentUser):
    return await purchase_service.facets(u)


@router.post("", status_code=201)
async def create(body: PurchaseIn, u: CurrentUser):
    return await purchase_service.create(u, body)


@router.get("/{purchase_id}")
async def get(purchase_id: UUID, u: CurrentUser):
    return await purchase_service.detail(u, purchase_id)


@router.patch("/{purchase_id}")
async def patch(purchase_id: UUID, body: PurchasePatch, u: CurrentUser):
    return await purchase_service.update(u, purchase_id, body)


@router.delete("/{purchase_id}", status_code=204)
async def delete(purchase_id: UUID, u: CurrentUser):
    await purchase_service.delete(u, purchase_id)
