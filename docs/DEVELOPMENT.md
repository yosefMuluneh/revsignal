# Development

## Requirements
- Python 3.11+
- Node.js 20+
- Docker Engine and Docker Compose
- Serper API key for live company research (optional for health checks and tests)

## Start PostgreSQL
From the repository root:
```bash
cp .env.example .env
docker compose up -d db
```
The local database is exposed on port 5434.

## Backend
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
alembic upgrade head
ruff check .
pytest
uvicorn app.main:app --reload --port 8000
```

## Configure Serper
Set `SERPER_API_KEY` in the repository-root `.env`. Never commit this file.

## Start a research run
```bash
curl -X POST http://localhost:8000/api/v1/research-runs \
  -H "Content-Type: application/json" \
  -d '{"company_name":"Example Inc","domain":"example.com","objective":"recent product launches and expansion signals"}'
```
Inspect a run using `GET /api/v1/research-runs/{run_id}`. The response includes persisted sources and evidence snippets linked by `source_id`. Search snippets are raw provider evidence, not independently verified facts.

## Frontend
```bash
cd frontend
npm install
npm run dev
```
