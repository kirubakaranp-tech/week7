import inspect
import json

import pytest
from fastapi.testclient import TestClient

import api
import database
import llm
import tasks
from api import app
from auth import create_access_token

client = TestClient(app)
database.setup_database()


@pytest.fixture(scope="module", autouse=True)
def keep_one_event_loop():
    with client:
        yield


def login(username, password):
    return client.post("/login", data={"username": username, "password": password})


def headers(username):
    token = login(username, username + "@123").json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_login():
    response = login("arun", "arun@123")
    assert response.status_code == 200
    assert response.json()["token_type"] == "bearer"
    assert login("arun", "wrong").status_code == 401


def test_me():
    assert client.get("/me").status_code == 401
    assert client.get("/me", headers={"Authorization": "Bearer bad.token.here"}).status_code == 401
    expired = create_access_token({"sub": "arun", "tenant_id": 1}, expires_minutes=-1)
    assert client.get("/me", headers={"Authorization": f"Bearer {expired}"}).json()["detail"] == "Token expired"
    response = client.get("/me", headers=headers("arun"))
    assert response.json() == {"username": "arun", "tenant_id": 1}


def test_chat_roles():
    assert client.post("/chat", json={"message": "hi"}).status_code == 401
    assert client.post("/chat", json={"message": "hi"}, headers=headers("arun")).status_code == 200
    assert client.post("/chat", json={"message": "hi"}, headers=headers("priya")).status_code == 403


def test_tenant_a_sees_only_tenant_a_documents():
    titles = [document["title"] for document in client.get("/documents", headers=headers("arun")).json()]
    assert titles == ["Tenant A refund policy", "Tenant A price list"]
    assert client.get("/documents/1", headers=headers("arun")).status_code == 200
    assert client.get("/documents/3", headers=headers("arun")).status_code == 404
    assert client.get("/documents/4", headers=headers("priya")).status_code == 404
    assert client.get("/documents/1", headers=headers("kavin")).status_code == 404


def test_chats_are_split_by_tenant():
    client.post("/chat", json={"message": "secret of tenant B"}, headers=headers("kavin"))
    messages = [chat["message"] for chat in client.get("/chats", headers=headers("arun")).json()]
    assert "secret of tenant B" not in messages


def test_changed_tenant_in_token_is_refused():
    fake = create_access_token({"sub": "arun", "tenant_id": 2})
    assert client.get("/documents", headers={"Authorization": f"Bearer {fake}"}).status_code == 401


def test_rls_hides_other_tenants_even_without_a_filter():
    with database.connect(1) as connection:
        rows = connection.execute("SELECT tenant_id FROM documents").fetchall()
    assert [row["tenant_id"] for row in rows] == [1, 1]
    with database.connect(2) as connection:
        rows = connection.execute("SELECT tenant_id FROM documents").fetchall()
    assert [row["tenant_id"] for row in rows] == [2, 2]


def test_documents_endpoints_are_async():
    assert inspect.iscoroutinefunction(api.documents)
    assert inspect.iscoroutinefunction(api.document)


def test_create_user_sends_welcome_email_in_background(monkeypatch):
    sent = []
    monkeypatch.setattr(api, "send_welcome_email", sent.append)
    response = client.post("/users", json={"username": "ravi", "password": "ravi@123"}, headers=headers("arun"))
    assert response.status_code == 201
    assert response.json() == {"username": "ravi", "tenant_id": 1}
    assert sent == ["ravi"]
    assert login("ravi", "ravi@123").status_code == 200
    assert client.post("/users", json={"username": "ravi", "password": "x"}, headers=headers("arun")).status_code == 409


class FakeJob:
    id = "job-1"


def test_reindex_endpoint_queues_celery_job(monkeypatch):
    queued = []

    def fake_delay(tenant_id):
        queued.append(tenant_id)
        return FakeJob()

    monkeypatch.setattr(api.reindex_tenant, "delay", fake_delay)
    response = client.post("/documents/reindex", headers=headers("kavin"))
    assert response.status_code == 202
    assert queued == [2]


def test_reindex_task_only_sees_its_tenant(monkeypatch):
    monkeypatch.setattr(tasks.time, "sleep", lambda seconds: None)
    assert tasks.reindex_tenant(1) == 2
    assert tasks.reindex_tenant(2) == 2


def test_request_id_header_and_json_log(caplog):
    caplog.set_level("INFO", logger="week7")
    response = client.get("/me", headers=headers("arun"))
    request_id = response.headers["X-Request-ID"]
    line = json.loads(caplog.records[-1].getMessage())
    assert line["request_id"] == request_id
    assert line["user_id"] == "arun"
    assert line["tenant_id"] == 1
    assert line["path"] == "/me"
    assert line["status"] == 200
    assert client.get("/health", headers={"X-Request-ID": "abc123"}).headers["X-Request-ID"] == "abc123"


def test_health_ok():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "db": "ok", "llm": "ok"}


def test_health_503_when_db_is_down(monkeypatch):
    def broken_connect():
        raise OSError("database is down")

    monkeypatch.setattr(database, "connect", broken_connect)
    response = client.get("/health")
    assert response.status_code == 503
    assert response.json() == {"status": "down", "db": "down", "llm": "ok"}


def test_health_503_when_llm_is_down(monkeypatch):
    monkeypatch.setattr(llm, "last_status", "down")
    monkeypatch.setattr(llm, "last_check", llm.time.time())
    response = client.get("/health")
    assert response.status_code == 503
    assert response.json()["llm"] == "down"
