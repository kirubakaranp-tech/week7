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

## Database (PostgreSQL with Row Level Security)

```
psql -U postgres -f setup.sql
python database.py
python proof.py
```

`setup.sql` creates the `week7` database, the `app_user` login, the tables, turns on RLS for `documents`
and adds the policy. `database.py` adds 2 tenants with 2 users each and different documents.
`proof.py` runs a query with no tenant filter for both tenants and saves the result in `proof_results.txt`.
The app connects as `app_user` (not the `postgres` superuser, because a superuser skips RLS).
Change the login with `DATABASE_URL` in `.env` if needed.

Why RLS is a second line of defence:

1. The app already filters every query by `tenant_id`, but one forgotten `WHERE` would leak data.
2. RLS makes PostgreSQL itself hide other tenants' rows, using `app.tenant_id` set with `SET LOCAL` from the JWT.
3. So a bug in the code, a new endpoint or a hand-written query still only sees the rows of one tenant.
4. If no tenant is set, the query fails instead of returning everything, so mistakes fail closed.

| User | Password | Role | Tenant |
|---|---|---|---|
| arun | arun@123 | user | A (1) |
| priya | priya@123 | viewer | A (1) |
| kavin | kavin@123 | user | B (2) |
| meena | meena@123 | viewer | B (2) |

## Async SQLAlchemy

```
python async_db.py
```

`async_db.py` makes the async engine with asyncpg (`pool_size=10`, `max_overflow=5`), the `async_sessionmaker`
and the `Document` model. It prints the pool settings and inserts 3 documents. `GET /documents` and
`GET /documents/{id}` are `async def` and use `await session.execute(select(...))` through the `get_db` dependency.

## Concurrency Benchmark

Start the API, then in a second terminal:

```
python benchmark.py
```

It sends 100 requests at the same time with `httpx.AsyncClient` and `asyncio.gather` to two endpoints
that both wait 0.2 s like a slow database:

- `/slow/sync` uses `time.sleep(0.2)` inside `async def`
- `/slow/async` uses `await asyncio.sleep(0.2)`

Result on my run:

```
Sync: 100 requests in 20.1 s (5 requests/sec)
Async: 100 requests in 0.3 s (302 requests/sec)
```

Why blocking calls inside `async def` are dangerous: FastAPI runs every `async def` endpoint on one
event loop thread. `time.sleep`, `requests.get` or a sync database call stop that thread, so no other
request can run until it finishes. 100 requests x 0.2 s = 20 s. With `await`, the loop runs other
requests while one is waiting, so all 100 wait together. Use `await` versions (`asyncio.sleep`,
`httpx.AsyncClient`, asyncpg), or write the endpoint as plain `def` so FastAPI runs it in a thread.

Fix: `call_blocking()` in `benchmark.py` used `httpx.get` (blocking, same as `requests.get`) inside
`async def`, so 10 calls ran one by one (2.1 s). `call_fixed()` uses `await client.get(...)` and
the 10 calls run together (0.3 s).

## Background Jobs

Run each in its own terminal (activate `.venv` in each):

```
uvicorn api:app
celery -A tasks worker --pool=solo --loglevel=info
celery -A tasks beat --loglevel=info
```

- `POST /users` adds a user to your tenant and returns 201 at once. The mock welcome email
  (2 s) runs after the response with `BackgroundTasks`.
- `POST /documents/reindex` returns 202 and sends `reindex_tenant` to Celery. The worker
  reindexes every document of the tenant (3 s each).
- Celery beat runs `nightly_reindex` every night at 2:00 AM (Asia/Kolkata), which queues a
  reindex for all tenants. To run it now: `celery -A tasks call tasks.nightly_reindex`
- Celery uses a folder (`celery_data`) as its queue, so no Redis is needed. For Redis set
  `CELERY_BROKER_URL=redis://localhost:6379/0`.

Logs from my run:

```
{"request_id": "...", "user_id": "arun", "tenant_id": 1, "method": "POST", "path": "/users", "status": 201, "duration_ms": 277}
[background] welcome email to ravi started
[background] welcome email sent to ravi
{"request_id": "...", "user_id": "arun", "tenant_id": 1, "method": "POST", "path": "/documents/reindex", "status": 202, "duration_ms": 43}
[celery] reindex tenant=1 started
[celery] reindex tenant=1 finished (12 s)
```

`POST /users` takes about 270 ms because bcrypt hashing the password is slow on purpose.
The email adds nothing to it.

When to choose which:
- BackgroundTasks: small, quick jobs (an email, a log entry) that run in the same API process; lost if the server stops.
- Celery: heavy or long jobs that need their own worker, retries, a queue that survives restarts, or more machines.
- Celery beat: jobs that must run on a schedule, like the nightly reindex.

## Logging and Health Check

Every request is logged as one JSON line and gets an `X-Request-ID` header (a new id, or the one
the client sent), so one request can be followed through the logs:

```
{"request_id": "711812bc", "user_id": "arun", "tenant_id": 1, "method": "POST", "path": "/chat", "status": 200, "duration_ms": 33}
```

`GET /health` runs `SELECT 1` on the database and checks the LLM. The LLM in `llm.py` is a mock;
its check result is cached for 60 s so health checks do not call the LLM every time.

```
GET /health -> {"status":"ok","db":"ok","llm":"ok"}            (200)
GET /health -> {"status":"down","db":"down","llm":"ok"}        (503, database stopped)
```

## Docker

```
docker build -t rag-api:2.0 .
docker run -p 8000:8000 --env-file .env -e DATABASE_URL=postgresql://app_user:app_password@host.docker.internal:5432/week7 -e ASYNC_DATABASE_URL=postgresql+asyncpg://app_user:app_password@host.docker.internal:5432/week7 rag-api:2.0
```

Then open http://localhost:8000/health. Inside the container `localhost` is the container itself, so
the database address is `host.docker.internal` (your PC).

The Dockerfile has two stages. The `builder` stage installs the packages into `/opt/venv`. The final
stage starts again from a clean `python:3.11-slim` and copies only `/opt/venv` and the code, so pip
files and anything else used during the install are left behind. The app runs as `appuser`, not root.

Secrets are never in the image: `.env` is in `.dockerignore`, so `COPY . .` skips it, and the values are
given only when the container starts (`--env-file`, `-e`). `docker history` shows no secret.

Why `requirements.txt` is copied first: each Dockerfile line is a cached layer. Docker reuses a layer
until something it depends on changes. When only the code changes, the `pip install` layer is reused and
the build takes seconds. If we copied all the code first, every code change would install all packages again.

## Docker Compose

Add `POSTGRES_PASSWORD` and `APP_DB_PASSWORD` to `.env` (see `.env.example`), then:

```
docker compose up -d --build
docker compose exec api python database.py
docker compose ps
```

`docker-compose.yml` starts 4 services on one network (`backend`):

- `api`: this app, starts only when `db` is healthy, has its own healthcheck on `/health`
- `db`: PostgreSQL 16, runs `setup.sql` on the first start, healthcheck with `pg_isready`
- `redis`: the Celery broker
- `qdrant`: vector database on port 6333

Postgres and Qdrant data are kept in the named volumes `postgres_data` and `qdrant_data`, so they survive
`docker compose down`. Inside the network the services find each other by name (`db`, `redis`).
All secrets come from `.env` at start time; none are in the image or in `docker-compose.yml`.

## API

```
uvicorn api:app --reload
```

Open http://127.0.0.1:8000/docs, click **Authorize** and log in. Endpoints: `POST /login`, `GET /me`,
`GET /documents`, `GET /documents/{id}`, `POST /chat` (role user only, else 403), `GET /chats`.
No token or a bad token gives 401. A document of another tenant gives 404.

Tests: `python -m pytest`
