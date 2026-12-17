# RevSignal Roadmap

> **Status:** Stage 1 — Foundation in progress  
> **Product owner:** Yosef Muluneh  
> **Delivery rule:** one stage at a time; merge only after local verification.

## Product objective

Build a production-minded B2B revenue intelligence application. A user submits a target company and research objective. RevSignal conducts bounded web research, preserves source provenance, evaluates evidence, identifies plausible sales opportunities, and drafts outreach for human approval.

## Product principles / non-goals

- Source-backed claims: material findings must cite stored source records.
- Bounded autonomy: explicit limits on iterations, tool calls, runtime, and output size.
- Human-in-the-loop: no automatic email sending, CRM writes, or external side effects in the MVP.
- Honest uncertainty: distinguish verified facts, inferences, and unknowns.
- Reproducibility: persist runs, source snapshots/metadata, findings, and evaluation outcomes.
- Security: no secrets in Git; validate inputs; isolate user/workspace data before multi-user release.

## MVP user journey

1. Submit a company name/domain and a research objective.
2. Start a research run and observe its status.
3. Agent plans and executes a bounded search workflow.
4. Sources are normalized and evidence is extracted with provenance.
5. Findings are checked for support and uncertainty.
6. Generate prioritized opportunity hypotheses and tailored outreach drafts.
7. Review, edit, and approve outputs; nothing is sent automatically.

## Delivery stages

### Stage 1 — Foundation (current)
**Scope**
- Repository conventions, architecture and decision log.
- Python/FastAPI backend skeleton with configuration and health endpoints.
- PostgreSQL via Docker Compose; SQLAlchemy/Alembic foundation.
- React + TypeScript frontend shell.
- Automated backend/frontend checks in GitHub Actions.
- Environment example, secret hygiene, local setup instructions.

**Acceptance criteria**
- Fresh clone can be started using documented commands.
- Backend health endpoint responds without external API credentials.
- Frontend builds cleanly.
- Database service starts locally and backend can validate connectivity.
- Migrations run from a clean database.
- Automated checks run on pull requests.
- No real credentials or personal data committed.

### Stage 2 — Research engine
- Search provider abstraction and Serper adapter.
- Search result normalization, URL canonicalization, retrieval metadata.
- Source persistence and deduplication.
- Evidence extraction schema with source references.
- Provider timeouts, retries, rate limits, and clear failure states.

**Exit criteria:** a user can trigger a company search and inspect persisted source records; every extracted evidence item points to one or more sources.

### Stage 3 — Autonomous agent
- LangGraph state and typed workflow contracts.
- Research planning and tool selection.
- Bounded execution (iteration/tool/time budgets).
- Evidence sufficiency and targeted follow-up research.
- Checkpointing, cancellation, retry policy, and traceability.

**Exit criteria:** an end-to-end research run completes deterministically within configured limits and records its steps and tool outcomes.

### Stage 4 — Intelligence generation
- Evidence-grounded company brief.
- Opportunity hypotheses with rationale, confidence, and evidence.
- Explicit distinction between fact and inference.
- Personalized outreach drafts linked to relevant evidence.
- Structured output validation and unsupported-claim checks.

**Exit criteria:** report outputs pass schema and grounding checks; unsupported assertions are rejected or clearly qualified.

### Stage 5 — Product experience
- React dashboard and research submission.
- Run status/progress and failure states.
- Company report, source explorer, and opportunity view.
- Outreach editor and human approval workflow.
- Research history and basic account/workspace experience.

**Exit criteria:** a user can complete the MVP journey through the UI without using API docs or a database console.

### Stage 6 — Production hardening and release
- Authentication, authorization, and tenant isolation.
- Rate limiting, input limits, secret management, and security review.
- LLM evaluation dataset and regression thresholds.
- Observability, structured logs, traces, and operational runbook.
- Deployment, migrations, backups, and smoke tests.

**Exit criteria:** deployed application passes smoke tests, security checks, and documented evaluation thresholds.

## Current priority

Only Stage 1 is in scope until its acceptance criteria are met. Do not start agent orchestration or build speculative infrastructure early.

## Change-control rules

A scope change must be recorded in `docs/PROJECT_LOG.md` with:
- Date
- Proposed change
- Reason / evidence
- Impact on scope, risk, and schedule
- Decision (accepted, deferred, rejected)
- Updated acceptance criteria, if applicable

Reorder or split work when evidence justifies it, but preserve the product objective and explicit stage exit criteria.

## Progress

| Stage | Status | Exit criteria |
|---|---|---|
| 1. Foundation | In progress | Not yet verified locally |
| 2. Research engine | Not started | — |
| 3. Autonomous agent | Not started | — |
| 4. Intelligence generation | Not started | — |
| 5. Product experience | Not started | — |
| 6. Production hardening | Not started | — |

## Definition of done for every PR

- Scope matches an issue and the current stage.
- Tests and relevant quality checks pass.
- Configuration and failure paths are documented.
- No secrets, generated artifacts, or unrelated changes.
- PR explains behavior, verification commands, and remaining limitations.
- User has verified locally before merge.

## GitHub execution tracker

- [Stage 1 — Project foundation](https://github.com/yosefMuluneh/revsignal/issues/1)
- [Stage 2 — Research engine](https://github.com/yosefMuluneh/revsignal/issues/2)
- [Stage 3 — Bounded LangGraph agent](https://github.com/yosefMuluneh/revsignal/issues/3)
- [Stage 4 — Intelligence generation](https://github.com/yosefMuluneh/revsignal/issues/4)
- [Stage 5 — Product experience](https://github.com/yosefMuluneh/revsignal/issues/5)
- [Stage 6 — Production hardening and release](https://github.com/yosefMuluneh/revsignal/issues/6)

Use issues for task-level progress and discussion; this roadmap remains the canonical scope and stage-exit reference.
