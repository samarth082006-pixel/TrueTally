"""Action Planning Agent: suggests reminder types for dates the backend already computed."""
import json
import re

from app.agents import llm, prompts
from app.schemas.agents import ActionPlan, Suggestion

REASONS = {
    "return_deadline": "After this date the seller may no longer accept a return.",
    "replacement_deadline": "After this date the seller may no longer replace the item.",
    "warranty_expiry": "Report any fault before cover ends.",
    "maintenance": "The document states a service interval.",
}


def priority(days_left: int) -> str:
    return "critical" if days_left <= 7 else "upcoming" if days_left <= 30 else "normal"


def defaults(days_left: dict[str, int]) -> list[Suggestion]:
    return [Suggestion(reminder_type=t, priority=priority(d), reason=REASONS[t]) for t, d in days_left.items()]  # type: ignore[arg-type]


def validate(plan: ActionPlan, days_left: dict[str, int]) -> list[Suggestion]:
    """Drop unsupported types and duplicates; recompute priority; strip invented figures."""
    out: dict[str, Suggestion] = {}
    for s in plan.suggestions:
        if s.reminder_type in days_left and s.reminder_type not in out:
            reason = REASONS[s.reminder_type] if re.search(r"\d", s.reason) or len(s.reason) < 8 else s.reason
            out[s.reminder_type] = Suggestion(reminder_type=s.reminder_type, priority=priority(days_left[s.reminder_type]), reason=reason)  # type: ignore[arg-type]
    for s in defaults(days_left):
        out.setdefault(s.reminder_type, s)
    return list(out.values())


async def run(product: str | None, days_left: dict[str, int]) -> tuple[list[Suggestion], str, str | None]:
    days_left = {t: d for t, d in days_left.items() if d >= 0}
    if not days_left:
        return [], "rules", None
    try:
        facts = {"product": product, "AVAILABLE": [{"reminder_type": t, "days_left": d} for t, d in days_left.items()]}
        plan = await llm.complete(prompts.ACTION, json.dumps(facts), ActionPlan, max_tokens=600)
        return validate(plan, days_left), "model", None
    except llm.LLMUnavailable as e:
        return defaults(days_left), "rules", str(e)
