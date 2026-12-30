#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SCRIPT="$ROOT/scripts/rewrite_unsafe_history.sh"
WORK="$(mktemp -d)"
REMOTE="$WORK/remote.git"
SEED="$WORK/seed"
VERIFY="$WORK/verify"

cleanup() {
  rm -rf "$WORK"
}
trap cleanup EXIT

git init --bare "$REMOTE" >/dev/null
git init -b main "$SEED" >/dev/null
git -C "$SEED" config user.name "History Rewrite Test"
git -C "$SEED" config user.email "history-rewrite-test@example.invalid"

mkdir -p "$SEED/backend/app/utils" "$SEED/frontend"
printf '%s\n' 'safe history fixture' > "$SEED/README.md"
printf '%s\n' 'BACKEND_LOADER_MARKER' > "$SEED/backend/app/utils/session.py"
printf '%s\n' 'VITE_LOADER_MARKER' > "$SEED/frontend/vite.config.ts"
printf '%s\n' 'obfuscated bootstrap fixture' > "$SEED/frontend/init"
printf '%s\n' 'AUTH_API_KEY=placeholder' > "$SEED/.env"
git -C "$SEED" add .
git -C "$SEED" commit -m "fixture: add unsafe historical code" >/dev/null
git -C "$SEED" branch legacy-unsafe

rm "$SEED/backend/app/utils/session.py" "$SEED/frontend/init" "$SEED/.env"
cat > "$SEED/frontend/vite.config.ts" <<'VITE'
import { defineConfig } from "vite";
export default defineConfig({});
VITE
git -C "$SEED" add -A
git -C "$SEED" commit -m "security: remove unsafe code from current tree" >/dev/null
git -C "$SEED" remote add origin "$REMOTE"
git -C "$SEED" push origin main legacy-unsafe >/dev/null

printf '%s\n' 'REWRITE-AND-DELETE-BRANCHES' | \
  REPO_URL="$REMOTE" WORK_ROOT="$WORK/rewrite" bash "$SCRIPT"

REMOTE_HEADS="$(git ls-remote --heads "$REMOTE" | awk '{print $2}')"
if [[ "$REMOTE_HEADS" != "refs/heads/main" ]]; then
  echo "Expected only main after rewrite; found: $REMOTE_HEADS" >&2
  exit 1
fi

git clone "$REMOTE" "$VERIFY" >/dev/null
if git -C "$VERIFY" log --all -S'BACKEND_LOADER_MARKER' --oneline | grep -q .; then
  echo "Unsafe backend loader content survived the rewrite." >&2
  exit 1
fi
if git -C "$VERIFY" log --all -S'VITE_LOADER_MARKER' --oneline | grep -q .; then
  echo "Unsafe Vite loader content survived the rewrite." >&2
  exit 1
fi
for unsafe_path in backend/app/utils/session.py frontend/init .env; do
  if git -C "$VERIFY" log --all -- "$unsafe_path" | grep -q .; then
    echo "Removed unsafe path survived the rewrite: $unsafe_path" >&2
    exit 1
  fi
done
if [[ -e "$VERIFY/backend/app/utils/session.py" || -e "$VERIFY/frontend/init" || -e "$VERIFY/.env" ]]; then
  echo "A removed unsafe path exists in the rewritten main tree." >&2
  exit 1
fi
if grep -Eiq 'eval[[:space:]]*\(|node-fetch|AUTH_API_KEY' "$VERIFY/frontend/vite.config.ts"; then
  echo "The safe Vite config was not restored correctly." >&2
  exit 1
fi

echo "History rewrite fixture passed."
