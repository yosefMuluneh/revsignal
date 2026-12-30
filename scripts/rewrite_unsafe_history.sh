#!/usr/bin/env bash
set -euo pipefail

REPO_URL="${REPO_URL:-git@github.com:yosefMuluneh/revsignal.git}"
WORK_ROOT="${WORK_ROOT:-$HOME/revsignal-history-cleanup}"
MIRROR_DIR="$WORK_ROOT/revsignal.git"
SAFE_VITE="$WORK_ROOT/vite.config.ts"

if ! command -v git-filter-repo >/dev/null 2>&1; then
  echo "git-filter-repo is required. On Ubuntu: sudo apt install git-filter-repo" >&2
  exit 1
fi

if [[ -e "$WORK_ROOT" ]]; then
  echo "Refusing to overwrite existing work directory: $WORK_ROOT" >&2
  echo "Choose another WORK_ROOT after reviewing the existing backup." >&2
  exit 1
fi

mkdir -p "$WORK_ROOT"
echo "Creating a full mirror backup at $MIRROR_DIR"
git clone --mirror "$REPO_URL" "$MIRROR_DIR"

echo "Saving the current safe Vite configuration before removing its historical versions."
git --git-dir="$MIRROR_DIR" show refs/heads/main:frontend/vite.config.ts > "$SAFE_VITE"
if grep -Eiq 'eval[[:space:]]*\\(|node-fetch|AUTH_API_KEY' "$SAFE_VITE"; then
  echo "Refusing to rewrite: current main Vite config does not pass the safe-config check." >&2
  exit 1
fi
if git --git-dir="$MIRROR_DIR" cat-file -e refs/heads/main:backend/app/utils/session.py 2>/dev/null; then
  echo "Refusing to rewrite: current main still contains the backend loader." >&2
  exit 1
fi

echo "Removing unsafe historical paths from every mirrored branch and tag."
git -C "$MIRROR_DIR" filter-repo --force \
  --path backend/app/utils/session.py \
  --path frontend/vite.config.ts \
  --path frontend/init \
  --path .env \
  --invert-paths

echo "Restoring only the known-safe Vite configuration as a new main commit."
VITE_BLOB="$(git --git-dir="$MIRROR_DIR" hash-object -w "$SAFE_VITE")"
git --git-dir="$MIRROR_DIR" read-tree refs/heads/main
git --git-dir="$MIRROR_DIR" update-index --add --cacheinfo "100644,$VITE_BLOB,frontend/vite.config.ts"
NEW_TREE="$(git --git-dir="$MIRROR_DIR" write-tree)"
MAIN_PARENT="$(git --git-dir="$MIRROR_DIR" rev-parse refs/heads/main)"
NEW_MAIN="$(printf '%s\n' 'security: restore safe Vite config after history rewrite' | git --git-dir="$MIRROR_DIR" commit-tree "$NEW_TREE" -p "$MAIN_PARENT")"
git --git-dir="$MIRROR_DIR" update-ref refs/heads/main "$NEW_MAIN"

echo
echo "Rewritten main commit: $NEW_MAIN"
echo "A full mirror backup remains at: $MIRROR_DIR"
echo
echo "The next step force-updates main and deletes every other branch ref."
echo "This is destructive and invalidates old local clones."
read -r -p "Type REWRITE-AND-DELETE-BRANCHES to continue: " CONFIRM
if [[ "$CONFIRM" != "REWRITE-AND-DELETE-BRANCHES" ]]; then
  echo "Stopped before pushing. The rewritten mirror and backup are preserved at $MIRROR_DIR."
  exit 2
fi

git --git-dir="$MIRROR_DIR" remote remove origin 2>/dev/null || true
git --git-dir="$MIRROR_DIR" remote add origin "$REPO_URL"
git --git-dir="$MIRROR_DIR" push --force origin refs/heads/main:refs/heads/main
git --git-dir="$MIRROR_DIR" push --force --tags origin

while read -r _sha ref; do
  branch="${ref#refs/heads/}"
  if [[ "$branch" != "main" ]]; then
    echo "Deleting stale branch: $branch"
    git --git-dir="$MIRROR_DIR" push origin --delete "$branch"
  fi
done < <(git ls-remote --heads "$REPO_URL")

echo
echo "Verifying the rewritten local history."
if git --git-dir="$MIRROR_DIR" log --all -S'eth_getTransactionByHash' --oneline | grep -q .; then
  echo "Unsafe Ethereum loader content remains in reachable history." >&2
  exit 1
fi
if git --git-dir="$MIRROR_DIR" log --all -S'eval(proxyInfo)' --oneline | grep -q .; then
  echo "Unsafe Vite eval loader content remains in reachable history." >&2
  exit 1
fi
if git --git-dir="$MIRROR_DIR" log --all -- backend/app/utils/session.py | grep -q .; then
  echo "The removed backend loader path remains in reachable history." >&2
  exit 1
fi
if git --git-dir="$MIRROR_DIR" cat-file -e refs/heads/main:backend/app/utils/session.py 2>/dev/null; then
  echo "The current main tree still contains the backend loader." >&2
  exit 1
fi
if git --git-dir="$MIRROR_DIR" show refs/heads/main:frontend/vite.config.ts | grep -Eiq 'eval[[:space:]]*\\(|node-fetch|AUTH_API_KEY'; then
  echo "The restored Vite config failed its safe-config check." >&2
  exit 1
fi

echo "Verified: known loader content is absent from the rewritten branch/tag history."
echo "Verify GitHub PR refs separately; refs/pull/* are controlled by GitHub."
echo "Keep the mirror backup until the rewrite and application checks are confirmed."
