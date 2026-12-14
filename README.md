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
