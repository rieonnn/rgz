import uuid
from datetime import date, timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.db import engine
from tests.conftest import BASE, headers

SUPPLIER = {"supplier_name": "ООО Поставка", "supplier_price": "140000.00"}
BUDGET = {"budget_limit": "200000.00"}


def to_checks(create, act) -> str:
    request_id = create()["id"]
    assert act(request_id, "submit", "initiator").status_code == 200
    assert act(request_id, "approve", "manager").status_code == 200
    return request_id


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "db": "ok"}


def test_create_request(client, create):
    item = create()
    assert item["status"] == "draft"
    assert item["number"].startswith("PR-")
    history = client.get(f"{BASE}/{item['id']}/history").json()
    assert history[0]["action"] == "create"
    assert history[0]["from_status"] is None


def test_full_path_to_completed(client, create, act):
    request_id = to_checks(create, act)

    first = act(request_id, "finance_approve", "finance", BUDGET).json()
    assert first["status"] == "on_checks"
    second = act(request_id, "procurement_approve", "procurement", SUPPLIER).json()
    assert second["status"] == "approved"

    for action in ("send_order", "confirm_order", "receive_goods"):
        response = act(request_id, action, "procurement")
        assert response.status_code == 200, response.text
    assert response.json()["status"] == "completed"
    assert len(client.get(f"{BASE}/{request_id}/history").json()) == 8


def test_rejected_after_both_branches(create, act):
    request_id = to_checks(create, act)
    assert act(request_id, "finance_reject", "finance").json()["status"] == "on_checks"
    result = act(request_id, "procurement_approve", "procurement", SUPPLIER).json()
    assert result["status"] == "rejected"


def test_rework_and_resubmit(create, act):
    request_id = create()["id"]
    act(request_id, "submit", "initiator")
    returned = act(request_id, "return_for_rework", "manager", {"comment": "Уточнить сумму"})
    assert returned.json()["status"] == "on_rework"
    again = act(request_id, "submit", "initiator", {"amount": "120000.00"}).json()
    assert again["status"] == "on_manager_review"
    assert again["amount"] == "120000.00"


def test_action_not_allowed_in_state(create, act):
    request_id = create()["id"]
    response = act(request_id, "approve", "manager")
    assert response.status_code == 409
    assert response.json()["error"] == "invalid_state"


def test_wrong_role(create, act):
    request_id = create()["id"]
    response = act(request_id, "submit", "manager")
    assert response.status_code == 403
    assert response.json()["error"] == "forbidden"


def test_budget_condition_keeps_state(client, create, act):
    request_id = to_checks(create, act)
    response = act(request_id, "finance_approve", "finance", {"budget_limit": "1000.00"})
    assert response.status_code == 422
    assert response.json()["error"] == "condition_failed"
    item = client.get(f"{BASE}/{request_id}").json()
    assert item["status"] == "on_checks"
    assert item["finance_result"] is None
    assert item["budget_limit"] is None


def test_timeout_and_cancel(create, act):
    request_id = to_checks(create, act)
    act(request_id, "finance_approve", "finance", BUDGET)
    act(request_id, "procurement_approve", "procurement", SUPPLIER)
    act(request_id, "send_order", "procurement")
    closed = act(request_id, "close_by_timeout", "system")
    assert closed.json()["status"] == "closed_by_timeout"
    assert act(request_id, "cancel", "initiator").status_code == 409

    other = create()["id"]
    assert act(other, "cancel", "initiator").json()["status"] == "cancelled"


def test_available_actions(client, create, act):
    request_id = to_checks(create, act)
    url = f"{BASE}/{request_id}/actions"
    before = client.get(url, headers=headers("finance")).json()
    assert before["actions"] == ["finance_approve", "finance_reject"]
    assert act(request_id, "finance_approve", "finance", BUDGET).status_code == 200
    listed = client.get(url, headers=headers("finance")).json()
    assert listed["actions"] == before["actions"]

    duplicate = act(request_id, "finance_reject", "finance")
    assert duplicate.status_code == 409
    assert duplicate.json()["error"] == "invalid_state"
    item = client.get(f"{BASE}/{request_id}").json()
    assert item["finance_result"] == "approved"
    history = client.get(f"{BASE}/{request_id}/history").json()
    assert history[-1]["action"] == "finance_approve"
    assert len(history) == 4

    assert act(request_id, "procurement_approve", "procurement", SUPPLIER).status_code == 200
    assert client.get(url, headers=headers("finance")).json()["actions"] == []


def test_list_filters(client, create):
    department = f"dep-{uuid.uuid4()}"
    first = create(department=department)
    second = create(department=department)
    response = client.get(
        BASE, params={"department": department, "status": ["draft", "approved"], "limit": 1}
    )
    body = response.json()
    assert body["total"] == 2
    assert body["items"][0]["id"] == second["id"] != first["id"]


def test_created_date_filters(client, create):
    department = f"dep-{uuid.uuid4()}"
    item = create(department=department)
    created_date = date.fromisoformat(item["created_at"][:10])
    params = {"department": department, "created_from": created_date.isoformat()}

    for end in (created_date, date.max):
        response = client.get(BASE, params={**params, "created_to": end.isoformat()})
        assert response.status_code == 200
        assert [row["id"] for row in response.json()["items"]] == [item["id"]]

    previous_day = (created_date - timedelta(days=1)).isoformat()
    response = client.get(BASE, params={"department": department, "created_to": previous_day})
    assert response.status_code == 200
    assert response.json()["total"] == 0

    response = client.get(BASE, params={**params, "created_to": previous_day})
    assert response.status_code == 422
    assert set(response.json()) == {"error", "detail"}


def test_errors_have_common_format(client):
    missing = client.get(f"{BASE}/{uuid.uuid4()}")
    assert missing.status_code == 404
    assert set(missing.json()) == {"error", "detail"}

    invalid = client.post(BASE, json={}, headers=headers("initiator"))
    assert invalid.status_code == 422
    assert invalid.json()["error"] == "validation_error"

    too_big = client.get(BASE, params={"limit": 101})
    assert too_big.status_code == 422


def test_history_is_append_only(create):
    request_id = create()["id"]
    with pytest.raises(DBAPIError), engine.begin() as connection:
        connection.execute(
            text("DELETE FROM purchase_request_history WHERE request_id = :id"),
            {"id": request_id},
        )


def test_intentionally_fails():
    assert False
