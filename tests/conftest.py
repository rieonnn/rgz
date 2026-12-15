from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from app.main import app
from scripts.create_schema import main as create_schema

BASE = "/api/v1/purchase-requests"


@pytest.fixture(scope="session")
def client():
    create_schema()
    with TestClient(app) as test_client:
        yield test_client


def headers(role: str) -> dict:
    return {"X-Role": role, "X-Actor": f"test-{role}"}


def new_payload(**changes) -> dict:
    payload = {
        "title": "Ноутбуки для отдела аналитики",
        "department": "analytics",
        "amount": "150000.00",
        "need_by_date": str(date.today() + timedelta(days=30)),
        "justification": "Замена устаревшего оборудования",
    }
    return payload | changes


@pytest.fixture
def create(client):
    def _create(**changes) -> dict:
        response = client.post(BASE, json=new_payload(**changes), headers=headers("initiator"))
        assert response.status_code == 201, response.text
        return response.json()

    return _create


@pytest.fixture
def act(client):
    def _act(request_id: str, action: str, role: str, body: dict | None = None):
        url = f"{BASE}/{request_id}/actions/{action}"
        return client.post(url, json=body, headers=headers(role))

    return _act
