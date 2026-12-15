#!/bin/sh
# Copied from Gorilla Squad (Thebes). Runs before every `wrangler deploy` (wrangler.jsonc "build"), so the live
# database has the new tables before the new code goes out. If a migration fails, the deploy stops.
# Cloudflare's git builds of other branches are previews: those never touch the live database.
set -e
if [ -n "$WORKERS_CI" ] && [ "${WORKERS_CI_BRANCH:-}" != "main" ]; then
  echo "migrations: skipped on branch ${WORKERS_CI_BRANCH:-?} (only main changes the live database)"
  exit 0
fi
echo "migrations: applying to the live database"
CI=true npx wrangler d1 migrations apply patternlock --remote
