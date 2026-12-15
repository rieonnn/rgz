
import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Department = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]
Money = Annotated[Decimal, Field(gt=0, max_digits=12, decimal_places=2)]


class RequestCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: Title
    department: Department
    amount: Money
    need_by_date: date
    justification: Text


class ActionRequest(BaseModel):
    """Тело действия: комментарий и поля заявки, изменяемые действием."""

    model_config = ConfigDict(extra="forbid")

    comment: Text | None = None
    title: Title | None = None
    department: Department | None = None
    amount: Money | None = None
    need_by_date: date | None = None
    justification: Text | None = None
    budget_limit: Money | None = None
    supplier_name: Title | None = None
    supplier_price: Money | None = None


class RequestOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    number: str
    status: str
    created_at: datetime
    updated_at: datetime
    title: str
    department: str
    amount: Decimal
    need_by_date: date
    justification: str
    budget_limit: Decimal | None
    supplier_name: str | None
    supplier_price: Decimal | None
    finance_result: str | None
    procurement_result: str | None


class RequestList(BaseModel):
    items: list[RequestOut]
    total: int


class ActionList(BaseModel):
    status: str
    role: str
    actions: list[str]


class HistoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    action: str
    from_status: str | None
    to_status: str
    actor_role: str
    actor: str
    comment: str | None
    occurred_at: datetime


class ErrorOut(BaseModel):
    error: str
    detail: str


class HealthOut(BaseModel):
    status: Literal["ok"]
    db: Literal["ok"]
