# Security Review — Repository Baseline

> **Review date:** 2026-12-30  
> **Scope:** Current public GitHub `main` tree, PR #10 merge, selected historical PR/branch metadata, and current CI configuration.  
> **Status:** Security cleanup merged; baseline review in progress. This is not a formal penetration test or proof that historical code was never executed.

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

PR [#8](https://github.com/yosefMuluneh/revsignal/pull/8) and PR [#9](https://github.com/yosefMuluneh/revsignal/pull/9) have been closed as superseded. Tree inspection also confirmed that `feature/project-foundation`, `feature/research-engine`, and `feature/signal-extraction` still contain `backend/app/utils/session.py` and the pre-cleanup Vite configuration. These branch refs are quarantined historical material; do not check them out or run them. The historical research/signal work may be useful, but must be selectively ported to a fresh branch created from current secure `main`.

Do not run these old branches locally or merge them wholesale. Recover only reviewed files on a fresh branch from secure `main`, then delete the unsafe legacy branch refs. The merged `security/remove-obfuscated-init` branch does not contain the backend loader.

## 4. Repository controls and gaps

- No GitHub branch protection/rulesets were returned for this repository at review time.
- The three legacy feature branch refs listed above still contain unsafe historical code even though current `main` does not.
- Current CI is not a comprehensive security pipeline. It runs `npm install` rather than `npm ci`; Python dependencies are declared with version ranges and no Python lockfile is present on `main`; dependency vulnerability scanning is not part of the workflow.
- GitHub Actions references use major-version tags (for example, `actions/checkout@v4`) rather than immutable commit SHAs. This is common but leaves a supply-chain hardening opportunity.
- The local Docker Compose database uses a development fallback password (`change-me-local-only`). This must never be reused in a deployed environment; production credentials must come from a managed secret store.
- The current frontend is still a Vite placeholder; Next.js is a planned migration, not an existing implementation.
- A code review of the current `main` snapshot cannot establish whether suspicious historical code ran on a developer machine or in a deployment.
- No conclusion has been reached about historical credential exposure.

## 5. Required follow-up before production

- [ ] Inspect local machines, CI logs, and deployment history around commits that introduced the remote loaders.
- [ ] Determine whether the loaders were ever executed; if uncertain, rotate potentially exposed credentials (GitHub, Serper, Groq, LangSmith, database, hosting).
- [ ] Review Git history for other secret-bearing commits; removing a file from the current tree does not erase it from history.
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
