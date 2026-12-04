#!/usr/bin/env bash
set -euo pipefail

: "${TRUSTLENS_MIGRATION_DATABASE_URL:?Set TRUSTLENS_MIGRATION_DATABASE_URL to a direct connection for the migration role}"

root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

if ! command -v psql >/dev/null 2>&1; then
  echo "psql is required to apply migrations." >&2
  exit 1
fi

for migration in "$root"/backend/sql/*.sql; do
  echo "Applying $(basename "$migration")"
  psql "$TRUSTLENS_MIGRATION_DATABASE_URL" -v ON_ERROR_STOP=1 -f "$migration"
done

echo "Migrations applied."
