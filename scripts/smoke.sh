#!/usr/bin/env bash
set -euo pipefail

base="${TRUSTLENS_SMOKE_BASE_URL:-http://127.0.0.1:4180}"
base="${base%/}"
failures=0

if ! command -v curl >/dev/null 2>&1; then
  echo "curl is required for the smoke test." >&2
  exit 1
fi

status() {
  curl -sS -o /dev/null -w '%{http_code}' --max-time 15 "$1" 2>/dev/null || printf '000'
}

expect() {
  local label="$1" want="$2" got="$3"
  if [[ "$got" == "$want" ]]; then
    printf 'ok   %-42s %s\n' "$label" "$got"
  else
    printf 'FAIL %-42s expected %s, got %s\n' "$label" "$want" "$got" >&2
    failures=$((failures + 1))
  fi
}

expect_header() {
  local label="$1" pattern="$2" headers="$3"
  if grep -qi -- "$pattern" <<<"$headers"; then
    printf 'ok   %s\n' "$label"
  else
    printf 'FAIL %s (missing %s)\n' "$label" "$pattern" >&2
    failures=$((failures + 1))
  fi
}

echo "Checking $base"

expect "health" 200 "$(status "$base/api/v1/health")"
expect "capabilities" 200 "$(status "$base/api/v1/capabilities")"
expect "frontend shell" 200 "$(status "$base/")"
expect "scanner deep link" 200 "$(status "$base/scan/url")"
expect "unknown API path" 404 "$(status "$base/api/v1/does-not-exist")"
expect "missing asset" 404 "$(status "$base/missing-asset.js")"
expect "history without key" 401 "$(status "$base/api/v1/scans")"
expect "maintenance without secret" 404 "$(status "$base/api/v1/maintenance/purge")"

if [[ "${TRUSTLENS_SMOKE_HEADERS:-1}" == "1" ]]; then
  api_headers="$(curl -sS -D - -o /dev/null --max-time 15 "$base/api/v1/health" 2>/dev/null || true)"
  expect_header "API request id" "x-request-id:" "$api_headers"
  expect_header "API cache control" "cache-control: no-store" "$api_headers"

  page_headers="$(curl -sS -D - -o /dev/null --max-time 15 "$base/" 2>/dev/null || true)"
  expect_header "nosniff" "x-content-type-options: nosniff" "$page_headers"
  expect_header "frame denial" "x-frame-options: DENY" "$page_headers"
  expect_header "content security policy" "content-security-policy:" "$page_headers"
else
  echo "skip header checks (TRUSTLENS_SMOKE_HEADERS is not 1)"
fi

if [[ -n "${CRON_SECRET:-}" ]]; then
  code="$(curl -sS -o /dev/null -w '%{http_code}' --max-time 30 \
    -H "Authorization: Bearer $CRON_SECRET" "$base/api/v1/maintenance/purge" 2>/dev/null || printf '000')"
  expect "maintenance with secret" 204 "$code"
else
  echo "skip maintenance with secret (CRON_SECRET not set)"
fi

if (( failures > 0 )); then
  printf '\n%d smoke check(s) failed.\n' "$failures" >&2
  exit 1
fi

printf '\nAll smoke checks passed.\n'
