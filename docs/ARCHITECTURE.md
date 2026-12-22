# Architecture

## High-level boundaries
- **Web client:** React + TypeScript; owns interaction and rendering, never calls research providers directly.
- **API:** FastAPI; owns validation, persistence, API contracts, and research entry points.
- **Application services:** use-case logic independent of HTTP transport.
- **Agent runtime:** LangGraph is introduced in Stage 3; nodes call explicit application tools only.
- **Research providers:** provider protocol and adapters isolate vendors such as Serper.
- **Persistence:** PostgreSQL is the system of record, managed through SQLAlchemy and Alembic.
- **Evaluation/observability:** deterministic tests first; model evaluations and tracing are added with later stages.

## Current Stage 2 research flow
`POST /api/v1/research-runs -> query builder -> SearchProvider -> result normalization -> source upsert/dedup -> run/source links -> snippet evidence`

Research execution is synchronous and bounded in this stage. The Stage 3 agent runtime will own planning and multi-step orchestration later.

## Persistence model
- `research_runs` stores company, objective, lifecycle status, timestamps, and sanitized failure information.
- `sources` stores canonical URL (globally unique), original URL, title, snippet, publisher domain, publication time, retrieval time, provider, and provider metadata.
- `research_run_sources` links sources to runs while retaining the exact query and result position.
- `evidence_records` stores source-linked snippets. `evidence_type=search_snippet` and `extraction_method=provider_snippet` make clear that these are raw search-provider excerpts, not independently verified facts.

## Reliability and safety constraints
- External provider calls have explicit timeouts and bounded retries.
- Search query count and results per query are configurable and capped.
- Provider errors produce a persisted failed run; unexpected errors are marked failed and surfaced as server errors.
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
| Agent | LangGraph (Stage 3) | Explicit, inspectable stateful workflow |
| Frontend | React + TypeScript + Vite | Fast iteration and strong typing |
| Search | Serper behind a provider protocol | Replaceable search integration |
| LLM | Deferred until intelligence generation | Avoid using an LLM where deterministic provenance is sufficient |
| Tests | pytest + frontend build checks | Fast regression feedback |
| Observability | structured logs; tracing added with agent runtime | Add tracing when there are agent traces to inspect |

## Deliberately deferred
Redis, background queues, vector databases, multi-agent patterns, Kubernetes, authentication/tenant isolation, and automatic outbound actions are deferred until their planned stages.
