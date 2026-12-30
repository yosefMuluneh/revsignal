# Git History Cleanup Procedure

> **Status:** Prepared, not yet executed. Do not claim the repository history is clean until the procedure has been run and verified.

## Why this is required

The current main tree no longer contains the unsafe loader, but the Git ancestry still does. The original Stage 1 commit contains:

- backend/app/utils/session.py, which performed import-time network retrieval and attempted to execute JavaScript obtained from an Ethereum transaction using Node.
- An unsafe historical version of frontend/vite.config.ts, which decoded AUTH_API_KEY, fetched JavaScript, and evaluated it.

The recovery branch does not copy either mechanism. The old branch refs were reset to secure main, but the historical commits remain in main ancestry and may also remain behind closed pull-request refs.

## Historical execution finding

PR #7's successful GitHub Actions run was 50032547800 on 2026-12-17. Its backend test imported app.main; the old app.main imported utils.session, invoking _bootstrap() at module import. That bootstrap attempted external retrieval and Node execution. Its broad exception handler suppresses errors, so the run does not prove whether the payload was retrieved or executed. Treat the runner and any developer environment that ran this code as potentially exposed.

The same CI run executed the old Vite config during the frontend build. The workflow did not explicitly inject AUTH_API_KEY; successful frontend remote evaluation is not established.

The tracked root .env placeholder was reported by PR #10 as empty. That does not rule out credentials in local .env files, other CI contexts, or environment variables.

## Preconditions

1. Merge the recovered research foundation only after local verification and all current CI checks pass.
2. Ensure no other PR or developer is pushing to the repository.
3. Rotate credentials that may have been accessible to affected local or CI environments.
4. Install git-filter-repo on Ubuntu:

   ```bash
   sudo apt update
   sudo apt install git-filter-repo
   ```

5. Confirm SSH push access to git@github.com:yosefMuluneh/revsignal.git.
6. Confirm the current main has the safe frontend/vite.config.ts and all desired implementation changes.

## Execute the rewrite

From any directory, run the script in this repository:

```bash
bash scripts/rewrite_unsafe_history.sh
```

The script:
- Creates a full mirror backup in ~/revsignal-history-cleanup/revsignal.git.
- Removes the historical backend/app/utils/session.py, all historical versions of frontend/vite.config.ts, frontend/init, and root .env from mirrored branch/tag history.
- Restores the current safe Vite configuration as a new commit.
- Requires a typed confirmation before force-updating main and deleting every other branch ref.
- Verifies that the known loader strings and backend loader path are absent from the rewritten reachable history.

The script is intentionally destructive. Do not delete the mirror backup until verification is complete.

## GitHub pull-request refs

GitHub controls refs/pull/*; they are not ordinary branch refs and cannot be force-pushed or deleted through normal Git pushes. Closed PRs #7, #8, and #9 may retain references to commits containing the loader. After the branch/history rewrite, verify these refs with GitHub Support and request removal of cached views and unreachable sensitive/malicious objects if GitHub still retains them. The ordinary branch rewrite alone does not prove GitHub's server-side object store has been purged.

## Verification after rewrite

From a fresh clone:

```bash
git clone git@github.com:yosefMuluneh/revsignal.git revsignal-verified
cd revsignal-verified

git branch -a
git log --all -S'eth_getTransactionByHash' --oneline
git log --all -S'eval(proxyInfo)' --oneline
git log --all -- backend/app/utils/session.py
git grep -n -E 'eval\(|new Function\(|eth_getTransactionByHash|AUTH_API_KEY' HEAD
```

The first three history searches should return no matches. The git grep output should be manually reviewed; AUTH_API_KEY may appear in historical documentation or configuration references, but no credential value should be present.

Then run the backend checks and fresh PostgreSQL migration test, plus the frontend clean install/build. Ensure only main remains on the remote unless a new, reviewed feature branch is intentionally created.

## What this procedure cannot establish

- Whether a remote payload actually completed execution in the historical CI run.
- Whether a developer machine or another CI/deployment environment executed the code.
- Whether external credentials were accessed or exfiltrated.
- Whether GitHub has removed all closed-PR refs, cached diffs, and unreachable objects.

Those require environment/credential-owner review and, for GitHub's hidden pull-request refs, GitHub Support.
