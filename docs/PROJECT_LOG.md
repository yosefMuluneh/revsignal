# Project Log and Decisions

This is the durable record of project decisions and plan adjustments. Add newest entries at the top. Do not silently change the roadmap.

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

No implementation-level architecture decisions have been finalized yet. Record each meaningful decision here with context and consequences.
