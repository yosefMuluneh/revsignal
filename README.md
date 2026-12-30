# RevSignal

**Autonomous Market & Revenue Intelligence Platform**

RevSignal investigates companies, competitors, markets, and industries; gathers source-backed evidence; extracts business signals; and will progressively add evidence verification, opportunity reasoning, and agent-generated intelligence reports.

The core principle is **research first, verify evidence, reason over verified information, recommend actionable opportunities**.

## Current implementation

The current recovery branch reconstructs the research and signal foundation:

- Serper search provider behind an adapter with bounded retries and timeouts.
- Company-focused, diversified research queries and relevance ranking.
- Canonical URL normalization and source deduplication.
- Bounded article retrieval with redirect validation, public-IP checks, response-size limits, and extraction diagnostics.
- Persisted research runs, sources, source observations, and evidence.
- Deterministic event extraction with exact evidence offsets and provenance.
- Research API for creating, listing, and retrieving runs.
- PostgreSQL migrations and CI migration verification.

The current execution is synchronous. Durable workers, LangGraph orchestration, claim verification, opportunity reasoning, and the Next.js product interface are later roadmap milestones.

## Target architecture

- **Web:** Next.js App Router, React, TypeScript, Tailwind CSS, shadcn/ui, Motion, Recharts, and React Flow.
- **API:** FastAPI + Pydantic.
- **Agent runtime:** one bounded LangGraph workflow.
- **Workers:** Redis-backed Python worker process.
- **Data:** PostgreSQL; pgvector only if retrieval evaluation justifies it.
- **Providers:** Serper and Groq-compatible APIs behind replaceable adapters.
- **Observability:** OpenTelemetry + LangSmith, plus a versioned evaluation suite.

See [Product Vision](docs/PRODUCT_VISION.md), [Architecture](docs/ARCHITECTURE.md), and [Roadmap](ROADMAP.md).

## Development

See [Development Guide](docs/DEVELOPMENT.md). Never commit real credentials or `.env` files.

## Security baseline

Security cleanup PR #10 is merged. The old research and signal branches were not merged wholesale; reviewed code is being selectively recovered on a fresh branch from secure `main`. The removed Ethereum-based JavaScript loader and remote-evaluating Vite bootstrap are not part of this recovery.

See [Security Review](docs/SECURITY_REVIEW.md) for findings and [History Cleanup](docs/HISTORY_CLEANUP.md) for the controlled Git history rewrite procedure.
