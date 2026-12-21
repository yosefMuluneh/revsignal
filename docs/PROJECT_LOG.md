# Project Log and Decisions

This is the durable record of project decisions and plan adjustments. Add newest entries at the top. Do not silently change the roadmap.

## 2026-12-17 — Stage 1 accepted; Stage 2 started

**Change:** Stage 1 merged through PR #7 (squash commit `829bac2`). Begin Stage 2 on `feature/research-engine`.

**Stage 2 decisions**
- Research execution is synchronous in this first slice; background jobs and LangGraph remain deferred.
- A provider protocol isolates Serper-specific HTTP behavior.
- Sources are globally deduplicated by canonical URL and linked to runs through a join table.
- Search snippets are labeled `search_snippet` evidence, not verified company facts; each evidence row has a source foreign key.
- Provider requests use bounded retries and timeouts. Failures are recorded on the run.
- No LLM dependency is introduced for evidence extraction in this stage.

## 2026-12-17 — Project restart and governance

**Change:** Start RevSignal as a clean implementation in `yosefMuluneh/revsignal`; do not restore old repository code.

**Reason:** Previous repository was deleted after an issue. A clean baseline reduces the chance of carrying forward compromised, obsolete, or poorly understood code.

**Working agreement**
- `main` remains the stable branch.
- Work happens on one feature branch per stage or clearly bounded slice.
- Assistant implements and pushes; user pulls and verifies locally.
- Merge only after user confirmation.
- Keep a GitHub issue for each meaningful unit of work.
- Keep this log and `ROADMAP.md` current.
- No deployment until the product has a verified release candidate.

## Architecture decisions

No implementation-level architecture decisions have been finalized yet.
