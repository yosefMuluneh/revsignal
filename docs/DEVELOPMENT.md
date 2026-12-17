# Local Development

## Prerequisites
- Git
- Python 3.11+
- Node.js 22+
- Docker Engine / Docker Desktop with Compose

## Configure environment
From the repository root:
```bash
cp .env.example .env
```
These are local defaults only. Never commit real credentials or a real `.env` file.

## Start PostgreSQL
```bash
docker compose up -d db
docker compose ps
```
PostgreSQL is exposed on host port **5434** to reduce conflicts with a local PostgreSQL installation.

## Run the API
```bash
cd backend
python -m venv .venv
source .venv/bin/activate  # PowerShell: .venv\\Scripts\\Activate.ps1
pip install -e ".[dev]"
uvicorn app.main:app --reload --port 8000
```
- Liveness: http://localhost:8000/health
- Readiness (requires PostgreSQL): http://localhost:8000/health/ready
- OpenAPI: http://localhost:8000/docs

## Run the web client
In another terminal:
```bash
cd frontend
npm install
npm run dev
```
Open http://localhost:5173.

## Run checks
Backend: `cd backend && ruff check . && pytest`  
Frontend: `cd frontend && npm run build`

## Current limitations
Authentication, research endpoints, agent execution, and application database tables are not implemented yet. The readiness endpoint checks database connectivity; liveness intentionally does not depend on external services.
