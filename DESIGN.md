# Design: OneCredit Similar Companies

## System

The provided producer publishes persistent messages to the durable `company-events` queue in RabbitMQ. The Python consumer validates each event, optionally embeds the company's `natureOfBusiness` using the open-source `BAAI/bge-small-en-v1.5` CPU model (384 dimensions), and upserts a row in PostgreSQL with a pgvector embedding. FastAPI runs the nearest-neighbor query in Postgres using cosine distance (`<=>`), returning up to N active companies including their name, registration number, industry, state, description, and similarity score.

## Data correctness and assumptions

- `registrationNumber` is the company ID. `updatedAt` is a source timestamp and must include a timezone; newer events take precedence, even if events arrive out of order. Ties are treated as duplicates. This assumes equal-timestamp conflicting events do not require different ordering.
- RabbitMQ delivery is at least once. Each DB transaction commits **before** the RabbitMQ acknowledgement. Reprocessing after a crash is safe due to timestamp checks. The feed's `message_id` is logged for diagnostics, not used as the deduplication key; repeated publication can create new deliveries.
- The feed includes invalid JSON, `null`, invalid types, missing data, partial upserts, and strike-off events. Invalid events are logged and rejected without requeue (the queue is owned by the registry team and cannot have additional arguments). A production system should arrange a dedicated quarantine path or dead-letter handling with the registry team: dropping malformed events without replay is an explicit limitation.
- For a valid partial upsert, missing/null fields preserve previously known values. Missing embeddings are allowed so that companies without descriptions can still be stored and retrieved (though they cannot participate in semantic matches until a description exists). No fabricated company details are introduced.
- Strike-off creates or updates a tombstone (`is_active = false`), preventing stale older upserts from resurrecting a company. A genuinely newer reactivation event is accepted.
- A per-company PostgreSQL advisory transaction lock serializes updates of the same company, even if future workers are parallelized.
- Company similarity is defined by textual description, without strict industry or state filters. This is consistent with the assessment's first-version requirements. The source company and inactive companies are excluded.

## API and errors

`GET /companies/{registration_number}/similar?limit=5` returns JSON with `registrationNumber`, `recommendations`, and `count`. `limit` is 1 to 50. Unknown/inactive companies return HTTP 404. A known company with no vector or no neighbors returns HTTP 200 with an empty list. A PostgreSQL connection outage returns HTTP 503; other unexpected server errors are not swallowed. `GET /health` checks DB reachability.

## Scale to 10x

At roughly 20,000 companies, benchmark exact pgvector cosine search first, then consider HNSW on `embedding vector_cosine_ops` with query recall/latency measurements, tuned `ef_search`, and `ANALYZE`. Move CPU embedding behind a bounded job pool or batch worker, use backpressure/prefetch, pool DB connections, and monitor queue depth, retries, freshness lag, request p95, embedding failures, and recommendation quality. If extraction/embedding work gets much heavier, split ingestion from embedding and add outbox/job state for safe recovery.

## Testing

Unit tests cover event validation, invalid type handling, missing descriptions, strike-off events, timezones, and a feed audit over all 2,518 supplied lines. The feed audit identifies 76 malformed records; those cannot safely be treated as valid company updates. Manual end-to-end checks should verify the full 2,518-message replay, duplicates, stale updates, strike-off exclusion, 404/empty-list behavior, and sample semantic recommendations. Model download requires internet once. Performance measurements have not been conducted.

## Remaining work / limitations

- Add database-backed integration tests and CI against Docker services; document observed counts and performance after local testing.
- Add a poison-message quarantine system coordinated with the registry team; current rejection causes invalid messages to be lost from the queue, although each is logged.
- Add production-grade retry scheduling, graceful stop, metrics, structured logs, and authentication.
- Evaluate multilingual Malay-English semantic quality, including a labeled relevance dataset. Do not interpret cosine similarity as a calibrated probability.
- The CPU model is lazy-loaded on the first new description; that delivery may be slow due to downloading the model.
- This scaffold has not been run end-to-end against Docker within this environment. Validate locally before submission.

## AI-tool disclosure

ChatGPT (OpenAI) was used to help inspect the starter feed, explain requirements, draft initial implementation code, unit tests, and design documentation. I must personally review, run, debug, and understand the implementation before submitting it.
