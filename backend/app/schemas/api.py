"""Request bodies. None of them has a user_id: identity comes from the token."""
from datetime import date
from decimal import Decimal
from typing import Annotated, Literal, get_args
from uuid import UUID
from zoneinfo import available_timezones

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator, model_validator

Category = Literal["Electronics", "Appliances", "Home & Furniture", "Fashion", "Beauty & Health", "Sports & Outdoors",
                   "Books & Stationery", "Groceries", "Toys & Baby", "Automotive", "Other"]
CATEGORIES: tuple[str, ...] = get_args(Category)
Currency = Annotated[str, StringConstraints(pattern=r"^[A-Z]{3}$")]
Money = Annotated[Decimal, Field(ge=0, max_digits=13, decimal_places=2)]
Day = Annotated[date, Field(ge=date(1950, 1, 1), le=date(2150, 12, 31))]
Months = Annotated[int, Field(ge=1, le=1200)]


def text(n: int, min_length: int = 0):
    return Annotated[str, StringConstraints(strip_whitespace=True, min_length=min_length, max_length=n)]


class Body(BaseModel):
    model_config = ConfigDict(extra="forbid")


class WarrantyIn(Body):
    provider: text(200) | None = None
    start_date: Day | None = None
    end_date: Day | None = None
    duration_months: Months | None = None
    coverage_details: text(5000) | None = None

    @model_validator(mode="after")
    def ordered(self):
        if self.start_date and self.end_date and self.end_date < self.start_date:
            raise ValueError("Warranty can't end before it starts")
        return self


class ReturnPolicyIn(Body):
    return_deadline: Day | None = None
    replacement_deadline: Day | None = None
    # With no deadline given, the backend works it out from the purchase date.
    return_window_days: Annotated[int, Field(ge=1, le=730)] | None = None
    replacement_window_days: Annotated[int, Field(ge=1, le=730)] | None = None
    policy_text: text(5000) | None = None
    policy_source: text(200) | None = None


class PurchaseIn(Body):
    product_name: text(300, 1)
    category: Category = "Other"
    merchant: text(200) | None = None
    purchase_price: Money | None = None
    currency: Currency = "INR"
    purchase_date: Day | None = None
    invoice_number: text(120) | None = None
    warranty: WarrantyIn | None = None
    return_policy: ReturnPolicyIn | None = None
    maintenance_interval_months: Annotated[int, Field(ge=1, le=120)] | None = None
    notes: text(2000) | None = None
    document_id: UUID | None = None
    skip_reminders: list[str] = Field(default_factory=list, max_length=10)


class PurchasePatch(Body):
    product_name: text(300, 1) | None = None
    category: Category | None = None
    merchant: text(200) | None = None
    purchase_price: Money | None = None
    currency: Currency | None = None
    purchase_date: Day | None = None
    invoice_number: text(120) | None = None
    status: Literal["active", "archived", "returned"] | None = None
    warranty: WarrantyIn | None = None
    return_policy: ReturnPolicyIn | None = None
    maintenance_interval_months: Annotated[int, Field(ge=1, le=120)] | None = None
    notes: text(2000) | None = None
    skip_reminders: list[str] = Field(default_factory=list, max_length=10)

    @field_validator("product_name", "category", "currency", "status")
    @classmethod
    def not_null(cls, v):
        if v is None:
            raise ValueError("can't be empty")
        return v


class ReminderIn(Body):
    title: text(300, 1)
    description: text(2000) | None = None
    reminder_type: Literal["maintenance", "custom"] = "custom"
    due_date: Day
    purchase_id: UUID | None = None


class ReminderPatch(Body):
    status: Literal["pending", "completed", "dismissed"] | None = None
    title: text(300, 1) | None = None
    description: text(2000) | None = None
    due_date: Day | None = None


class SubscriptionIn(Body):
    service_name: text(160, 1)
    amount: Money
    currency: Currency = "INR"
    billing_cycle: Literal["weekly", "monthly", "quarterly", "yearly"] = "monthly"
    next_renewal: Day
    auto_renewal: bool = True
    status: Literal["active", "cancelled"] = "active"


class SubscriptionPatch(Body):
    service_name: text(160, 1) | None = None
    amount: Money | None = None
    currency: Currency | None = None
    billing_cycle: Literal["weekly", "monthly", "quarterly", "yearly"] | None = None
    next_renewal: Day | None = None
    auto_renewal: bool | None = None
    status: Literal["active", "cancelled"] | None = None

    @model_validator(mode="after")
    def no_nulls(self):
        if any(getattr(self, f) is None for f in self.model_fields_set):
            raise ValueError("Fields can't be empty")
        return self


class ProfilePatch(Body):
    display_name: text(120) | None = None
    timezone: str | None = None
    currency: Currency | None = None

    @field_validator("timezone")
    @classmethod
    def known(cls, v):
        if v not in available_timezones():
            raise ValueError("Unknown timezone")
        return v

    @field_validator("currency")
    @classmethod
    def present(cls, v):
        if v is None:
            raise ValueError("can't be empty")
        return v


class SearchIn(Body):
    question: text(500, 2)


class ClaimIn(Body):
    purchase_id: UUID
    issue: text(2000, 5)
    kind: Literal["warranty", "return", "replacement", "support"] = "warranty"


class DeleteAccountIn(Body):
    confirm: str = Field(min_length=1, max_length=320)  # the account's own email
