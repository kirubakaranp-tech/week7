from fastapi.testclient import TestClient

from api import app
from auth import create_access_token, create_users

client = TestClient(app)
create_users()


def login(username, password):
    return client.post("/login", data={"username": username, "password": password})


def headers(token):
    return {"Authorization": f"Bearer {token}"}


def test_login():
    response = login("arun", "arun@123")
    assert response.status_code == 200
    assert response.json()["token_type"] == "bearer"
    assert login("arun", "wrong").status_code == 401


def test_me():
    token = login("arun", "arun@123").json()["access_token"]
    assert client.get("/me").status_code == 401
    assert client.get("/me", headers=headers("bad.token.here")).status_code == 401
    expired = create_access_token({"sub": "arun"}, expires_minutes=-1)
    assert client.get("/me", headers=headers(expired)).json()["detail"] == "Token expired"
    response = client.get("/me", headers=headers(token))
    assert response.status_code == 200
    assert response.json() == {"username": "arun"}


def test_chat_roles():
    arun = login("arun", "arun@123").json()["access_token"]
    priya = login("priya", "priya@123").json()["access_token"]
    assert client.post("/chat", json={"message": "hi"}).status_code == 401
    assert client.post("/chat", json={"message": "hi"}, headers=headers(arun)).status_code == 200
    assert client.post("/chat", json={"message": "hi"}, headers=headers(priya)).status_code == 403
