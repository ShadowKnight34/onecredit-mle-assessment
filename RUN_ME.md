# Running this solution (Windows + Docker Desktop)

The original README contains the assessment. These are implementation-specific steps.

## Prerequisites
- Docker Desktop with Linux containers running
- `uv` installed, Python 3.14 downloaded automatically by `uv`
- `just` optional (commands below do not need it)

Open PowerShell in this folder:

1. `uv sync` (downloads Python 3.14 and Python dependencies)
2. `docker compose up -d --wait`
3. Terminal A: `uv run python -m app.consumer`
4. Terminal B: `uv run python -m producer.publish`
5. Terminal C: `uv run uvicorn app.api:app --host 127.0.0.1 --port 8000`
6. Browse `http://127.0.0.1:8000/docs` and try `GET /companies/SYN-001550/similar`.
7. Run unit tests: `uv run pytest -q`

Consumer must be started before publishing (or it can read the queued messages later). Initial model download requires internet and may take a while. Logs show validation failures, duplicate/stale messages and processed events. RabbitMQ UI: `http://localhost:15672` guest/guest. Docker Postgres is published on host port 5433 (`postgresql://postgres:postgres@127.0.0.1:5433/companies`) so it does not collide with a local PostgreSQL already bound to 5432. The container still listens on 5432 internally. Override with `POSTGRES_PORT` and `DATABASE_URL` together if 5433 is also taken. RabbitMQ stays on 5672 unless `RABBITMQ_PORT` is set.

## Expected manual checks
- Re-run `uv run python -m producer.publish`: results/counts must not change due to duplicate delivery.
- Verify API excludes its own company in recommendations.
- Verify missing companies return HTTP 404.
- Verify `/health` returns `{"status":"ok"}`.
- Run `docker compose down -v` only if you intentionally want to erase the local DB and queue.

## Submission
Read and personalize `DESIGN.md` (especially testing evidence and AI disclosure); commit this project to **your own public template repository**. Use the original assessment README submission form link and attach your resume. Do not publish secrets or personal data.
