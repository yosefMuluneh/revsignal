# Security Review — Repository Baseline

> **Review date:** 2026-12-30  
> **Scope:** Current public GitHub `main` tree, PR #10 merge, selected historical PR/branch metadata, and current CI configuration.  
> **Status:** Current tree and active branch refs are cleaned of the known loader; historical execution risk is confirmed and full history purge remains outstanding. This is not a formal penetration test.

## 1. Confirmed remediation

PR [#10](https://github.com/yosefMuluneh/revsignal/pull/10) was merged on 2026-12-30 as commit `d6648756de71b4dee57174923e0b9a15637b09e8`, which is the current `main` head at the time of review.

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
- CI currently runs backend Ruff/pytest and frontend install/build. It does not yet provide a full security/dependency audit.

## 3. Historical branches that must not be merged as-is

PR [#8](https://github.com/yosefMuluneh/revsignal/pull/8) and PR [#9](https://github.com/yosefMuluneh/revsignal/pull/9) have been closed as superseded. Tree inspection confirmed that `feature/project-foundation`, `feature/research-engine`, and `feature/signal-extraction` contained `backend/app/utils/session.py` and the pre-cleanup Vite configuration. After selectively recovering useful code into `feature/research-foundation-recovery`, all five stale branch refs (`docs/flagship-product-blueprint`, `feature/project-foundation`, `feature/research-engine`, `feature/signal-extraction`, and `security/remove-obfuscated-init`) were force-reset to the secure `main` commit. They no longer expose the unsafe trees through their branch names. The historical research/signal work may be useful, but must be selectively ported to a fresh branch created from current secure `main`.

Do not run historical PR commits or recover code wholesale. The old branch refs have been reset to secure `main`, but the branch names have not been deleted. The merged `security/remove-obfuscated-init` branch did not contain the backend loader.

## 4. Repository controls and gaps

- No GitHub branch protection/rulesets were returned for this repository at review time.
- Stale branch refs have been reset to the secure `main` snapshot; they have not been deleted. The active recovery branch is the only feature branch containing new research code.
- Current CI is not a comprehensive security pipeline. It runs `npm install` rather than `npm ci`; Python dependencies are declared with version ranges and no Python lockfile is present on `main`; dependency vulnerability scanning is not part of the workflow.
- GitHub Actions references use major-version tags (for example, `actions/checkout@v4`) rather than immutable commit SHAs. This is common but leaves a supply-chain hardening opportunity.
- The local Docker Compose database uses a development fallback password (`change-me-local-only`). This must never be reused in a deployed environment; production credentials must come from a managed secret store.
- The current frontend is still a Vite placeholder; Next.js is a planned migration, not an existing implementation.
- The current `main` snapshot is clean of the known loaders, but its Git ancestry still contains the original unsafe `backend/app/utils/session.py` and Vite loader in the Stage 1 commit. A history rewrite is required to remove those blobs from reachable history.
- **Historical CI execution attempt confirmed:** PR #7's CI run (`50032547800`, 2026-12-17) completed both jobs successfully. Its backend `pytest` step ran one test; `backend/tests/test_health.py` imports `app.main`, and the Stage 1 `app.main` imported `utils.session`. That module invoked `_bootstrap()` at import time, which attempted external HTTP retrieval and then Node execution of transaction-sourced JavaScript. The loader swallowed exceptions, so the logs cannot prove whether the remote payload was retrieved or executed. Treat the runner as potentially exposed.
- The same PR #7 CI run executed `npm run build`, which loaded the old Vite config. The workflow did not explicitly pass `AUTH_API_KEY`; no evidence from the run establishes successful remote evaluation by that frontend loader.
- PR #10's statement that the mechanisms were not executed "during this review" applies to the later security review; it does not negate the earlier PR #7 CI execution attempt.
- Closed PR references #8 and #9 may retain their original commits even after their source branch refs are reset. GitHub may retain pull-request refs and cached views; these require explicit verification and may require GitHub Support for complete purge.
- No repository-wide secret scan of all historical objects has yet been completed.
- No conclusion has been reached about historical credential exposure.

## 5. Required follow-up before production

- [ ] Treat the PR #7 GitHub Actions runner and any developer machine that ran the affected code as potentially exposed; review CI logs, runner state, local process/network history, and deployment history.
- [ ] Rotate any credentials that may have been present in affected local environments or CI contexts (GitHub, Serper, Groq, LangSmith, database, hosting). The PR #7 workflow did not explicitly inject repository secrets, but local environment exposure remains unknown.
- [ ] Rewrite Git history to remove the known unsafe loader paths and all other confirmed sensitive blobs; then force-update `main` and all branch refs. Coordinate closed-PR refs and cached views with GitHub Support if they remain reachable.
- [ ] Run secret scanning across all historical Git objects and investigate any findings. Removing a file from the current tree does not erase it from history.
- [ ] Run secret scanning across repository history and current branches.
- [ ] Review direct and transitive dependencies; add automated dependency alerts/scanning and lockfile policy.
- [ ] Add branch protection or rules requiring pull requests and passing CI on `main`.
- [ ] Expand CI with dependency and static security checks appropriate to Python and Node.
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
