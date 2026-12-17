# RevSignal

**Autonomous Revenue Intelligence Agent**

RevSignal researches target companies, evaluates source-backed evidence, identifies potential B2B sales opportunities, and drafts personalized outreach for human review.

## Product principles

- Evidence before conclusions: every material claim must link to a source.
- Bounded autonomy: research loops have explicit iteration, time, and tool limits.
- Human approval: outreach is drafted, never sent automatically.
- Reproducibility: persist research runs, sources, findings, and evaluation results.
- Secure by default: secrets stay out of source control; tenant data is isolated.

## Project status

See [ROADMAP.md](ROADMAP.md) for scope, milestones, acceptance criteria, and current progress.
See [docs/PROJECT_LOG.md](docs/PROJECT_LOG.md) for dated decisions and scope changes.

## Planned stack

- Backend: Python, FastAPI, Pydantic, SQLAlchemy, Alembic
- Agent: LangGraph with bounded tool calling
- Database: PostgreSQL
- Research: Serper search with source retrieval
- Frontend: React, TypeScript, Vite
- Quality: pytest, frontend tests, GitHub Actions
- Observability/evaluation: LangSmith plus a deterministic evaluation suite
- Local development: Docker Compose

## Development

The initial foundation is being established on `feature/project-foundation`. Setup instructions will be added with the implementation.

## License

TBD.
