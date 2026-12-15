
import uuid
from datetime import UTC, date, datetime, time, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.errors import ConditionError, ForbiddenError, NotFoundError
from app.models import PurchaseRequest, RequestHistory, number_seq
from app.schemas import ActionRequest, RequestCreate
from app.states import INITIAL_STATUS, INITIATOR, get_state


def create_request(db: Session, payload: RequestCreate, role: str, actor: str) -> PurchaseRequest:
    if role != INITIATOR:
        raise ForbiddenError("Создавать заявку может только роль initiator")
    with db.begin():
        sequence_value = db.scalar(number_seq.next_value())
        request = PurchaseRequest(
            id=uuid.uuid4(),
            number=f"PR-{date.today().year}-{sequence_value:06d}",
            status=INITIAL_STATUS,
            **payload.model_dump(),
        )
        db.add(request)
        db.flush()
        db.add(
            RequestHistory(
                request_id=request.id,
                action="create",
                from_status=None,
                to_status=request.status,
                actor_role=role,
                actor=actor,
            )
        )
        db.flush()
        db.refresh(request)
    return request


def get_request(db: Session, request_id: uuid.UUID) -> PurchaseRequest:
    request = db.get(PurchaseRequest, request_id)
    if request is None:
        raise NotFoundError(f"Заявка {request_id} не найдена")
    return request


def perform_action(
    db: Session,
    request_id: uuid.UUID,
    name: str,
    payload: ActionRequest,
    role: str,
    actor: str,
) -> PurchaseRequest:
    data = payload.model_dump(exclude={"comment"}, exclude_none=True)
    with db.begin():
        # блокировка строки: параллельные ветви не затирают результаты друг друга
        request = db.get(PurchaseRequest, request_id, with_for_update=True)
        if request is None:
            raise NotFoundError(f"Заявка {request_id} не найдена")
        old_status = request.status
        new_status = get_state(old_status).execute(name, request, role, data)
        request.status = new_status
        request.updated_at = func.now()
        db.add(
            RequestHistory(
                request_id=request.id,
                action=name,
                from_status=old_status,
                to_status=new_status,
                actor_role=role,
                actor=actor,
                comment=payload.comment,
            )
        )
        db.flush()
        db.refresh(request)
    return request


def day_start(value: date) -> datetime:
    return datetime.combine(value, time.min, tzinfo=UTC)


def list_requests(
    db: Session,
    statuses: list[str] | None,
    created_from: date | None,
    created_to: date | None,
    department: str | None,
    supplier_name: str | None,
    limit: int,
    offset: int,
) -> tuple[list[PurchaseRequest], int]:
    if created_from is not None and created_to is not None and created_from > created_to:
        raise ConditionError("created_from должна быть не позже created_to")

    filters = []
    if statuses:
        filters.append(PurchaseRequest.status.in_(statuses))
    if created_from:
        filters.append(PurchaseRequest.created_at >= day_start(created_from))
    if created_to is not None and created_to < date.max:
        filters.append(PurchaseRequest.created_at < day_start(created_to + timedelta(days=1)))
    if department:
        filters.append(PurchaseRequest.department == department)
    if supplier_name:
        filters.append(PurchaseRequest.supplier_name == supplier_name)

    total = db.scalar(select(func.count()).select_from(PurchaseRequest).where(*filters))
    query = (
        select(PurchaseRequest)
        .where(*filters)
        .order_by(PurchaseRequest.created_at.desc(), PurchaseRequest.id.desc())
        .limit(limit)
        .offset(offset)
    )
    return list(db.scalars(query)), total


def get_history(db: Session, request_id: uuid.UUID) -> list[RequestHistory]:
    get_request(db, request_id)
    query = (
        select(RequestHistory)
        .where(RequestHistory.request_id == request_id)
        .order_by(RequestHistory.id)
    )
    return list(db.scalars(query))
