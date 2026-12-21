# RevSignal Roadmap

> **Status:** Stage 2 — Research engine in progress
> **Product owner:** Yosef Muluneh
> **Delivery rule:** one stage at a time; merge only after local verification.

## Product objective
Build a production-minded B2B revenue intelligence application. A user submits a target company and research objective. RevSignal conducts bounded web research, preserves source provenance, evaluates evidence, identifies plausible sales opportunities, and drafts outreach for human approval.

## Product principles
- Material findings must cite stored source records.
- Bound autonomy with explicit iteration, tool, runtime, and output budgets.
- Human approval is required; no automatic email or CRM side effects.
- Separate verified facts, inferences, and unknowns.
- Persist runs, source metadata, findings, and evaluation outcomes.
- Keep secrets out of Git; validate inputs and isolate workspace data before multi-user release.

## MVP user journey
1. Submit a company name/domain and research objective.
2. Start a research run and observe its status.
3. Agent plans and executes bounded search (Stage 3).
4. Sources are normalized and evidence is extracted with provenance.
5. Findings are checked for support and uncertainty.
6. Generate opportunity hypotheses and tailored outreach drafts.
7. Review, edit, and approve outputs; nothing is sent automatically.

## Delivery stages
### Stage 1 — Foundation (complete)
FastAPI, PostgreSQL, React/Vite, migration scaffold, and CI. Merged in PR #7.

### Stage 2 — Research engine (current)
- Search provider abstraction and Serper adapter.
- Diversified company/domain and broader-web search queries.
- A one-year search-engine date window when the objective explicitly requests recent/latest/current information.
- Search result normalization, URL canonicalization, and retrieval metadata.
- Source persistence and deduplication.
- Evidence records with source references.
- Explicit `no_results` outcome, distinct from provider failure.
- Provider timeouts, bounded retries, and observable failure states.

**Exit criteria:** company search starts through the API; source records persist and can be inspected; every evidence item references a source; empty searches return `no_results`; partial searches remain `completed`; provider failures are observable without corrupting run state.

**Search limitation:** the date operator is a search-engine query hint, not verification of publication dates. Provider snippets and dates remain unverified source metadata, not confirmed company facts.

### Stage 3 — Autonomous agent
LangGraph state/contracts, research planning, tool selection, bounded execution budgets, evidence sufficiency, targeted follow-up, checkpointing, cancellation, and traceability.

### Stage 4 — Intelligence generation
Evidence-grounded company brief, opportunity hypotheses, fact/inference separation, evidence-linked outreach drafts, and unsupported-claim checks.

### Stage 5 — Product experience
Research submission/dashboard, run status, company report/source explorer, opportunity view, outreach editor/approval, and research history.

### Stage 6 — Production hardening and release
Authentication, authorization, tenant isolation, rate limiting, security review, LLM evaluations, observability, deployment, backups, and smoke tests.

## Current priority
Only Stage 2 is in scope. Do not start agent orchestration, LLM-generated company claims, or frontend product workflows early.

## Change control
Record scope changes in `docs/PROJECT_LOG.md` with date, rationale, impact, decision, and acceptance changes.

## Progress
| Stage | Status | Exit criteria |
|---|---|---|
| 1. Foundation | Complete | PR #7 merged; local verification and CI passed |
| 2. Research engine | In progress | API search, source-linked evidence, explicit empty-result state, observable failures |
| 3. Autonomous agent | Not started | — |
| 4. Intelligence generation | Not started | — |
| 5. Product experience | Not started | — |
| 6. Production hardening | Not started | — |

## Definition of done
- Scope matches the current issue and stage.
- Tests and quality checks pass.
- Configuration and failure paths are documented.
- No secrets, generated artifacts, or unrelated changes.
- PR explains behavior, verification commands, and limitations.
- User verifies locally before merge.

## GitHub execution tracker
- [Stage 1 — Project foundation](https://github.com/yosefMuluneh/revsignal/issues/1)
- [Stage 2 — Research engine](https://github.com/yosefMuluneh/revsignal/issues/2)
- [Stage 3 — Bounded LangGraph agent](https://github.com/yosefMuluneh/revsignal/issues/3)
- [Stage 4 — Intelligence generation](https://github.com/yosefMuluneh/revsignal/issues/4)
- [Stage 5 — Product experience](https://github.com/yosefMuluneh/revsignal/issues/5)
- [Stage 6 — Production hardening and release](https://github.com/yosefMuluneh/revsignal/issues/6)
