import uuid

import pytest
from fastapi.testclient import TestClient

from app.main import app

URL = "/api/v1/credit-applications"
client = TestClient(app)


def headers(role):
    return {"X-Role": role, "X-Actor": "test"}


def create(**fields):
    body = {"client_name": "Иванов Иван", "amount": 300_000, "term_months": 24,
            "purpose": "Ремонт", **fields}
    response = client.post(URL, json=body, headers=headers("client"))
    assert response.status_code == 201
    return response.json()


def act(application, action, role, **body):
    return client.post(f"{URL}/{application['id']}/actions/{action}",
                       json=body, headers=headers(role))


def to_decision(application, scoring="passed", security="passed"):
    assert act(application, "submit", "client").status_code == 200
    assert act(application, "complete_scoring", "expert", result=scoring).status_code == 200
    response = act(application, "complete_security", "security", result=security)
    assert response.json()["status"] == "on_decision"


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "db": "ok"}


def test_create_writes_history():
    application = create()
    assert application["status"] == "draft"
    history = client.get(f"{URL}/{application['id']}/history").json()
    assert [(h["action"], h["from_status"], h["to_status"]) for h in history] == [
        ("create", None, "draft")]


def test_happy_path():
    application = create()
    to_decision(application)
    assert act(application, "approve", "expert").json()["status"] == "offer_sent"
    assert act(application, "accept", "client").json()["status"] == "signed"
    assert act(application, "issue", "back_office").json()["status"] == "issued"
    history = client.get(f"{URL}/{application['id']}/history").json()
    assert [h["action"] for h in history] == [
        "create", "submit", "complete_scoring", "complete_security",
        "approve", "accept", "issue"]


@pytest.mark.parametrize("first, second", [
    (("complete_scoring", "expert"), ("complete_security", "security")),
    (("complete_security", "security"), ("complete_scoring", "expert")),
])
def test_status_changes_after_both_checks(first, second):
    application = create()
    act(application, "submit", "client")
    assert act(application, *first, result="passed").json()["status"] == "on_check"
    assert act(application, *first, result="passed").status_code == 422
    assert act(application, *second, result="passed").json()["status"] == "on_decision"


def test_action_not_allowed_in_state():
    response = act(create(), "accept", "client")
    assert response.status_code == 409
    assert response.json()["error"] == "action_not_allowed"


def test_role_forbidden():
    response = act(create(), "submit", "expert")
    assert response.status_code == 403
    assert response.json()["error"] == "forbidden"


def test_large_amount_needs_income_proof():
    application = create(amount=500_001)
    to_decision(application)
    response = act(application, "approve", "expert")
    assert response.status_code == 422
    assert response.json()["error"] == "condition_failed"
    # возврат на доработку и повторная отправка со справкой о доходах
    assert act(application, "send_back", "expert").json()["status"] == "draft"
    resubmitted = act(application, "submit", "client", income_confirmed=True).json()
    assert resubmitted["status"] == "on_check"
    assert resubmitted["scoring_result"] is None
    act(application, "complete_scoring", "expert", result="passed")
    act(application, "complete_security", "security", result="passed")
    assert act(application, "approve", "expert").json()["status"] == "offer_sent"


def test_failed_check_cannot_be_approved():
    application = create()
    to_decision(application, security="failed")
    assert act(application, "approve", "expert").status_code == 422
    assert act(application, "reject", "expert").json()["status"] == "rejected"


@pytest.mark.parametrize("action, role, final", [
    ("cancel", "client", "cancelled"), ("expire", "system", "expired")])
def test_close_from_draft_and_offer(action, role, final):
    assert act(create(), action, role).json()["status"] == final
    application = create()
    to_decision(application)
    act(application, "approve", "expert")
    assert act(application, action, role).json()["status"] == final
    assert act(application, action, role).status_code == 409


def test_available_actions():
    application = create()
    url = f"{URL}/{application['id']}/actions"
    assert client.get(url, headers=headers("client")).json() == {"actions": ["submit", "cancel"]}
    assert client.get(url, headers=headers("expert")).json() == {"actions": []}


def test_list_filters():
    name = str(uuid.uuid4())
    first, second = create(client_name=name), create(client_name=name)
    act(first, "cancel", "client")
    body = client.get(URL, params={"client_name": name, "limit": 1}).json()
    assert body["total"] == 2
    assert [item["id"] for item in body["items"]] == [second["id"]]
    body = client.get(URL, params={"client_name": name, "status": ["cancelled", "issued"]}).json()
    assert [item["id"] for item in body["items"]] == [first["id"]]


def test_error_format():
    missing = client.get(f"{URL}/{uuid.uuid4()}")
    invalid = client.post(URL, json={"amount": -1}, headers=headers("client"))
    assert (missing.status_code, invalid.status_code) == (404, 422)
    assert missing.json().keys() == invalid.json().keys() == {"error", "detail"}
