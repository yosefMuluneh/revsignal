# RevSignal

**Autonomous Market & Revenue Intelligence Platform**

RevSignal investigates companies, competitors, markets, and industries; gathers and verifies source-backed evidence; extracts business signals; develops commercial opportunity hypotheses; and produces actionable intelligence reports with transparent provenance.

It is not a generic chatbot. Its core workflow is: **research → verify evidence → reason → recommend**.

## Product

- Hybrid market intelligence and revenue intelligence.
- Bounded research plans and observable agent execution.
- Source-linked evidence, candidate signals, and verified claims.
- Opportunity hypotheses with explicit rationale and uncertainty.
- Human-reviewed reports and outreach drafts; no automatic external actions in the initial release.

See [Product Vision](docs/PRODUCT_VISION.md) for the target user journey and product surfaces.

## Architecture

- **Web target:** Next.js App Router, React, TypeScript, Tailwind CSS, shadcn/ui, Motion, Recharts, and React Flow.
- **API:** Python + FastAPI + Pydantic.
- **Agent runtime:** LangGraph, one bounded orchestrated workflow.
- **Workers:** Redis-backed Python workers for long-running research.
- **Data:** PostgreSQL as system of record; pgvector only if retrieval evaluation justifies it.
- **Providers:** Serper search and Groq-compatible LLM APIs behind replaceable adapters.
- **Observability:** OpenTelemetry + LangSmith; custom evaluation suite.
- **Local development:** Docker Compose.

See [Architecture](docs/ARCHITECTURE.md) for system boundaries, data flow, graph design, data model, API contracts, and security constraints.

## Project status

The security cleanup is merged into `main` (PR #10). The current `main` branch is the baseline for new development. Research and signal functionality from historical PRs #8 and #9 will be selectively recovered on a new branch; neither old branch should be merged wholesale.

Follow [ROADMAP.md](ROADMAP.md) for milestone scope, acceptance criteria, and progress. Record decisions in [docs/PROJECT_LOG.md](docs/PROJECT_LOG.md). The security baseline and remaining checks are tracked in [docs/SECURITY_REVIEW.md](docs/SECURITY_REVIEW.md).

## Development

Local setup instructions are in [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md). Do not commit `.env` files, real credentials, or local data.

## Working agreement

- One focused PR at a time.
- Start from secure `main`.
- Run tests and security checks before merge.
- Pull and verify locally before merging.
- Keep documentation aligned with implemented behavior.
