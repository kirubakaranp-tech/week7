# Troubleshooting

## 1. Port already in use

Error: `Bind for 0.0.0.0:8000 failed: port is already allocated`

Cause: the old `rag-api` container (or `uvicorn` on my PC) was still using port 8000.

Fix: find it with `docker ps`, stop it with `docker rm -f rag-api` (or stop uvicorn with Ctrl+C), then
`docker compose up -d` again.

## 2. Database not ready

Error: `dependency failed to start: container week7-db-1 exited (1)` and `api` did not start.

Cause: Postgres stops at the first start when `POSTGRES_PASSWORD` is not set. Also, without a
healthcheck the api can start before Postgres accepts connections and fail.

Fix: set `POSTGRES_PASSWORD` in `.env`. The `db` service has a `pg_isready` healthcheck and the api
uses `depends_on: condition: service_healthy`, so the api waits until the database is ready.
Check with `docker compose logs db`. After a failed first start run `docker compose down -v` so
`setup.sql` runs again on a clean volume.

## 3. Environment variable missing

Error: `WARN The "APP_DB_PASSWORD" variable is not set. Defaulting to a blank string.`

Cause: I typed the settings into PowerShell instead of the `.env` file, then saved `.env` after
`docker compose up` had already started. Also `APP_DB_PASSWORD` must be `app_password`, the password
`setup.sql` gives `app_user`.

Fix: put all settings in `.env` (see `.env.example`), save it first, then run `docker compose up -d`.
Compose reads `.env` only when the command starts.
