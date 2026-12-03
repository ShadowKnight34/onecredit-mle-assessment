"""Run: uv run uvicorn app.api:app --host 127.0.0.1 --port 8000"""
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Query
from psycopg import OperationalError

from app.db import connect, initialize, recommendations

log = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    initialize()
    yield


app = FastAPI(title="OneCredit Similar Companies", version="1.0.0", lifespan=lifespan)


@app.get("/health")
def health():
    try:
        with connect() as conn:
            conn.execute("SELECT 1")
    except OperationalError as exc:
        log.warning("Database health check unavailable: %s", type(exc).__name__)
        raise HTTPException(status_code=503, detail="Database unavailable") from exc
    return {"status": "ok"}


@app.get("/companies/{registration_number}/similar")
def similar(registration_number: str, limit: int = Query(default=5, ge=1, le=50)):
    try:
        with connect() as conn:
            results = recommendations(conn, registration_number, limit)
    except OperationalError as exc:
        log.warning("Similarity lookup unavailable: %s", type(exc).__name__)
        raise HTTPException(status_code=503, detail="Database unavailable") from exc
    if results is None:
        raise HTTPException(status_code=404, detail="Company not found or inactive")
    return {"registrationNumber": registration_number, "recommendations": results,
            "count": len(results)}
