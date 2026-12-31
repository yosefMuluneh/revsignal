# Project Log and Decisions

## 2026-12-31 — Research run discovery API

**Change:** Added a lightweight research-run history endpoint at `GET /api/v1/research-runs/summary`. It supports status and company-name filters, bounded pagination, total-result metadata, and per-run source/evidence/signal counts. The endpoint returns run metadata only; it does not load or serialize evidence text, source records, or signal payloads.

**Reason:** The existing collection endpoint returns complete research-run detail records. That is useful for inspection but inefficient for a history view as evidence volume grows. A separate summary contract preserves compatibility while giving the product UI an efficient discovery surface.

**Implementation decisions:**
- Keep the existing collection and detail endpoints unchanged.
- Use correlated count subqueries so the summary query does not eager-load evidence, sources, or signals.
- Keep pagination deterministic using `started_at` and the run ID as a tie-breaker.
- Validate status values against the persisted run lifecycle.
- Preserve the existing synchronous execution model; durable background execution remains an M2 concern.

**Verification:** Added API tests for filtering, pagination, aggregate counts, lightweight response shape, empty results, and invalid statuses. Local test execution is pending; run the backend lint, format, and test commands before merge.

**Decision:** Implementation is ready for local verification on `feature/research-run-discovery`. Do not merge until local checks pass.

This is the durable record of project decisions and plan adjustments. Add newest entries at the top. Do not silently change the roadmap.

## 2026-12-30 — Research and signal recovery implementation

**Change:** Selectively recovered the research engine and deterministic signal extractor on a new branch created from secure main. Added PostgreSQL migrations, source/evidence/signal persistence, research API endpoints, failure-state handling, and CI integration tests. Added dependency audits and a controlled history-rewrite script.

**Implementation decisions:**
- Keep the current research endpoint synchronous for this foundation milestone; durable queue/worker execution belongs to M2.
- Preserve deterministic signal extraction as an explainable baseline; signals remain candidate events, not verified claims.
- Store exact evidence quotes and offsets; prefer full article evidence over a duplicate search snippet.
- Use PostgreSQL as the system of record and test migrations from an empty PostgreSQL 16 database.
- Use nested transactions to tolerate concurrent insertion of the same canonical source URL.
- Keep provider HTTP calls bounded and do not inherit arbitrary process proxy settings.
- Reject non-public article-fetch destinations and revalidate redirects; deployment egress controls remain defense in depth.
- Add database checks for run status, signal category/polarity, source authority, confidence range, and evidence offsets.

**Verification evidence:** Latest CI passed Ruff, Ruff formatting, fresh PostgreSQL 16 migrations, and 87 pytest tests (4 warnings). npm audit passed. pip-audit reported no known vulnerabilities after upgrading pytest to >=9.0.3,<10.0 to address PYSEC-2026-1845. The isolated history-rewrite fixture passed.

**Security note:** The unsafe loader exists in commit `8a2e...` in main ancestry, but it is distinct from PR #7's recorded head/merge commit. The inspected main/PR8/PR9 CI runs failed backend lint before tests; their frontend builds failed at `atob()` before remote fetch/eval. No inspected CI run proves the remote payload executed. Local/deployment execution remains unknown. History rewriting, GitHub pull-ref cleanup, and historical secret review remain necessary.

**Decision:** Accepted. PR #12 was squash-merged into main as commit `6aabf65311fe47ffe2e74ec6076995c162ff0385` after all CI checks passed. Local verification remains.

This is the durable record of project decisions and plan adjustments. Add newest entries at the top. Do not silently change the roadmap.

## 2026-12-30 — Security baseline verified; flagship direction established

**Change:** Confirmed PR #10 is merged into `main` and that the merge commit is the current `main` head. Latest GitHub Actions CI run on that commit passed. Established the product direction as a flagship hybrid market-intelligence and revenue-intelligence platform, with Next.js as the target frontend.

**Reason:** The previous Vite placeholder and generic revenue-agent framing did not express the desired product experience or the depth of agent engineering. The historical research/signal branches also predate the security cleanup and must not be merged unchanged.

**Decision:** Accepted.

**Implementation direction:**
- Product: Autonomous Market & Revenue Intelligence Platform.
- Core principle: research first, verify evidence, reason over verified information, recommend actionable opportunities.
- Backend: FastAPI modular monolith, PostgreSQL system of record, Redis-backed worker process, LangGraph bounded orchestration.
- Frontend: Next.js App Router with a premium enterprise intelligence workstation.
- Agent design: one inspectable graph with typed state, allowlisted tools, explicit budgets, checkpointing, and human review for external actions.
- Observability/evaluation: OpenTelemetry, LangSmith, and a versioned evaluation suite.
- Infrastructure: managed PostgreSQL/Redis and separate web/API/worker processes; no microservices or Kubernetes in the initial release.

**Security findings:**
- PR #10 merged as commit `d6648756de71b4dee57174923e0b9a15637b09e8`.
- Main tree does not contain root `.env`, `frontend/init`, or `backend/app/utils/session.py`.
- Current `.gitignore` ignores `.env` and `.env.*`, with `.env.example` explicitly allowed.
- PR #8 and PR #9 were closed as superseded. Their useful research and signal code was selectively recovered on `feature/research-foundation-recovery`. The five stale branch refs were force-reset to secure `main`, so their branch trees no longer expose the unsafe loader. Their names have not been deleted; the connector currently provides no branch-delete operation. Their historical trees include the removed `backend/app/utils/session.py`; do not merge either branch wholesale.
- Branch protection/rulesets are not configured.
- The Git ancestry still contains the original unsafe loader code in commit `8a2e...`. This commit is distinct from PR #7's recorded clean head and merge commit. The inspected CI runs did not reach backend tests; frontend builds failed at `atob()` before the remote fetch/eval path. Remote payload execution is not established. Local/deployment execution and historical secret exposure remain unknown. Full history rewriting, all-object secret scanning, and credential review remain outstanding.

## 2026-12-17 — Project restart and governance

**Change:** Start RevSignal as a clean implementation in `yosefMuluneh/revsignal`; do not restore old repository code.

**Reason:** Previous repository was deleted after an issue. A clean baseline reduces the chance of carrying forward compromised, obsolete, or poorly understood code.

**Decision:** Accepted.

**Working agreement**
- `main` remains the stable branch.
- Work happens on one feature branch per stage or clearly bounded slice.
- Assistant implements and pushes; user pulls and verifies locally.
- Merge only after user confirmation.
- Keep a GitHub issue for each meaningful unit of work.
- Keep this log and `ROADMAP.md` current.
- No deployment until the product has a verified release candidate.

## Architecture decisions

See [docs/ARCHITECTURE.md](ARCHITECTURE.md) for the current target architecture and explicit decision table. Update this log whenever a decision changes or an implementation choice is finalized.
