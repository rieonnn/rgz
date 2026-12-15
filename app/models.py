
import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Identity,
    Numeric,
    Sequence,
    String,
    Text,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from app.states import BRANCH_RESULTS, STATES


def sql_list(values) -> str:
    return ", ".join(f"'{value}'" for value in values)


class Base(DeclarativeBase):
    pass


number_seq = Sequence("purchase_request_number_seq", metadata=Base.metadata)


class PurchaseRequest(Base):
    __tablename__ = "purchase_requests"
    __table_args__ = (
        CheckConstraint(f"status IN ({sql_list(STATES)})", name="ck_status"),
        CheckConstraint(f"finance_result IN ({sql_list(BRANCH_RESULTS)})", name="ck_finance"),
        CheckConstraint(
            f"procurement_result IN ({sql_list(BRANCH_RESULTS)})", name="ck_procurement"
        ),
        CheckConstraint("amount > 0", name="ck_amount"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    number: Mapped[str] = mapped_column(String(20), unique=True)
    status: Mapped[str] = mapped_column(String(32), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    # поля предметной области
    title: Mapped[str] = mapped_column(String(200))
    department: Mapped[str] = mapped_column(String(100))
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    need_by_date: Mapped[date] = mapped_column(Date)
    justification: Mapped[str] = mapped_column(Text)
    budget_limit: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    supplier_name: Mapped[str | None] = mapped_column(String(200))
    supplier_price: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))

    # результаты параллельных ветвей BPMN
    finance_result: Mapped[str | None] = mapped_column(String(10))
    procurement_result: Mapped[str | None] = mapped_column(String(10))


class RequestHistory(Base):
    __tablename__ = "purchase_request_history"

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    request_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("purchase_requests.id"), index=True)
    action: Mapped[str] = mapped_column(String(40))
    from_status: Mapped[str | None] = mapped_column(String(32))
    to_status: Mapped[str] = mapped_column(String(32))
    actor_role: Mapped[str] = mapped_column(String(20))
    actor: Mapped[str] = mapped_column(String(100))
    comment: Mapped[str | None] = mapped_column(Text)
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
