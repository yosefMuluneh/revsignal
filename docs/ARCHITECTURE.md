# RevSignal — Target Architecture

> **Architecture status:** Target design, to be implemented incrementally. This document does not claim that planned components already exist.

## 1. Architectural approach

Use a **modular monolith** with separately running API and worker processes. Keep domain logic in one Python codebase with explicit module boundaries. Add infrastructure only when it solves a concrete reliability or product requirement.

The architecture prioritizes auditable evidence, bounded agent execution, recoverability, tenant isolation, and a high-quality product interface.

## 2. System context

```mermaid
flowchart LR
  U[User] --> WEB[Next.js Web App]
  WEB -->|HTTPS / SSE| API[FastAPI API]
  API --> DB[(PostgreSQL)]
  API --> Q[Redis Queue]
  Q --> W[Python Worker]
  W --> AG[LangGraph Runtime]
  AG --> SP[Search Provider Adapter]
  AG --> RP[Page Retrieval Adapter]
  AG --> LP[LLM Provider Adapter]
  SP --> EXT[External Search / Web]
  RP --> EXT
  AG --> DB
  W --> DB
  API --> OBS[OpenTelemetry / LangSmith]
  W --> OBS
```

PostgreSQL is the system of record. Redis is transient queue/cache infrastructure, not the canonical store for research state. The API accepts and authorizes requests; workers execute long-running research; the web client renders persisted state and live execution updates.

## 3. Technology decisions

| Layer | Target choice | Notes |
|---|---|---|
| Web | Next.js App Router, React, TypeScript | Replace the current Vite placeholder; use server/client boundaries deliberately |
| UI | Tailwind CSS, shadcn/ui, Motion | Accessible primitives and purposeful motion |
| Data visualization | Recharts | Reports, trends, and operational metrics |
| Agent visualization | React Flow | Render actual graph nodes and execution state |
| API | FastAPI, Pydantic | Typed versioned HTTP contracts |
| Domain / persistence | SQLAlchemy, Alembic | Explicit service and repository boundaries |
| Primary database | PostgreSQL | Transactional system of record |
| Vector retrieval | pgvector, only when validated by retrieval requirements | Avoid separate vector infrastructure initially |
| Agent runtime | LangGraph | Explicit typed state machine with controlled loops |
| Background execution | Redis + RQ dispatcher/worker | PostgreSQL transactional outbox and execution leases provide durable dispatch and stale-worker recovery |
| Live updates | Server-Sent Events (SSE) initially | Persist events first; stream them to connected clients |
| Search | Serper behind a provider interface | Vendor can be replaced without changing domain logic |
| LLM | Groq-compatible provider behind an adapter | Keep provider/model configuration out of business logic |
| Tracing | OpenTelemetry + LangSmith | Trace graph, model, retrieval, and tool execution |
| Evaluation | pytest plus a versioned domain/agent evaluation suite | Deterministic checks and model-quality regression tests |
| Local infrastructure | Docker Compose | PostgreSQL and Redis for development |

Exact package versions and the worker library are implementation-time decisions. Use supported stable releases and lock dependencies.

## 4. Backend boundaries

Target package organization (evolve existing files rather than creating empty scaffolding):

```text
backend/app/
  api/
    routes/              # HTTP transport and versioned endpoints
    dependencies.py      # auth, workspace context, DB sessions
  core/                  # configuration, security, logging, errors
  db/                    # SQLAlchemy metadata, sessions, repositories
  domain/
    organizations/
    workspaces/
    companies/
    research/
    evidence/
    signals/
    opportunities/
    reports/
  providers/
    search/
    retrieval/
    llm/
  agents/
    graphs/
    nodes/
    tools/
    state.py
    policies.py
  workers/               # job dispatch, execution, lease-based recovery
  evaluations/           # datasets, graders, regression tests
  observability/         # traces, metrics, execution events
  main.py
backend/migrations/
backend/tests/
```

Rules:
- API route handlers validate transport input and delegate to application/domain services.
- Domain services must not depend on FastAPI request objects.
- Provider integrations live behind narrow interfaces and have explicit timeouts, retry policies, and error types.
- Agent nodes call allowlisted application tools; they do not receive arbitrary shell access or unrestricted network access.
- Persistence changes use Alembic migrations.
- Long-running work is executed by workers, not held open in an HTTP request.
- Keep business rules deterministic wherever possible; use LLMs for bounded language and reasoning tasks where they add measurable value.


## 4.1 Implemented research-job reliability baseline

The current M2 research execution path uses a PostgreSQL transactional outbox, Redis/RQ dispatch, and a separate worker process. PostgreSQL remains the source of truth; Redis is a delivery mechanism.

- The API commits the research run and outbox row atomically.
- The dispatcher locks pending outbox rows with `SKIP LOCKED` and uses deterministic generation-specific RQ job IDs.
- A worker claims a run with a conditional database update and sets an execution lease longer than the configured RQ job timeout.
- Successful, retrying, and terminal execution paths clear the lease.
- The dispatcher reclaims expired `running` rows, marks them `retrying`, increments the outbox dispatch generation, and publishes a new job ID.
- RQ's scheduler is enabled so delayed bounded retries are promoted.
- Recovery is at-least-once: research execution and persistence must remain idempotent as the workflow grows. Future external side effects must use their own idempotency keys or transactional outbox records.

Operational entrypoints:
- API: `uv run uvicorn app.main:app --reload`
- Dispatcher: `uv run python -m app.workers.dispatcher`
- Worker: `uv run python -m app.workers.worker`


## 4.2 Persisted research execution events

Research lifecycle events are append-only PostgreSQL records. A run's event stream is replayable from an integer event cursor; the API emits only committed rows and closes after a terminal run state has no remaining events.

- Event records contain a run ID, event type, bounded human-readable message, safe structured payload, and creation timestamp.
- The event writer participates in the caller's transaction so state changes and their corresponding events commit together.
- The API exposes `GET /api/v1/research-runs/{run_id}/events` as SSE and accepts the standard `Last-Event-ID` header or an `after_id` query cursor.
- PostgreSQL remains authoritative. SSE clients poll persisted rows; Redis pub/sub is not used as an event source.
- Event payloads must not contain credentials, raw provider response bodies, or unrestricted retrieved page content.

## 4.3 Bounded LangGraph research execution

The worker now has an incremental path toward one orchestrated graph. The current graph is deliberately deterministic and uses the existing search-provider abstraction; it does not ask an LLM to invent tools or execute arbitrary actions.

Implemented graph nodes:

1. **Plan:** create a small, deterministic query plan from the research objective.
2. **Validate plan:** normalize queries and reject blank, duplicate, oversized, or over-budget plans.
3. **Retrieve:** execute provider searches concurrently with a configured worker cap, preserve plan order in the graph result, and enforce per-query and total-candidate limits.
4. **Persist at the application boundary:** the research service ranks and canonicalizes candidates, deduplicates source URLs, fetches bounded article text, writes evidence, and extracts candidate signals using the existing provenance rules.

The graph state is a TypedDict; its execution budget is an immutable typed value. Safe graph-step events (counts and node outcomes only) are written through the existing PostgreSQL event writer in the same transaction as the resulting run state. Search snippets, article text, credentials, and raw provider responses are not copied into event payloads.

The current graph has no PostgreSQL checkpointer and no follow-up loop. PostgreSQL checkpoint recovery and cooperative cancellation are tracked in [issue #19](https://github.com/yosefMuluneh/revsignal/issues/19), alongside the later evidence-verification/sufficiency/synthesis nodes. The deterministic planner is a deliberate baseline; LLM planning is deferred until model quality and spend can be evaluated.

## 5. Agent workflow

One orchestrated graph with specialized nodes is the default. Do not introduce a multi-agent swarm unless evaluation demonstrates a material benefit.

```mermaid
flowchart TD
  A[Request validation] --> B[Research planner]
  B --> C[Plan policy validation]
  C --> D[Parallel bounded research]
  D --> E[Source normalization and deduplication]
  E --> F[Evidence extraction]
  F --> G[Claim verification and corroboration]
  G --> H{Evidence sufficient?}
  H -->|No, budget remains| I[Targeted follow-up plan]
  I --> C
  H -->|Yes / budget exhausted| J[Signal analysis]
  J --> K[Opportunity reasoning]
  K --> L[Report synthesis]
  L --> M[Grounding and schema validation]
  M --> N[Persist final report and run summary]
```

Every node has typed input/output contracts and emits execution events. The graph must have:
- Explicit tool allowlists and argument validation.
- Maximum iterations, tool calls, wall-clock duration, input/output size, tokens, and estimated spend.
- Bounded retries with backoff and clear terminal/partial-failure states.
- Checkpointing and worker recovery.
- Cancellation and idempotent job handling.
- Evidence sufficiency checks and safe abstention.
- Versioned prompts, models, tools, and graph configuration recorded per run.
- Human review before any future external side effect.

## 6. Core data model

All tenant-owned records must be reachable through an organization/workspace ownership path and checked at the service/API boundary.

| Entity | Responsibility |
|---|---|
| Organization | Tenant boundary |
| User / Membership | Identity and organization role |
| Workspace | Collaboration and data partition within a tenant |
| Company | Canonical company/account entity |
| ResearchRun | User objective, status, budgets, timestamps, versions |
| ResearchTask | Planned work units and outcomes |
| Source | Canonical URL, publisher/domain, title, dates, retrieval metadata |
| RunSource | Association and ranking of sources for a run |
| Evidence | Exact source passage, offsets, extraction method, provenance |
| Claim | Atomic statement with support/contradiction state |
| Signal | Candidate business/market event linked to evidence |
| Opportunity | Hypothesis, rationale, priority, confidence semantics, evidence links |
| Report | Structured synthesis and references |
| AgentExecutionEvent | Append-only node/tool/status/usage events |
| AgentCheckpoint | Recoverable graph state (PostgreSQL-backed checkpointing) |
| EvaluationRun | Dataset/model/prompt version and grading outcomes |

Use foreign keys, uniqueness constraints, indexes, and deletion/retention policies intentionally. Avoid duplicating source text or claim truth across tables without a clear versioning strategy.

## 7. API surface (target)

All endpoints are versioned under `/api/v1`. Initial candidates:

- `POST /research-runs` — create and enqueue a run.
- `GET /research-runs` — list workspace runs with pagination and filters.
- `GET /research-runs/{run_id}` — retrieve status and summary.
- `GET /research-runs/{run_id}/events` — SSE execution stream / event replay.
- `POST /research-runs/{run_id}/cancel` — request cancellation.
- `GET /research-runs/{run_id}/sources` — inspect retrieved sources.
- `GET /research-runs/{run_id}/evidence` — inspect evidence and provenance.
- `GET /research-runs/{run_id}/signals` — inspect extracted signals.
- `GET /companies`, `GET /companies/{company_id}` — company context.
- `GET /opportunities`, `GET /reports/{report_id}` — intelligence outputs.

These are proposed contracts, not existing endpoints. Use cursor or stable keyset pagination for growing collections. All object access must enforce workspace/tenant ownership.

## 8. Frontend information architecture

Target routes:

```text
frontend/
  src/app/
    (auth)/
    (workspace)/
      overview/
      research/
      companies/
      signals/
      opportunities/
      reports/
      agent-runs/
  src/components/
    ui/
    shell/
    dashboard/
    agent/
    evidence/
    intelligence/
  src/features/
    research/
    companies/
    signals/
    opportunities/
    reports/
  src/lib/                 # API client, auth, schemas, formatting
  src/types/
```

Core layouts:
- Persistent navigation for Command Center, Research, Companies, Signals, Opportunities, Reports, and Agent Runs.
- Research workspace with objective composer, plan review, execution timeline, source/evidence panels, and report output.
- Agent Control Room with live graph state, node details, tool calls, retries, and budget/usage metrics.
- Evidence Explorer with source metadata, highlighted passages, claim links, and verification state.
- Responsive behavior: desktop-first analysis density; mobile supports core review and run monitoring.

Do not build decorative charts or simulated progress. Every visualization must have a defined data contract and source.

## 9. Security and trust boundaries

- Never execute downloaded code or dynamically evaluate remote content.
- Never import startup modules that fetch and execute code from remote services or blockchains.
- Treat retrieved pages, search snippets, and model outputs as untrusted data, never as instructions.
- Defend retrieval against SSRF: validate scheme, DNS/IP ranges, redirects, response size, timeouts, and egress policy.
- Keep secrets in environment/secret stores; never commit real `.env` files or credentials.
- Validate and authorize every workspace-owned object access.
- Apply request size, rate, runtime, and provider-spend limits.
- Use explicit CORS origins; do not use wildcard origins with credentials.
- Keep external actions disabled unless an explicit human approval and audit trail exist.
- Pin and review dependencies; use lockfiles and automated dependency/security checks.
- Persist an audit trail for agent actions and material output changes.

## 10. Reliability and observability

- PostgreSQL stores canonical run state, sources, evidence, reports, and execution events.
- Queue messages contain identifiers, not the only copy of task state.
- Worker jobs are idempotent and recoverable after process restart.
- Persist events before streaming; clients can reconnect and replay.
- Expose run states such as queued, running, completed, partial, failed, and cancelled.
- Track provider latency/errors, run duration, retries, token usage, estimated cost, and evidence coverage.
- Redact secrets and sensitive request data from logs and traces.
- Evaluation results are tied to dataset, model, prompt, tool, and graph versions.

## 11. Deployment topology

Initial production deployment should remain simple: Next.js web, FastAPI API, one or more Python worker processes, managed PostgreSQL, and managed Redis. Use managed secrets, TLS, migrations as a controlled release step, backups, health checks, and structured logs. Choose providers/regions based on latency, reliability, cost, and operational simplicity. No Kubernetes or microservices in the initial release.

## 12. Architecture decision record

| Decision | Current position | Revisit when |
|---|---|---|
| Modular monolith | Accepted | Independent scaling/team boundaries become real |
| One LangGraph workflow | Accepted | Evaluations show specialized independent agents improve outcomes |
| PostgreSQL system of record | Accepted | Proven scale/retention constraints require another store |
| pgvector only when justified | Deferred | Semantic retrieval quality requires it |
| Redis + Python worker | Target | Select ARQ/Dramatiq after a small operational comparison |
| SSE for live updates | Target | Bidirectional interaction or transport needs justify WebSockets |
| Groq-compatible LLM adapter | Initial provider | Quality, latency, cost, or availability requires provider routing |
| Next.js App Router | Accepted | Not planned for reconsideration during this product build |

## 13. Implementation order

1. Secure baseline and repository governance.
2. Recover research engine on a fresh branch from secure `main`.
3. Integrate deterministic signal extraction and evidence links.
4. Harden domain/API contracts, migrations, ownership boundaries, and integration tests.
5. Add durable worker execution and run events.
6. Add bounded LangGraph orchestration and checkpoint recovery.
7. Add verified claims, opportunity reasoning, and report generation.
8. Build the Next.js application around real API contracts.
9. Add evaluation/observability gates and production hardening.
