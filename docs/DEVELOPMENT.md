# Development

## Requirements

- Python 3.11+
- Node.js 22+
- npm
- Docker Engine and Docker Compose
- Serper API key for live research (optional for local unit tests)

## Configure the environment

From the repository root:

```bash
cp .env.example .env
```

Edit `.env` to add `SERPER_API_KEY` for live research. Never commit this file. The database credentials in `.env.example` are local-development defaults only.

## Start PostgreSQL

```bash
docker compose up -d db
docker compose ps
```

PostgreSQL is exposed on port 5434.

## Backend

```bash
cd backend
uv venv
uv sync --extra dev
uv run alembic upgrade head
uv run ruff check .
uv run pytest
uv run uvicorn app.main:app --reload --port 8000
```

The API docs are available at `http://localhost:8000/docs`.

## Research API

Start a bounded research run:

```bash
curl -X POST http://localhost:8000/api/v1/research-runs \
  -H "Content-Type: application/json" \
  -d '{"company_name":"Example Inc","domain":"example.com","objective":"recent product launches and expansion signals"}'
```

List runs with bounded pagination:

```bash
curl "http://localhost:8000/api/v1/research-runs?limit=20&offset=0"
```

Retrieve a run and inspect source/evidence/signal provenance:

```bash
curl http://localhost:8000/api/v1/research-runs/<run-id>
```

Search snippets are provider-supplied excerpts, not verified company facts. Article text is extracted from the source page. Rule-based signals are candidate events, not verified claims. Their offsets point to exact evidence text; their confidence values are heuristic scores, not calibrated probabilities.

A run can be `completed`, `partial`, `no_results`, or `failed`. Article-fetch failure does not discard a successful search result. Partial search-provider failure is surfaced in the run's error message.

## Frontend

The current frontend remains the Vite placeholder until the planned Next.js migration milestone.

```bash
cd frontend
npm ci
npm run dev
```

## Verification

```bash
cd backend
uv run ruff check .
uv run pytest
uv run alembic upgrade head
```

CI additionally applies migrations to a fresh PostgreSQL 16 database and builds the frontend using `npm ci`.
