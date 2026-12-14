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

It saves 2 users (arun, priya) with bcrypt hashed passwords in `users.db`, creates a 30 minute token,
prints the decoded payload and shows that an expired token and a tampered token give 401.

## API

```
uvicorn api:app --reload
```

Open http://127.0.0.1:8000/docs, click **Authorize**, log in as `arun` / `arun@123` and try `GET /me` and `POST /chat`.

| User | Password | Role | /chat |
|---|---|---|---|
| arun | arun@123 | user | 200 |
| priya | priya@123 | viewer | 403 |

No token or a bad token gives 401. Tests: `python -m pytest`
