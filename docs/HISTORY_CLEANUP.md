# Git History Cleanup Procedure

 > **Status:** PR #12 is merged and the script passed its isolated CI fixture. The real repository history rewrite has not yet been executed. Do not claim the repository history is clean until it has been run and verified.

## Why this is required

The current main tree no longer contains the unsafe loader, but the Git ancestry still does. The original Stage 1 commit contains:

- backend/app/utils/session.py, which performed import-time network retrieval and attempted to execute JavaScript obtained from an Ethereum transaction using Node.
- An unsafe historical version of frontend/vite.config.ts, which decoded AUTH_API_KEY, fetched JavaScript, and evaluated it.

The recovery branch does not copy either mechanism. The old branch refs were reset to secure main, but the historical commits remain in main ancestry and may also remain behind closed pull-request refs.

## Historical execution finding

The unsafe loader is present in commit 8a2e371cb9bbaad128dbf4bcbe3ce5a09ec8e9d6 in current main ancestry. That commit is distinct from PR #7's recorded head 9379ebfe9565d91dd54ef2a3d8ff20eb4d934015 and recorded merge commit 829bac270aedd51af88f5e41ef2acae5d18353d6; those PR #7 trees do not contain the loader. The reason for the divergent commit in main history is not established.

The inspected CI runs do not establish remote payload execution:
- PR #7's successful CI run 50032547800 used the clean PR head, not the unsafe 8a2e commit.
- The main push run 51788641956 on 8a2e failed backend Ruff before pytest, so the backend import-time loader was not invoked by that run.
- The frontend build loaded the unsafe Vite config, emitted a direct-eval warning, then failed at atob() with InvalidCharacterError before remote fetch/eval.
- PR #8 and #9 CI runs also failed backend lint before tests and frontend build at atob().

Therefore, remote payload execution is unproven, not confirmed. Local/deployment execution remains unknown. The tracked root .env placeholder was reported by PR #10 as empty; that does not rule out local .env files, other CI contexts, or environment variables.

## Preconditions

1. PR #12 is merged after all CI checks passed. Review its implementation and run the post-rewrite local checks before production use.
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
- Creates an untouched original mirror backup in ~/revsignal-history-cleanup/original.git and a separate rewritten mirror in ~/revsignal-history-cleanup/rewritten.git.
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

The first three history searches should return no matches. The git grep output should be manually reviewed; the history-rewrite script intentionally contains loader signatures as search strings. AUTH_API_KEY may appear in configuration references, but no credential value should be present.

If Gitleaks is installed, scan the rewritten repository history:

```bash
gitleaks git --redact --verbose .
```

Investigate every finding. Do not add broad allowlist entries merely to silence the scanner.

Then run the backend checks and fresh PostgreSQL migration test, plus the frontend clean install/build. Ensure only main remains on the remote unless a new, reviewed feature branch is intentionally created.

## What this procedure cannot establish

- Whether a remote payload actually completed execution in the historical CI run.
- Whether a developer machine or another CI/deployment environment executed the code.
- Whether external credentials were accessed or exfiltrated.
- Whether GitHub has removed all closed-PR refs, cached diffs, and unreachable objects.

Those require environment/credential-owner review and, for GitHub's hidden pull-request refs, GitHub Support.
