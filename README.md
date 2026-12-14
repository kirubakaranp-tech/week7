# Week 7 - JWT Auth

## Setup

```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

`.env` has `SECRET_KEY` and `ALGORITHM`. If it is missing, copy `.env.example` to `.env` and put a long random secret in it.

## Run

```
python auth.py
```

It hashes and checks a password, creates a 30 minute token, prints the decoded payload and shows that an expired token and a tampered token give 401.

## Tenants

```
python database.py
```

It creates 2 tenants with 2 users each and different documents in `users.db`. The `tenant_id` is put in the
token, and every query for documents and chats filters by it.

| User | Password | Role | Tenant |
|---|---|---|---|
| arun | arun@123 | user | A (1) |
| priya | priya@123 | viewer | A (1) |
| kavin | kavin@123 | user | B (2) |
| meena | meena@123 | viewer | B (2) |

## API

```
uvicorn api:app --reload
```

Open http://127.0.0.1:8000/docs, click **Authorize** and log in. Endpoints: `POST /login`, `GET /me`,
`GET /documents`, `GET /documents/{id}`, `POST /chat` (role user only, else 403), `GET /chats`.
No token or a bad token gives 401. A document of another tenant gives 404.

Tests: `python -m pytest`
