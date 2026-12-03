"""PostgreSQL schema and operations. Similarity search executes in pgvector."""
import os

import psycopg
from pgvector.psycopg import register_vector

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://postgres:postgres@127.0.0.1:5433/companies")


def connect():
    conn = psycopg.connect(DATABASE_URL)
    register_vector(conn)
    return conn


def initialize() -> None:
    # CREATE EXTENSION must precede VECTOR column creation and registering types.
    with psycopg.connect(DATABASE_URL, autocommit=True) as conn:
        conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
        conn.execute("""CREATE TABLE IF NOT EXISTS companies (
            registration_number TEXT PRIMARY KEY,
            company_name TEXT,
            nature_of_business TEXT,
            industry TEXT,
            state TEXT,
            embedding VECTOR(384),
            is_active BOOLEAN NOT NULL DEFAULT TRUE,
            updated_at TIMESTAMPTZ NOT NULL
        )""")
        conn.execute("CREATE INDEX IF NOT EXISTS companies_active_idx ON companies (is_active)")
        # Exact vector search is sufficient for 2,000 records. Add HNSW at scale.


def get_company(conn, registration_number: str):
    return conn.execute("""SELECT registration_number, company_name, nature_of_business,
        industry, state, is_active, updated_at FROM companies WHERE registration_number = %s""",
        (registration_number,)).fetchone()


def apply_event(conn, event: dict, embed) -> str:
    """Idempotently apply an event. Commit happens before caller ACKs queue delivery."""
    reg = event["registrationNumber"]
    dt = event["updatedAt"]
    with conn.transaction():
        # A per-company transaction lock prevents older events racing newer ones
        # if consumer concurrency is increased in the future.
        conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", (reg,))
        existing = get_company(conn, reg)
        if existing and dt <= existing[6]:
            return "stale-or-duplicate"
        if event["type"] == "company-struck-off":
            conn.execute("""INSERT INTO companies
                (registration_number, is_active, updated_at) VALUES (%s, FALSE, %s)
                ON CONFLICT (registration_number) DO UPDATE
                SET is_active = FALSE, updated_at = EXCLUDED.updated_at""", (reg, dt))
            return "struck-off"
        data = event["data"]
        # Preserve fields not supplied in partial updates. Don't invent names.
        name = data["companyName"] if data["companyName"] is not None else (existing[1] if existing else None)
        description = data["natureOfBusiness"] if data["natureOfBusiness"] is not None else (existing[2] if existing else None)
        industry = data["industry"] if data["industry"] is not None else (existing[3] if existing else None)
        state = data["state"] if data["state"] is not None else (existing[4] if existing else None)
        description_changed = not existing or description != existing[2]
        vector = embed(description) if description_changed and description else None
        if existing and not description_changed:
            conn.execute("""UPDATE companies SET company_name=%s, nature_of_business=%s,
                industry=%s, state=%s, is_active=TRUE, updated_at=%s
                WHERE registration_number=%s""", (name, description, industry, state, dt, reg))
        else:
            conn.execute("""INSERT INTO companies (registration_number, company_name,
                nature_of_business, industry, state, embedding, is_active, updated_at)
                VALUES (%s, %s, %s, %s, %s, %s, TRUE, %s)
                ON CONFLICT (registration_number) DO UPDATE SET
                company_name=EXCLUDED.company_name,
                nature_of_business=EXCLUDED.nature_of_business,
                industry=EXCLUDED.industry, state=EXCLUDED.state,
                embedding=EXCLUDED.embedding, is_active=TRUE,
                updated_at=EXCLUDED.updated_at""",
                (reg, name, description, industry, state, vector, dt))
    return "updated"


def recommendations(conn, registration_number: str, limit: int):
    source = get_company(conn, registration_number)
    if not source or not source[5]:
        return None
    # SQL sorts by cosine distance (<=>), excluding self, inactive companies,
    # and missing vectors. No vectors are loaded into Python for ranking.
    rows = conn.execute("""SELECT c.registration_number, c.company_name,
        c.nature_of_business, c.industry, c.state,
        ROUND((1 - (c.embedding <=> s.embedding))::numeric, 4) AS similarity
        FROM companies s JOIN companies c
          ON c.registration_number <> s.registration_number
        WHERE s.registration_number = %s AND s.is_active = TRUE
          AND s.embedding IS NOT NULL AND c.embedding IS NOT NULL
          AND c.is_active = TRUE
        ORDER BY c.embedding <=> s.embedding, c.registration_number
        LIMIT %s""", (registration_number, limit)).fetchall()
    return [{"registrationNumber": r[0], "companyName": r[1],
             "natureOfBusiness": r[2], "industry": r[3], "state": r[4],
             "similarity": float(r[5])} for r in rows]
