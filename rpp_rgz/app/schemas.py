"""Модели запросов и ответов."""
import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.db import CheckResult, Status
from app.states import Action, Role

Amount = Annotated[int, Field(ge=10_000, le=5_000_000, description="Сумма, руб.")]
Term = Annotated[int, Field(ge=3, le=84, description="Срок, мес.")]
Text200 = Annotated[str, Field(min_length=1, max_length=200)]
Comment = Annotated[str | None, Field(max_length=1000)]


class ApplicationCreate(BaseModel):
    client_name: Text200
    amount: Amount
    term_months: Term
    purpose: Text200
    income_confirmed: bool = False
    comment: Comment = None


class ActionRequest(BaseModel):
    comment: Comment = None
    # для submit: исправления клиента
    amount: Amount | None = None
    term_months: Term | None = None
    purpose: Text200 | None = None
    income_confirmed: bool | None = None
    # для complete_scoring и complete_security
    result: CheckResult | None = None


class ApplicationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    number: str
    status: Status
    client_name: str
    amount: int
    term_months: int
    purpose: str
    income_confirmed: bool
    scoring_result: CheckResult | None
    security_result: CheckResult | None
    created_at: datetime
    updated_at: datetime


class ApplicationList(BaseModel):
    items: list[ApplicationOut]
    total: int


class ActionsOut(BaseModel):
    actions: list[Action]


class HistoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    action: str
    from_status: Status | None
    to_status: Status
    actor_role: Role
    actor: str
    comment: str | None
    occurred_at: datetime


class HealthOut(BaseModel):
    status: Literal["ok"] = "ok"
    db: Literal["ok"] = "ok"


class ErrorOut(BaseModel):
    error: str
    detail: str
