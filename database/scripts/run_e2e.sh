#!/bin/sh
# Runs the Playwright UI tests against a disposable MIHWAR stack (separate project + volume, port 8090).
# Requires: the backend image already built (docker compose build), a .env with MIHWAR_INITIAL_ADMIN_PASSWORD,
# and `pip install -r backend/requirements-dev.txt && playwright install chromium`.
set -e
cd "$(dirname "$0")/../.."
PW=$(grep '^MIHWAR_INITIAL_ADMIN_PASSWORD=' .env | cut -d= -f2-)
export MIHWAR_HTTP_PORT=8090
# Uploads from the UI tests go to a throw-away folder, never to ./storage.
export MIHWAR_STORAGE_PATH="$(mktemp -d)"
mkdir -p "$MIHWAR_STORAGE_PATH/uploads" "$MIHWAR_STORAGE_PATH/reports" "$MIHWAR_STORAGE_PATH/branding"
chmod -R 777 "$MIHWAR_STORAGE_PATH"
docker compose -p mihwar-e2e down -v >/dev/null 2>&1 || true
docker compose -p mihwar-e2e up -d --no-build
i=0; until curl -sf --noproxy '*' http://localhost:8090/api/health >/dev/null; do i=$((i+1)); [ $i -gt 60 ] && exit 1; sleep 2; done
cd tests/e2e
status=0
MIHWAR_E2E_URL=http://localhost:8090 MIHWAR_E2E_ADMIN_PASSWORD="$PW" python -m pytest -q -p no:cacheprovider "$@" || status=$?
cd ../..
docker compose -p mihwar-e2e down -v >/dev/null 2>&1
rm -rf "$MIHWAR_STORAGE_PATH" 2>/dev/null || true
exit $status
