# RevSignal Roadmap

> **Product:** Autonomous Market & Revenue Intelligence Platform  
> **Positioning:** Hybrid market intelligence + revenue intelligence  
> **Ambition:** Flagship, production-minded AI/agent engineering project  
> **Current milestone:** M2 durable execution and agent orchestration in progress  
> **Canonical design:** [Product Vision](docs/PRODUCT_VISION.md) · [Architecture](docs/ARCHITECTURE.md)

## Product objective

Build an auditable intelligence platform that researches companies, competitors, markets, and industries; verifies evidence; extracts meaningful business signals; develops commercial opportunity hypotheses; and produces actionable reports with transparent provenance.

The product is not a generic chatbot. **Research first, verify evidence, reason over verified information, recommend actionable opportunities.**

## Delivery principles

- One milestone and focused PR at a time.
- Start every implementation branch from the latest secure `main`.
- Never merge historical branches wholesale when they predate a security fix.
- User pulls and verifies locally before merge.
- Keep this roadmap, architecture, and project log current.
- No production deployment until the release criteria are met.
- Every PR must include scope, tests, security implications, and remaining limitations.

## Milestones

### M0 — Repository security recovery

**Status: Complete (follow-up audit remains).**

- [x] Remove obfuscated frontend initialization.
- [x] Remove remote JavaScript download + `eval` from Vite config.
- [x] Remove backend Ethereum-transaction JavaScript loader and unsafe startup imports.
- [x] Remove tracked root `.env` placeholder and ignore `.env` / `.env.*`, preserving `.env.example`.
- [x] Merge [PR #10](https://github.com/yosefMuluneh/revsignal/pull/10) into `main`.
- [x] Confirm latest CI run on merged `main` passed.
- [ ] Complete a full Git history rewrite and all-object secret scan; remove unsafe blobs from reachable history.
- [ ] Delete stale branch refs after recovery (branch refs currently reset to secure `main`).
- [ ] Complete local security checks and dependency review.
- [ ] Review historical exposure: inspect local/deployment execution and rotate credentials that may have been present; inspected CI logs do not prove remote payload execution.
- [ ] Add repository branch protection / required checks when available.

**Exit status:** the security cleanup is merged and current `main` is the safe starting baseline for new work. This is not a claim that every historical commit or old feature branch is safe.

### M1 — Research and signal foundation

**Status: Implemented baseline.** PRs #12 and #13 are merged, followed by PR #14's durable asynchronous run API. The main branch now contains research retrieval, evidence provenance, deterministic candidate-signal extraction, run summaries/detail APIs, migrations, and PostgreSQL integration coverage. Tenant/workspace ownership remains deferred to M6.

Recover the useful research and deterministic signal work from PRs #8 and #9, but reconstruct it on a fresh branch from secure `main`. Do not merge either historical PR as-is.

**PR A — Research engine recovery**
- Port search provider abstraction and Serper adapter.
- Port diversified research queries, ranking, URL normalization, and deduplication.
- Port bounded article retrieval with SSRF defenses and extraction diagnostics.
- Persist research runs, sources, run-source links, and source-linked evidence.
- Reconcile migrations, configuration, Docker Compose, and CI with secure `main`.
- Remove any unsafe legacy loader or startup behavior; preserve the security fix.

**PR B — Signal intelligence**
- Port deterministic event extraction as an explainable baseline.
- Support product launches, partnerships, customer wins, investment, expansion, capacity, and financial performance.
- Preserve exact evidence quotes, source links, offsets, extraction method, and heuristic confidence semantics.
- Test deduplication, article-vs-snippet precedence, polarity, and failure handling.
- Keep candidate signals distinct from verified facts.

**PR C — Domain and API hardening**
- Normalize API schemas and error contracts.
- Add pagination, filtering, and stable resource identifiers.
- Establish organization/workspace ownership boundaries before multi-user functionality.
- Add PostgreSQL integration tests and migration-from-empty-database coverage.
- Ensure provider failures produce explicit partial/failure states without corrupting persisted records.

**PR D — Documentation and release verification**
- Update architecture, development setup, project log, and roadmap.
- Run backend lint/tests and frontend checks.
- Verify migrations from a clean database and an end-to-end research run.
- Record known limitations and test evidence in the PR.

**M1 acceptance criteria**
- Secure `main` remains the base; no unsafe loader is reintroduced.
- Research runs persist with clear lifecycle states.
- Sources are normalized and deduplicated.
- Evidence is traceable to its source and extraction provenance.
- Signals link to exact supporting evidence and are labelled as candidates.
- Provider and page-fetch failures are bounded and observable.
- Migrations work from an empty PostgreSQL database.
- Unit and PostgreSQL integration tests cover normal, partial, and failed runs.
- CI runs the relevant backend and frontend checks.
- Docs describe actual behavior, not future promises.

### M2 — Durable execution and agent orchestration

**Status: In progress.** PR #14 implements the durable execution baseline: Redis/RQ dispatch, separate workers, retry lifecycle, transactional outbox, and recoverable execution leases.

- [x] Add Redis-backed job dispatch and independently running Python workers.
- [ ] Implement typed LangGraph state and a single orchestrated research graph (active work: [issue #17](https://github.com/yosefMuluneh/revsignal/issues/17)).
- [ ] Expand the graph with evidence extraction, verification, sufficiency checks, targeted follow-up, and synthesis nodes.
- [ ] Persist graph checkpoints in PostgreSQL and recover graph state across worker restarts.
- [ ] Add cancellation, idempotency, retries, recovery, and explicit end-to-end runtime/spend budgets.
- [x] Persist lifecycle and graph-step events in PostgreSQL and stream run updates through SSE ([PR #16](https://github.com/yosefMuluneh/revsignal/pull/16)).
- [x] Add event replay/reconnect semantics and lifecycle coverage ([issue #15](https://github.com/yosefMuluneh/revsignal/issues/15)).

**Exit criteria:** interrupted jobs recover safely; execution is bounded, inspectable, and reproducible.

### M3 — Intelligence and opportunity generation

- Introduce atomic claims with support, contradiction, and verification status.
- Add source corroboration, entity resolution, and uncertainty handling.
- Generate company/market briefs and time-aware signal summaries.
- Generate prioritized opportunity hypotheses with evidence, rationale, and confidence semantics.
- Draft relevant outreach for human review only.
- Validate structured outputs and reject or qualify unsupported assertions.

**Exit criteria:** every material report claim is traceable; fact, candidate signal, and inference are distinct.

### M4 — Next.js product application

Replace the current Vite placeholder with a Next.js App Router application.

- Build the premium Intelligence Command Center.
- Build Research Workspace and research history.
- Build Agent Control Room driven by real execution events.
- Build Evidence Explorer and source provenance views.
- Build Signal Intelligence, Opportunity Intelligence, and Reports.
- Add responsive layouts, accessible components, useful empty/loading/error states, and real charts.
- Use React Flow for real agent graph state and Recharts for actual metrics.

**Exit criteria:** a user can complete the core research-to-report workflow from the UI without API docs or database access.

### M5 — Evaluation and observability

- Add a versioned evaluation dataset for research quality, evidence grounding, signal extraction, opportunity relevance, and abstention.
- Add deterministic graders and model-based evaluation where appropriate.
- Track model/prompt/tool/graph versions, latency, token usage, estimated cost, retries, and failure rates.
- Integrate OpenTelemetry and LangSmith tracing.
- Add regression thresholds and CI evaluation gates for stable cases.

**Exit criteria:** quality regressions are measurable and visible; run traces explain behavior and cost.

### M6 — Multi-tenant security and production release

- Implement authentication, authorization, workspace membership, and tenant isolation.
- Add rate limits, request-size limits, secret management, audit trails, and retention policies.
- Harden web retrieval egress and provider boundaries.
- Add backups, migration/release procedures, health checks, monitoring, and operational runbooks.
- Deploy web, API, worker, PostgreSQL, and Redis using a simple managed topology.
- Complete security review, evaluation gates, and production smoke tests.

**Exit criteria:** release candidate passes tenant-isolation tests, security checks, evaluation thresholds, and deployment smoke tests.

## Current repository reality

- `main` contains the research engine, evidence provenance, deterministic candidate signals, run discovery APIs, and durable asynchronous execution through PR #14.
- PR #14 merged as `55a2cc8cf3179ec5edf26b36ad4f809191589d36`.
- PR #16 merged as `41be7cda5c44b320409b29c4c5fcde5fad995127`; persisted lifecycle events and replayable SSE are now implemented.
- Issue #17 tracks the active bounded LangGraph orchestration slice; graph checkpoints and cancellation remain future M2 work.
- The current frontend remains a Vite + React placeholder. Next.js migration remains scheduled for M4.
- M2 is not complete: the initial typed LangGraph planner/policy/retrieval slice is under review in PR #18; PostgreSQL graph checkpointing, cancellation, verification/sufficiency/follow-up/synthesis nodes, and end-to-end runtime/spend budgets remain.
- M0 historical security follow-up remains tracked separately; do not interpret the current safe working tree as proof that every historical object or external environment was safe.

## Definition of done for every PR

- Scope matches the active milestone.
- Branch starts from current secure `main` (or the explicitly documented predecessor PR).
- No secrets, generated artifacts, remote code loaders, or unrelated changes.
- Tests and relevant quality checks pass.
- Migrations and configuration are documented.
- Security boundaries and failure paths are tested.
- PR describes behavior, verification commands, and known limitations.
- User verifies locally before merge.

## Progress tracker

| Milestone | Status |
|---|---|
| M0 — Security recovery | Current tree clean; historical loader remains in ancestry; no inspected CI run proves payload execution; history purge and exposure review remain |
| M1 — Research and signal foundation | Implemented baseline — research, evidence, signals, run discovery and asynchronous run API merged |
| M2 — Durable agent execution | In progress — durable queue, worker recovery, persisted events and SSE merged; typed LangGraph orchestration/checkpointing/cancellation in progress |
| M3 — Intelligence and opportunities | Planned |
| M4 — Next.js product application | Planned |
| M5 — Evaluation and observability | Planned |
| M6 — Multi-tenant security and release | Planned |

## GitHub issue tracker

- [M0 security follow-up](https://github.com/yosefMuluneh/revsignal/issues)
- [Stage 1 foundation](https://github.com/yosefMuluneh/revsignal/issues/1)
- [Research engine](https://github.com/yosefMuluneh/revsignal/issues/2)
- [Bounded LangGraph agent](https://github.com/yosefMuluneh/revsignal/issues/3)
- [M2 typed LangGraph orchestration](https://github.com/yosefMuluneh/revsignal/issues/17)
- [M2 PostgreSQL graph checkpointing and cancellation](https://github.com/yosefMuluneh/revsignal/issues/19)
- [Intelligence generation](https://github.com/yosefMuluneh/revsignal/issues/4)
- [Product experience](https://github.com/yosefMuluneh/revsignal/issues/5)
- [Production hardening](https://github.com/yosefMuluneh/revsignal/issues/6)
