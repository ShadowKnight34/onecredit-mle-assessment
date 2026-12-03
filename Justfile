set shell := ["bash", "-euo", "pipefail", "-c"]

default: setup

setup:
    uv sync

up:
    docker compose up -d --wait

publish:
    uv run python -m producer.publish

consumer:
    uv run python -m app.consumer

api:
    uv run uvicorn app.api:app --host 127.0.0.1 --port 8000

test:
    uv run pytest -q

down:
    docker compose down -v
