from fastapi import APIRouter

from app.agents import claim_agent, search_agent
from app.config import get_settings
from app.dependencies import CurrentUser
from app.schemas.api import ClaimIn, SearchIn
from app.services import ocr_service, purchase_service, reminder_service, search_service
from app.utils import rate_limit

router = APIRouter(prefix="/ai", tags=["ai"])


@router.get("/status")
async def status(u: CurrentUser):
    s = get_settings()
    return {"model_configured": s.llm_configured, "model": s.llm_model or None, "vision_model": s.llm_vision_model or None,
            "ocr_engines": ocr_service.available()}


@router.post("/search")
async def search(body: SearchIn, u: CurrentUser):
    rate_limit.check(u.id, "search", 30)
    await reminder_service.roll_subscriptions(u.db, u.today, u.timezone)
    criteria, engine, err = await search_agent.run(body.question, u.today, await search_service.merchants(u))
    result = await search_service.run(u, criteria)
    await u.db.insert("agent_runs", {"user_id": u.id, "agent_name": "purchase_search", "status": "fallback" if err else "succeeded",
                                     "input_summary": f"{len(body.question)} character question", "error_message": err,
                                     "output_data": {"criteria": criteria.model_dump(mode="json"), "matches": [p["id"] for p in result["purchases"]]}})
    return {**result, "engine": engine}


@router.post("/claim-draft")
async def claim(body: ClaimIn, u: CurrentUser):
    rate_limit.check(u.id, "claim", 10)
    p = await purchase_service.get(u, body.purchase_id)
    draft, facts, engine, err = await claim_agent.run(p, body.kind, body.issue, u.today)
    await u.db.insert("agent_runs", {"user_id": u.id, "purchase_id": p["id"], "agent_name": "claim_assistant",
                                     "status": "fallback" if err else "succeeded", "input_summary": f"{body.kind} draft",
                                     "error_message": err, "output_data": {"status": facts["status"]}})
    return {"subject": draft.subject, "body": draft.body, "facts": facts, "engine": engine, "documents": p["documents"]}
