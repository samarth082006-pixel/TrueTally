"""Agent contracts. Models fill these; the validators decide what survives."""
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class Loose(BaseModel):
    model_config = ConfigDict(extra="ignore")


class Extracted(Loose):
    value: Any = None
    confidence: float = 0
    evidence: str | None = None
    note: str | None = None

    @field_validator("confidence", mode="before")
    @classmethod
    def clamp(cls, v):
        try:
            v = float(v)
        except (TypeError, ValueError):
            return 0.0
        return min(1.0, max(0.0, v / 100 if v > 1 else v))

    @field_validator("evidence", "note", mode="before")
    @classmethod
    def text(cls, v):
        return None if v is None else str(v)[:400]

    @field_validator("value", mode="before")
    @classmethod
    def blank(cls, v):
        if isinstance(v, str):
            v = v.strip()
            return None if v.lower() in ("", "null", "none", "n/a", "unknown", "not found") else v[:400]
        return v if isinstance(v, (int, float, bool)) or v is None else None


def wrap(v):
    """Small models sometimes return a bare value where an object is asked for."""
    if isinstance(v, (dict, Extracted)):
        return v
    return {} if v is None else {"value": v}


def _x():
    return Field(default_factory=Extracted)


class PurchaseExtraction(Loose):
    merchant: Extracted = _x()
    product_name: Extracted = _x()
    category: Extracted = _x()
    purchase_date: Extracted = _x()
    total_amount: Extracted = _x()
    subtotal: Extracted = _x()
    tax: Extracted = _x()
    discount: Extracted = _x()
    currency: Extracted = _x()
    invoice_number: Extracted = _x()

    @field_validator("*", mode="before")
    @classmethod
    def _w(cls, v):
        return wrap(v)


POLICY_FIELDS = ("warranty_months", "warranty_end", "warranty_provider", "coverage", "exclusions", "return_window_days",
                 "replacement_window_days", "return_deadline", "replacement_deadline", "conditions",
                 "maintenance_interval_months")


class PolicyExtraction(Loose):
    warranty_months: Extracted = _x()
    warranty_end: Extracted = _x()
    warranty_provider: Extracted = _x()
    coverage: Extracted = _x()
    exclusions: Extracted = _x()
    return_window_days: Extracted = _x()
    replacement_window_days: Extracted = _x()
    return_deadline: Extracted = _x()
    replacement_deadline: Extracted = _x()
    conditions: Extracted = _x()
    maintenance_interval_months: Extracted = _x()
    ambiguities: list[str] = Field(default_factory=list)

    @field_validator("ambiguities", mode="before")
    @classmethod
    def strings(cls, v):
        return [str(x)[:300] for x in v][:6] if isinstance(v, list) else []

    @field_validator(*POLICY_FIELDS, mode="before")
    @classmethod
    def _w(cls, v):
        return wrap(v)


class Suggestion(Loose):
    reminder_type: Literal["return_deadline", "replacement_deadline", "warranty_expiry", "maintenance"]
    priority: Literal["critical", "upcoming", "normal"] = "normal"
    reason: str = Field(max_length=400)


class ActionPlan(Loose):
    suggestions: list[Suggestion] = Field(default_factory=list, max_length=12)


class DateFilter(Loose):
    preset: Literal["today", "yesterday", "tomorrow", "last_week", "this_week", "next_week", "last_month", "this_month",
                    "next_month", "last_year", "this_year", "next_year", "last_n_days", "next_n_days", "year", "month"]
    n: int | None = Field(default=None, ge=1, le=36500)
    year: int | None = Field(default=None, ge=1990, le=2100)
    month: int | None = Field(default=None, ge=1, le=12)


class SearchCriteria(Loose):
    intent: Literal["find_purchases", "find_document", "spend_total", "count", "warranties", "returns",
                    "subscriptions", "reminders", "unsupported"] = "find_purchases"
    terms: list[str] = Field(default_factory=list, max_length=6)
    category: str | None = None
    merchant: str | None = None
    date: DateFilter | None = None
    price_min: float | None = Field(default=None, ge=0)
    price_max: float | None = Field(default=None, ge=0)
    state: Literal["expiring", "active", "expired", "any"] = "any"
    sort: Literal["newest", "oldest", "price_high", "price_low"] = "newest"
    limit: int = Field(default=20, ge=1, le=50)

    @model_validator(mode="before")
    @classmethod
    def unspecified(cls, v):
        """Models write null or "" for "not specified", which means the default. A filter without a preset is no filter."""
        if not isinstance(v, dict):
            return v
        v = {k: x for k, x in v.items() if x is not None and x != ""}
        when = v.get("date")
        if isinstance(when, dict):
            when = {k: x for k, x in when.items() if x not in (None, "", 0)}
            v["date"] = when if "preset" in when else None
        return v


class ClaimDraft(Loose):
    subject: str = Field(min_length=3, max_length=200)
    body: str = Field(min_length=40, max_length=5000)
