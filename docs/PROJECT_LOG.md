# Project Log and Decisions

## 2026-12-31 — Durable research job foundation (M2)

**Change:** Replaced synchronous HTTP research execution with HTTP 202 acceptance, PostgreSQL-backed transactional outbox records, Redis/RQ dispatch, and a separate worker entrypoint. The existing research service now supports execution of an already-persisted run. Added bounded RQ retries, duplicate-delivery gating, terminal failure recording, and local Redis Compose infrastructure.

**Reliability decisions:**
- ResearchRun and ResearchJobOutbox are committed in one database transaction; the API never depends on Redis availability to accept a valid run.
- A separate dispatcher polls pending outbox rows, locks rows with skip-locked semantics, and publishes stable `research-{run_id}` job IDs.
- If Redis enqueue succeeds but the dispatcher transaction fails, the next cycle fetches the same retained RQ job instead of publishing another copy.
- Worker execution claims pending/retrying rows using a conditional UPDATE. Failed attempts remain retrying until RQ exhausts its bounded retries; duplicate deliveries observing running or terminal states return without re-running research.
- RQ retries unexpected worker exceptions twice with bounded intervals. The terminal callback stores a generic error rather than leaking provider responses or credentials.
- Existing synchronous service entrypoint remains for deterministic service-level tests; the HTTP API uses only the asynchronous path.

**Operational commands:**
- Start infrastructure: `docker compose up -d db redis`
- Apply migration: `cd backend && uv run alembic upgrade head`
- API: `uv run uvicorn app.main:app --reload`
- Dispatcher: `uv run python -m app.workers.dispatcher`
- Worker: `uv run python -m app.workers.worker`

**Retry-state correction (2027-01-01):** Added the non-terminal `retrying` state. A failed worker attempt now persists `retrying` with no `completed_at`, allowing the next RQ delivery to claim the run. Only the RQ terminal failure callback changes an exhausted run to `failed`. Added service and worker regression tests for repeated attempts and terminal exhaustion. The migration extends the research-run status constraint.

## 2026-12-31 — Research run discovery API

**Change:** Added a lightweight research-run history endpoint at `GET /api/v1/research-runs/summary`. It supports status and company-name filters, bounded pagination, total-result metadata, and per-run source/evidence/signal counts. The endpoint returns run metadata only; it does not load or serialize evidence text, source records, or signal payloads.

**Reason:** The existing collection endpoint returns complete research-run detail records. That is useful for inspection but inefficient for a history view as evidence volume grows. A separate summary contract preserves compatibility while giving the product UI an efficient discovery surface.

**Implementation decisions:** Keep detail endpoints, correlated count subqueries, deterministic ordering, and exact status filtering. Durable background execution is now implemented on the M2 branch.

**Verification:** PR #13 local backend checks passed (90 passed, 1 skipped); merge CI passed.

This is the durable record of project decisions and plan adjustments. Add newest entries at the top. Do not silently change the roadmap.

## 2026-12-30 — Research and signal recovery implementation

**Change:** Selectively recovered the research engine and deterministic signal extractor on a new branch created from secure main. Added PostgreSQL migrations, source/evidence/signal persistence, research API endpoints, failure-state handling, and CI integration tests. Added dependency audits and a controlled history-rewrite script.

**Implementation decisions:** Keep deterministic signal extraction as an explainable baseline; store exact evidence quotes and offsets; use PostgreSQL as system of record; bound provider HTTP calls and article retrieval; reject non-public article-fetch destinations and revalidate redirects; preserve concurrent source insert safety with nested transactions.

**Security note:** Historical unsafe loader execution remains unproven. Inspected CI runs failed before reaching the remote payload execution path; local/deployment execution remains unknown. The original history backup remains available for audit.

**Decision:** Accepted. PR #12 was squash-merged after CI passed.

## 2026-12-30 — Security baseline verified; flagship direction established

**Change:** Established RevSignal as a modular-monolith market/revenue intelligence product with FastAPI, PostgreSQL, Redis-backed workers, bounded LangGraph orchestration, and a Next.js target frontend. Unsafe historical loader paths were removed from reachable main history and a narrow Gitleaks false-positive exception documented.

**Security findings:** The historical loader was removed from the rewritten main history; GitHub-managed PR refs #8 and #9 remained and were escalated to GitHub Support. No inspected CI run proves the remote payload executed. Local/deployment execution and historical secret exposure remain unknown.

## 2026-12-17 — Project restart and governance

**Change:** Start RevSignal as a clean implementation in `yosefMuluneh/revsignal`; do not restore old repository code.

**Working agreement**
- `main` remains the stable branch.
- Work happens on one feature branch per stage or bounded slice.
- Assistant implements and pushes; user pulls and verifies locally.
- Merge only after user confirmation.
- Keep project log and roadmap current.

See [docs/ARCHITECTURE.md](ARCHITECTURE.md) for target architecture and decisions.
