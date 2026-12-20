"""Request DTOs validated with Pydantic (bodies forbid unknown fields; queries ignore them)."""

from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .domain.catalog import ClaimType, ExpenseCategory, RunStatus
from .domain.statuses import FailureReason, ParcelStatus, ReturnReason, StopOutcome

PHONE_PATTERN = r"^\+?[0-9][0-9 .-]{7,19}$"


class BodyModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class QueryModel(BaseModel):
    model_config = ConfigDict(extra="ignore", populate_by_name=True, str_strip_whitespace=True)


# --- auth -----------------------------------------------------------------------------------


class LoginIn(BodyModel):
    email: str = Field(min_length=3, max_length=254, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    password: str = Field(min_length=1, max_length=200)


class DemoLoginIn(BodyModel):
    email: str = Field(min_length=3, max_length=254, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


# --- shared queries -------------------------------------------------------------------------


class PeriodQuery(QueryModel):
    date_from: date | None = Field(default=None, alias="from")
    date_to: date | None = Field(default=None, alias="to")
    agency_id: int | None = Field(default=None, ge=1)


class PageQuery(QueryModel):
    page: int = Field(default=1, ge=1, le=10_000)
    page_size: int = Field(default=25, ge=1, le=100)


# --- parcels --------------------------------------------------------------------------------


class ParcelQuery(PeriodQuery, PageQuery):
    status: str | None = Field(default=None, max_length=200, description="Comma-separated statuses")
    sector_id: int | None = Field(default=None, ge=1)
    seller_id: int | None = Field(default=None, ge=1)
    courier_id: int | None = Field(default=None, ge=1)
    category: str | None = Field(default=None, max_length=20)
    q: str | None = Field(default=None, max_length=60)
    sort: Literal["received_at", "updated_at", "cod_amount", "status", "tracking_code", "attempts"] = "received_at"
    order: Literal["asc", "desc"] = "desc"


class ParcelCreateIn(BodyModel):
    seller_id: int = Field(ge=1)
    sector_id: int = Field(ge=1)
    category_code: str = Field(min_length=2, max_length=20)
    recipient_name: str = Field(min_length=2, max_length=80)
    recipient_phone: str = Field(pattern=PHONE_PATTERN)
    recipient_address: str = Field(min_length=5, max_length=200)
    cod_amount_cents: int = Field(ge=0, le=10_000_000)


class TransitionIn(BodyModel):
    to_status: ParcelStatus
    return_reason: ReturnReason | None = None
    note: str | None = Field(default=None, max_length=300)


class ReceiveBatchIn(BodyModel):
    tracking_codes: list[str] = Field(min_length=1, max_length=500)


# --- runs -----------------------------------------------------------------------------------


class RunQuery(QueryModel):
    run_date: date | None = Field(default=None, alias="date")
    agency_id: int | None = Field(default=None, ge=1)
    courier_id: int | None = Field(default=None, ge=1)
    status: RunStatus | None = None


class PlanningQuery(QueryModel):
    run_date: date | None = Field(default=None, alias="date")
    agency_id: int | None = Field(default=None, ge=1)


class RunCreateIn(BodyModel):
    courier_id: int = Field(ge=1)
    run_date: date
    parcel_ids: list[int] = Field(min_length=1, max_length=200)


class StopOutcomeIn(BodyModel):
    parcel_id: int = Field(ge=1)
    outcome: StopOutcome
    failure_reason: FailureReason | None = None

    @model_validator(mode="after")
    def _reason_matches_outcome(self) -> StopOutcomeIn:
        if self.outcome == StopOutcome.FAILED and self.failure_reason is None:
            raise ValueError("failure_reason is required when outcome is FAILED")
        if self.outcome != StopOutcome.FAILED and self.failure_reason is not None:
            raise ValueError("failure_reason is only allowed when outcome is FAILED")
        return self


class RunCloseIn(BodyModel):
    declared_cash_cents: int = Field(ge=0, le=100_000_000)
    stops: list[StopOutcomeIn] = Field(min_length=1, max_length=200)


# --- claims ---------------------------------------------------------------------------------


class ClaimQuery(PageQuery):
    agency_id: int | None = Field(default=None, ge=1)
    status: Literal["OPEN", "IN_PROGRESS", "RESOLVED", "REJECTED"] | None = None
    type: ClaimType | None = None
    overdue: bool | None = None


class ClaimCreateIn(BodyModel):
    tracking_code: str = Field(min_length=6, max_length=20)
    type: ClaimType
    description: str = Field(min_length=10, max_length=1000)


class ClaimTransitionIn(BodyModel):
    to_status: Literal["IN_PROGRESS", "RESOLVED", "REJECTED"]
    resolution: str | None = Field(default=None, max_length=1000)


# --- expenses -------------------------------------------------------------------------------


class ExpenseQuery(PeriodQuery, PageQuery):
    category: ExpenseCategory | None = None


class ExpenseCreateIn(BodyModel):
    agency_id: int = Field(ge=1)
    category: ExpenseCategory
    amount_cents: int = Field(ge=1, le=100_000_000)
    spent_on: date
    description: str = Field(min_length=3, max_length=200)


# --- analytics ------------------------------------------------------------------------------


class TimeseriesQuery(PeriodQuery):
    granularity: Literal["day", "month"] = "day"


class PerformanceQuery(PeriodQuery):
    dimension: Literal["courier", "seller", "agency", "sector", "category"] = "courier"
    min_volume: int = Field(default=0, ge=0, le=10_000)


class AttributionQuery(PeriodQuery):
    courier_id: int = Field(ge=1)


# --- privacy --------------------------------------------------------------------------------


class AnonymizeIn(BodyModel):
    recipient_phone: str = Field(pattern=PHONE_PATTERN)
