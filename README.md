# Week 7 - FastAPI with JWT, Multi-tenant PostgreSQL and Docker

## Setup

```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
psql -U postgres -f setup.sql
python database.py
```

Put a long random `SECRET_KEY` in `.env`.

| User | Password | Role | Tenant |
|---|---|---|---|
| arun | arun@123 | user | 1 |
| priya | priya@123 | viewer | 1 |
| kavin | kavin@123 | user | 2 |
| meena | meena@123 | viewer | 2 |

## Run

```
uvicorn api:app --reload
python -m pytest
```

Open http://127.0.0.1:8000/docs and log in with **Authorize**.

## Files

- `auth.py` - password hashing and JWT tokens (`python auth.py` shows expired and tampered tokens give 401)
- `setup.sql`, `database.py` - tables, users and Row Level Security on `documents`
- `proof.py` - shows each tenant sees only its own rows, saved in `proof_results.txt`
- `async_db.py` - async engine with asyncpg (`pool_size=10`, `max_overflow=5`); `/documents` endpoints are async
- `benchmark.py` - 100 requests to a blocking and a non-blocking endpoint
- `tasks.py` - Celery jobs: reindex a tenant, nightly reindex at 2:00 AM with Celery beat
- `llm.py` - mock LLM used by `/chat` and `/health`

## Notes

**RLS:** the app filters by `tenant_id`, but one missing `WHERE` would leak data. RLS makes PostgreSQL
itself hide other tenants' rows, and a query with no tenant set fails. The app logs in as `app_user`
because the `postgres` superuser skips RLS.

**Blocking calls:** all `async def` endpoints share one event loop. `time.sleep` or `requests.get` stops
it, so 100 requests run one by one (20 s). With `await` they wait together (0.3 s).

**BackgroundTasks or Celery:**
- BackgroundTasks: small quick jobs (welcome email) in the same process; lost if the server stops.
- Celery: heavy or long jobs that need a worker, retries or a queue that survives restarts.
- Celery beat: jobs on a schedule, like the nightly reindex.

**Logging:** every request is one JSON line with `request_id`, `user_id`, `tenant_id`, `path`, `status`,
`duration_ms`, and the response has an `X-Request-ID` header. `GET /health` checks the database and
the LLM and returns 503 if one is down.

## Docker

```
docker compose up -d --build
docker compose exec api python database.py
docker compose ps
```

Add `POSTGRES_PASSWORD` and `APP_DB_PASSWORD=app_password` to `.env` first.

- Services: `api`, `worker` (Celery), `db` (PostgreSQL), `redis`, `qdrant`
- Data is kept in the `postgres_data` and `qdrant_data` volumes. `docker compose down -v` deletes it.
- The Dockerfile is multi-stage and runs as `appuser`, not root.
- `requirements.txt` is copied before the code so the `pip install` layer is reused when only code changes.
- `.env` is in `.dockerignore`, so no secrets are in the image.

Problems I faced: see `TROUBLESHOOTING.md`.
