# Project Log and Decisions

This is the durable record of project decisions and plan adjustments. Add newest entries at the top. Do not silently change the roadmap.

## 2026-12-30 — Security baseline verified; flagship direction established

**Change:** Confirmed PR #10 is merged into `main` and that the merge commit is the current `main` head. Latest GitHub Actions CI run on that commit passed. Established the product direction as a flagship hybrid market-intelligence and revenue-intelligence platform, with Next.js as the target frontend.

**Reason:** The previous Vite placeholder and generic revenue-agent framing did not express the desired product experience or the depth of agent engineering. The historical research/signal branches also predate the security cleanup and must not be merged unchanged.

**Decision:** Accepted.

**Implementation direction:**
- Product: Autonomous Market & Revenue Intelligence Platform.
- Core principle: research first, verify evidence, reason over verified information, recommend actionable opportunities.
- Backend: FastAPI modular monolith, PostgreSQL system of record, Redis-backed worker process, LangGraph bounded orchestration.
- Frontend: Next.js App Router with a premium enterprise intelligence workstation.
- Agent design: one inspectable graph with typed state, allowlisted tools, explicit budgets, checkpointing, and human review for external actions.
- Observability/evaluation: OpenTelemetry, LangSmith, and a versioned evaluation suite.
- Infrastructure: managed PostgreSQL/Redis and separate web/API/worker processes; no microservices or Kubernetes in the initial release.

**Security findings:**
- PR #10 merged as commit `d6648756de71b4dee57174923e0b9a15637b09e8`.
- Main tree does not contain root `.env`, `frontend/init`, or `backend/app/utils/session.py`.
- Current `.gitignore` ignores `.env` and `.env.*`, with `.env.example` explicitly allowed.
- PR #8 and PR #9 were closed as superseded. Their useful research and signal code was selectively recovered on `feature/research-foundation-recovery`. The five stale branch refs were force-reset to secure `main`, so their branch trees no longer expose the unsafe loader. Their names have not been deleted; the connector currently provides no branch-delete operation. Their historical trees include the removed `backend/app/utils/session.py`; do not merge either branch wholesale.
- Branch protection/rulesets are not configured.
- The Git ancestry still contains the original unsafe loader code. PR #7's successful CI run executed pytest, whose health test imported app.main; the old app imported the Ethereum loader, so its import-time bootstrap was invoked in the runner. The loader's swallowed exceptions prevent confirmation that its remote JavaScript payload actually ran. The frontend build also loaded the old Vite configuration; its workflow did not explicitly inject AUTH_API_KEY. Treat the runner and any affected local environment as potentially exposed. Full history rewriting, all-object secret scanning, and credential rotation review remain outstanding.

## 2026-12-17 — Project restart and governance

**Change:** Start RevSignal as a clean implementation in `yosefMuluneh/revsignal`; do not restore old repository code.

**Reason:** Previous repository was deleted after an issue. A clean baseline reduces the chance of carrying forward compromised, obsolete, or poorly understood code.

**Decision:** Accepted.

**Working agreement**
- `main` remains the stable branch.
- Work happens on one feature branch per stage or clearly bounded slice.
- Assistant implements and pushes; user pulls and verifies locally.
- Merge only after user confirmation.
- Keep a GitHub issue for each meaningful unit of work.
- Keep this log and `ROADMAP.md` current.
- No deployment until the product has a verified release candidate.

## Architecture decisions

See [docs/ARCHITECTURE.md](ARCHITECTURE.md) for the current target architecture and explicit decision table. Update this log whenever a decision changes or an implementation choice is finalized.
