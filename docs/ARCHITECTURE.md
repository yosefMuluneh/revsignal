# Architecture

## High-level boundaries

- **Web client:** React + TypeScript. Responsible for user interaction and rendering; it does not call LLM/search providers directly.
- **API:** FastAPI. Owns request validation, authentication boundary, persistence, orchestration entry points, and API contracts.
- **Application services:** use-case logic independent of HTTP transport.
- **Agent runtime:** LangGraph workflows, introduced in Stage 3. Agent nodes call explicit application tools; no arbitrary shell or unrestricted network access.
- **Research providers:** adapters behind interfaces so search/retrieval vendors can be replaced.
- **Persistence:** PostgreSQL as system of record; SQLAlchemy models and Alembic migrations.
- **Evaluation/observability:** deterministic tests plus model-based evaluations and tracing, introduced as the relevant stages land.

## Initial deployment topology

Local development uses Docker Compose for PostgreSQL. API and web app run with their native development servers initially, keeping iteration and debugging simple. Containerize additional services only when deployment or operational needs justify it.

## Data flow (target MVP)

`User -> Web -> FastAPI -> Research Run -> LangGraph -> Search/Retrieval Tools -> Source Store -> Evidence -> Opportunities -> Outreach Draft -> Human Review`

## Reliability and safety constraints

- All external provider calls have timeouts and bounded retries.
- Research runs have configurable budgets (time, iterations, tool calls, result count).
- Store source URL, title, publisher/domain, retrieval time, and available publication time.
- Never present model-generated statements as verified facts without evidence.
- Preserve provenance from source to evidence to opportunity and outreach.
- External side effects (email sending, CRM writes) are excluded from MVP.
- Secrets are read from environment variables and never committed.
- Database migrations are versioned; schema changes are not made manually in production.

## Initial technology choices

| Area | Choice | Rationale |
|---|---|---|
| API | FastAPI + Pydantic | Typed Python API and validation |
| ORM/migrations | SQLAlchemy + Alembic | Explicit persistence and schema evolution |
| Database | PostgreSQL | Relational integrity for runs, sources, evidence and reports |
| Agent | LangGraph | Explicit, inspectable stateful workflow |
| Frontend | React + TypeScript + Vite | Fast iteration and strong typing |
| Search | Serper behind an adapter | Replaceable search integration |
| LLM | Provider adapter; initial Groq-compatible API | Avoid coupling application logic to one vendor |
| Tests | pytest + frontend test/build checks | Fast automated regression feedback |
| Observability | structured logs; LangSmith when agent stage begins | Add tracing when there are agent traces to inspect |

## Deliberately deferred

Redis, background queues, vector databases, multi-agent patterns, Kubernetes, and automatic outbound actions are deferred until demonstrated requirements justify them.
