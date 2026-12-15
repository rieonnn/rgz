
from datetime import date

from app.errors import ConditionError, ForbiddenError, InvalidStateError

INITIATOR = "initiator"
MANAGER = "manager"
FINANCE = "finance"
PROCUREMENT = "procurement"
SYSTEM = "system"
ROLES = (INITIATOR, MANAGER, FINANCE, PROCUREMENT, SYSTEM)

APPROVED_RESULT = "approved"
REJECTED_RESULT = "rejected"
BRANCH_RESULTS = (APPROVED_RESULT, REJECTED_RESULT)

SUBMIT_FIELDS = ("title", "department", "amount", "need_by_date", "justification")


def action(role: str, fields: tuple[str, ...] = (), branch: str | None = None):
    """Помечает метод как действие: роль, изменяемые поля, поле параллельной ветви."""

    def decorate(method):
        method.role = role
        method.fields = fields
        method.branch = branch
        return method

    return decorate


class State:
    code: str

    @classmethod
    def actions(cls) -> dict:
        return {
            name: getattr(cls, name)
            for name in dir(cls)
            if hasattr(getattr(cls, name), "role")
        }

    def available_actions(self, role: str) -> list[str]:
        """Действия роли в этом состоянии без проверки условий перехода."""
        return sorted(
            name
            for name, method in self.actions().items()
            if method.role == role
        )

    def execute(self, name: str, request, role: str, data: dict) -> str:
        if name not in ACTION_ROLES:
            raise InvalidStateError(f"Действие '{name}' не существует")
        if role != ACTION_ROLES[name]:
            raise ForbiddenError(f"Роль '{role}' не может выполнять действие '{name}'")
        method = self.actions().get(name)
        if method is None:
            raise InvalidStateError(f"Действие '{name}' недопустимо в состоянии '{self.code}'")
        if method.branch and getattr(request, method.branch):
            raise InvalidStateError(f"Результат проверки по действию '{name}' уже внесён")
        extra = sorted(set(data) - set(method.fields))
        if extra:
            raise ConditionError(f"Действие '{name}' не изменяет поля: {', '.join(extra)}")
        return method(self, request, data)


def apply_fields(request, data: dict) -> None:
    for field, value in data.items():
        setattr(request, field, value)


class CancellableState(State):
    """Общее действие отмены для всех неконечных состояний."""

    @action(INITIATOR)
    def cancel(self, request, data):
        return "cancelled"


class SubmittableState(CancellableState):
    @action(INITIATOR, fields=SUBMIT_FIELDS)
    def submit(self, request, data):
        apply_fields(request, data)
        if request.amount <= 0:
            raise ConditionError("Сумма заявки должна быть больше нуля")
        if request.need_by_date < date.today():
            raise ConditionError("Срок поставки не может быть в прошлом")
        return "on_manager_review"


class DraftState(SubmittableState):
    code = "draft"


class OnReworkState(SubmittableState):
    code = "on_rework"


class OnManagerReviewState(CancellableState):
    code = "on_manager_review"

    @action(MANAGER)
    def approve(self, request, data):
        request.finance_result = None
        request.procurement_result = None
        return "on_checks"

    @action(MANAGER)
    def reject(self, request, data):
        return "rejected"

    @action(MANAGER)
    def return_for_rework(self, request, data):
        return "on_rework"


class OnChecksState(CancellableState):
    """Параллельные проверки: статус меняется после завершения обеих ветвей."""

    code = "on_checks"

    @action(FINANCE, fields=("budget_limit",), branch="finance_result")
    def finance_approve(self, request, data):
        apply_fields(request, data)
        if request.budget_limit is None:
            raise ConditionError("Не указан лимит бюджета budget_limit")
        if request.amount > request.budget_limit:
            raise ConditionError("Сумма заявки превышает лимит бюджета")
        request.finance_result = APPROVED_RESULT
        return self._join(request)

    @action(FINANCE, branch="finance_result")
    def finance_reject(self, request, data):
        request.finance_result = REJECTED_RESULT
        return self._join(request)

    @action(PROCUREMENT, fields=("supplier_name", "supplier_price"), branch="procurement_result")
    def procurement_approve(self, request, data):
        apply_fields(request, data)
        if not request.supplier_name or request.supplier_price is None:
            raise ConditionError("Не указаны поставщик supplier_name и цена supplier_price")
        if request.supplier_price > request.amount:
            raise ConditionError("Цена поставщика превышает сумму заявки")
        request.procurement_result = APPROVED_RESULT
        return self._join(request)

    @action(PROCUREMENT, branch="procurement_result")
    def procurement_reject(self, request, data):
        request.procurement_result = REJECTED_RESULT
        return self._join(request)

    def _join(self, request) -> str:
        results = (request.finance_result, request.procurement_result)
        if None in results:
            return self.code
        return "approved" if results == (APPROVED_RESULT, APPROVED_RESULT) else "rejected"


class ApprovedState(CancellableState):
    code = "approved"

    @action(PROCUREMENT)
    def send_order(self, request, data):
        return "order_sent"


class OrderSentState(CancellableState):
    code = "order_sent"

    @action(PROCUREMENT)
    def confirm_order(self, request, data):
        return "order_confirmed"

    @action(SYSTEM)
    def close_by_timeout(self, request, data):
        return "closed_by_timeout"


class OrderConfirmedState(CancellableState):
    code = "order_confirmed"

    @action(PROCUREMENT)
    def receive_goods(self, request, data):
        return "completed"


class CompletedState(State):
    code = "completed"


class RejectedState(State):
    code = "rejected"


class ClosedByTimeoutState(State):
    code = "closed_by_timeout"


class CancelledState(State):
    code = "cancelled"


INITIAL_STATUS = DraftState.code

STATES: dict[str, type[State]] = {
    cls.code: cls
    for cls in (
        DraftState,
        OnManagerReviewState,
        OnReworkState,
        OnChecksState,
        ApprovedState,
        OrderSentState,
        OrderConfirmedState,
        CompletedState,
        RejectedState,
        ClosedByTimeoutState,
        CancelledState,
    )
}

ACTION_ROLES: dict[str, str] = {
    name: method.role for cls in STATES.values() for name, method in cls.actions().items()
}


def get_state(status: str) -> State:
    """Восстанавливает объект состояния по значению status."""
    return STATES[status]()
