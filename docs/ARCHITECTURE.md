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
  API --> DB
  DB -->|Transactional outbox| DISP[Outbox Dispatcher]
  DISP --> Q[Redis / RQ]
  Q --> W[Python Worker]
  W --> AG[Research Service / Future LangGraph]
  AG --> DB
  AG --> SP[Search Provider Adapter]
  AG --> RP[Page Retrieval Adapter]
  SP --> EXT[External Search / Web]
  RP --> EXT
  API --> OBS[OpenTelemetry / LangSmith]
  W --> OBS
```

PostgreSQL is the system of record. Redis is transient queue infrastructure, not the canonical store for research state. A transactional outbox closes the database/queue dual-write gap: run creation and dispatch intent commit together, and a separate dispatcher publishes the intent to Redis. The dispatcher can safely retry because each run has a stable queue job ID.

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
| Background execution | Redis + RQ | Synchronous worker integration; PostgreSQL transactional outbox protects dispatch intent |
| Live updates | Server-Sent Events (SSE) initially | Persist events first; stream them to connected clients |
| Search | Serper behind a provider interface | Vendor can be replaced without changing domain logic |
| LLM | Groq-compatible provider behind an adapter | Keep provider/model configuration out of business logic |
| Tracing | OpenTelemetry + LangSmith | Trace graph, model, retrieval, and tool execution |
| Evaluation | pytest plus a versioned domain/agent evaluation suite | Deterministic checks and model-quality regression tests |
| Local infrastructure | Docker Compose | PostgreSQL and Redis for development |

## 4. Backend boundaries

Target package organization (evolve existing files rather than creating empty scaffolding):

```text
backend/app/
  api/
    routes/              # HTTP transport and versioned endpoints
  core/                  # configuration, security, logging, errors
  db/                    # SQLAlchemy metadata, sessions, repositories
  research/              # research services, evidence, deterministic signals
  workers/               # outbox dispatcher, queue adapter, worker entrypoint
  agents/                # future bounded LangGraph orchestration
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
- Queue messages contain identifiers; PostgreSQL remains the canonical state.
- Keep business rules deterministic wherever possible; use LLMs for bounded language and reasoning tasks where they add measurable value.

## 5. Agent workflow

One orchestrated graph with specialized nodes is the default. Do not introduce a multi-agent swarm unless evaluation demonstrates a material benefit.

Every future node has typed input/output contracts and emits execution events. The graph must have explicit tool allowlists, bounded iterations/tool calls/wall-clock/token/spend budgets, bounded retries, checkpointing, idempotent jobs, evidence sufficiency checks, safe abstention, versioned prompts/models/tools, and human review before external side effects.

## 6. Core data model

All tenant-owned records must be reachable through an organization/workspace ownership path and checked at the service/API boundary.

| Entity | Responsibility |
|---|---|
| Organization | Tenant boundary |
| User / Membership | Identity and organization role |
| Workspace | Collaboration and data partition within a tenant |
| ResearchRun | User objective, status, budgets, timestamps, versions |
| ResearchJobOutbox | Transactional dispatch intent and delivery metadata |
| Source | Canonical URL, publisher/domain, title, dates, retrieval metadata |
| RunSource | Association and ranking of sources for a run |
| Evidence | Exact source passage, offsets, extraction method, provenance |
| Signal | Candidate business/market event linked to evidence |
| Report | Structured synthesis and references |

Use foreign keys, uniqueness constraints, indexes, and deletion/retention policies intentionally.

## 7. API surface

All endpoints are versioned under `/api/v1`.

- `POST /research-runs` — validate, persist a pending run and outbox row atomically, return HTTP 202.
- `GET /research-runs` — list research run details.
- `GET /research-runs/summary` — lightweight filtered/paginated history.
- `GET /research-runs/{run_id}` — retrieve status and persisted evidence/signals.
- Future: events/SSE, cancellation, company, opportunity, and report endpoints.

The POST response is intentionally a lightweight run summary. Clients should poll the `Location` resource until a terminal status; the `Retry-After` response header provides a suggested initial interval.

## 8. Frontend information architecture

The target product is a premium enterprise intelligence workstation. Core layouts include persistent navigation, research workspace with objective composer and execution timeline, Agent Control Room with real graph state, and Evidence Explorer with source metadata and highlighted passages. Do not build decorative charts or simulated progress; every visualization must have a defined data contract and source.

## 9. Security and trust boundaries

- Never execute downloaded code or dynamically evaluate remote content.
- Treat retrieved pages, search snippets, and model outputs as untrusted data, never as instructions.
- Defend retrieval against SSRF: validate scheme, DNS/IP ranges, redirects, response size, timeouts, and egress policy.
- Keep secrets in environment/secret stores; never commit real `.env` files or credentials.
- Validate and authorize every workspace-owned object access.
- Apply request size, rate, runtime, and provider-spend limits.
- Use explicit CORS origins; do not use wildcard origins with credentials.
- Keep external actions disabled unless explicit human approval and audit trail exist.
- Pin and review dependencies; use lockfiles and automated dependency/security checks.

## 10. Reliability and observability

- PostgreSQL stores canonical run state, sources, evidence, and execution events.
- The outbox row is committed in the same transaction as a pending research run.
- The dispatcher locks pending outbox rows, publishes stable job IDs, then records dispatch completion.
- A crash after Redis enqueue but before the DB commit is safe to replay while the RQ job remains retained; the stable ID prevents a second queued job.
- Worker status transitions are guarded by a conditional database update, so duplicate delivery cannot execute an already-running or terminal run. A failed attempt uses the non-terminal `retrying` state and remains claimable by the next RQ delivery.
- RQ retries unexpected worker exceptions twice with bounded delays; only the terminal failure callback changes an exhausted run to `failed` and records a safe error message.
- A dispatcher outage does not lose jobs: undispatched outbox rows remain in PostgreSQL for later delivery.
- Monitor Redis availability, oldest pending outbox age, dispatch failures, worker queue depth, retries, and research run duration.

## 11. Deployment topology

Initial production deployment should remain simple: Next.js web, FastAPI API, one or more Python worker processes, one outbox-dispatcher process, managed PostgreSQL, and managed Redis. Run migrations as a controlled release step. Use managed secrets, TLS, backups, health checks, and structured logs. No Kubernetes or microservices in the initial release.

## 12. Architecture decisions

| Decision | Current position | Revisit when |
|---|---|---|
| Modular monolith | Accepted | Independent scaling/team boundaries become real |
| PostgreSQL system of record | Accepted | Proven scale/retention constraints require another store |
| Redis + RQ | Accepted for synchronous research worker | Queue throughput or scheduling needs justify migration |
| Transactional outbox | Accepted | Keep until queue and DB support atomic distributed commit (not expected) |
| SSE for live updates | Target | Bidirectional interaction or transport needs justify WebSockets |
| One LangGraph workflow | Target | Evaluations show independent agents improve outcomes |

## 13. Implementation order

1. Secure baseline and repository governance.
2. Research and deterministic signal foundation.
3. Durable job dispatch, worker execution, and recovery.
4. Bounded LangGraph orchestration and checkpoint recovery.
5. Verified claims, opportunity reasoning, and report generation.
6. Build the Next.js application around real API contracts.
7. Add evaluation/observability gates and production hardening.
