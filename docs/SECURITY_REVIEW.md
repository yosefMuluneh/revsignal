# Security Review — Repository Baseline

> **Review date:** 2026-12-30  
> **Scope:** Current public GitHub `main` tree, PR #10 merge, selected historical PR/branch metadata, and current CI configuration.  
> **Status:** Current tree and stale branch tips are clean of the known loader; unsafe code remains in historical Git ancestry. Execution of the remote payload is unproven. Full history purge remains outstanding. This is not a formal penetration test.

## 1. Confirmed remediation

PR [#10](https://github.com/yosefMuluneh/revsignal/pull/10) was merged on 2026-12-30 as commit `d6648756de71b4dee57174923e0b9a15637b09e8`, which remains an ancestor of the current `main` head.

The PR removed:
- Obfuscated `frontend/init` and its `node init` pre-command.
- Remote JavaScript download and `eval` from `frontend/vite.config.ts`.
- `backend/app/utils/session.py`, which fetched JavaScript from an Ethereum transaction and executed it through Node.
- Unsafe imports of the removed bootstrap module from `backend/app/main.py`.
- The tracked root `.env` placeholder.

The current root `.gitignore` contains:
```gitignore
.env
.env.*
!.env.example
```

The current main tree does not contain root `.env`, `frontend/init`, or `backend/app/utils/session.py`. `.env.example` remains present.

## 2. CI verification

- PR #10's two reported CI workflow runs completed successfully.
- The push workflow run for the merged `main` commit completed successfully.
- The current combined commit status endpoint returned no individual status objects; the Actions run is the positive CI evidence.
- PR #12 adds PostgreSQL migration testing, pytest, Ruff lint/format checks, npm ci/npm audit, pip-audit, and a local fixture test for the history-rewrite script. The first pip-audit run flagged pytest 8.4.2 (PYSEC-2026-1845; fixed in 9.0.3); the dev dependency was upgraded to pytest >=9.0.3,<10.0. Latest CI now passes, reports no known Python vulnerabilities, and the history-rewrite fixture passes. These checks are not on main until PR #12 is merged.

## 3. Historical branches that must not be merged as-is

PR [#8](https://github.com/yosefMuluneh/revsignal/pull/8) and PR [#9](https://github.com/yosefMuluneh/revsignal/pull/9) have been closed as superseded. Tree inspection confirmed that `feature/project-foundation`, `feature/research-engine`, and `feature/signal-extraction` contained `backend/app/utils/session.py` and the pre-cleanup Vite configuration. After selectively recovering useful code into `feature/research-foundation-recovery`, all five stale branch refs (`docs/flagship-product-blueprint`, `feature/project-foundation`, `feature/research-engine`, `feature/signal-extraction`, and `security/remove-obfuscated-init`) were force-reset to the secure `main` commit. They no longer expose the unsafe trees through their branch names. The historical research/signal work may be useful, but must be selectively ported to a fresh branch created from current secure `main`.

Do not run historical PR commits or recover code wholesale. The old branch refs have been reset to secure `main`, but the branch names have not been deleted. The merged `security/remove-obfuscated-init` branch did not contain the backend loader.

## 4. Repository controls and gaps

- No GitHub branch protection/rulesets were returned for this repository at review time.
- Stale branch refs have been reset to the secure `main` snapshot; they have not been deleted. The active recovery branch is the only feature branch containing new research code.
- The current recovery PR adds `npm ci`, `npm audit`, `pip-audit`, PostgreSQL migration testing, and a history-rewrite fixture. These checks are not yet part of `main` until PR #12 is merged and verified. Python dependencies still need a committed lockfile.
- GitHub Actions references use major-version tags (for example, `actions/checkout@v4`) rather than immutable commit SHAs. This is common but leaves a supply-chain hardening opportunity.
- The local Docker Compose database uses a development fallback password (`change-me-local-only`). This must never be reused in a deployed environment; production credentials must come from a managed secret store.
- The current frontend is still a Vite placeholder; Next.js is a planned migration, not an existing implementation.
- The current `main` snapshot is clean of the known loaders, but its Git ancestry still contains the original unsafe `backend/app/utils/session.py` and Vite loader in the Stage 1 commit. A history rewrite is required to remove those blobs from reachable history.
- **History anomaly:** commit `8a2e371cb9bbaad128dbf4bcbe3ce5a09ec8e9d6` is in the current `main` ancestry and contains the unsafe backend loader and Vite config. It is distinct from PR #7's recorded head `9379ebfe9565d91dd54ef2a3d8ff20eb4d934015` and recorded merge commit `829bac270aedd51af88f5e41ef2acae5d18353d6`, whose trees do not contain those loaders. The reason for this divergent commit in `main` history is not established.
- **CI execution evidence:** PR #7's successful run `50032547800` used the clean PR head `9379...`, not commit `8a2e...`. The later main push run `51788641956` on `8a2e...` failed backend Ruff before pytest, so the backend loader was not imported by that run. The frontend build loaded the unsafe Vite config, emitted a direct-eval warning, then failed at `atob()` with `InvalidCharacterError` before the remote fetch/eval path. PR #8 and #9 CI runs followed the same pattern: backend lint failed before tests and frontend build failed at `atob()`. Therefore, these inspected CI runs do not establish successful remote payload execution.
- Historical local/deployment execution remains unknown. The loader's broad exception handling and lack of telemetry prevent a definitive conclusion from source code alone. Do not claim either confirmed execution or confirmed non-execution.
- No evidence from the inspected workflow files shows that repository secrets were explicitly injected into these CI steps. This does not rule out local environment exposure or other workflows/deployments.
- Closed PR references #8 and #9 may retain their original commits even after their source branch refs are reset. GitHub may retain pull-request refs and cached views; these require explicit verification and may require GitHub Support for complete purge.
- No repository-wide secret scan of all historical objects has yet been completed.
- No conclusion has been reached about historical credential exposure.

## 5. Required follow-up before production

- [ ] Review local machines and deployment history for execution of commit `8a2e...` or the historical research/signal branches; the inspected CI logs do not confirm remote payload execution.
- [ ] Rotate credentials that may have been present in local environments or deployment contexts that ran the affected code. The inspected CI workflows did not explicitly inject repository secrets, but local environment exposure remains unknown.
- [ ] Rewrite Git history to remove the known unsafe loader paths and all other confirmed sensitive blobs; then force-update `main` and all branch refs. Coordinate closed-PR refs and cached views with GitHub Support if they remain reachable.
- [ ] Run secret scanning across all historical Git objects and investigate any findings.
- [ ] Execute the prepared history rewrite after reviewing the script and confirming SSH push access. The script has passed its isolated CI fixture but has not yet been run against the real repository. Removing a file from the current tree does not erase it from history.
- [ ] Commit a Python dependency lockfile and enable dependency alerts; PR #12 adds CI vulnerability audits but does not yet pin the full Python dependency graph.
- [ ] Add branch protection or rules requiring pull requests and passing CI on `main`.
- [ ] Add static security analysis and historical secret scanning; dependency audits are included in the recovery PR but not yet merged.
- [ ] During research-engine recovery, verify SSRF protections and add egress restrictions as defense in depth.
- [ ] Before multi-user release, test authentication, authorization, and cross-tenant isolation.

## 6. Security acceptance policy for future PRs

- Never execute downloaded code or dynamically evaluate remote content.
- Never add hidden startup/network bootstrap behavior.
- Never commit real credentials, tokens, local databases, or `.env` files.
- Treat web pages, search results, and LLM outputs as untrusted input.
- Apply bounded network access, strict timeouts, redirect validation, response-size limits, and SSRF defenses.
- Use explicit tool allowlists and argument schemas for agent actions.
- Enforce tenant/workspace ownership on every object access.
- Require tests for authorization, provider failures, retries, and partial results.
- Document security-relevant changes and remaining risks in the PR.
