#!/bin/sh
# Backup / restore / restart tests against a disposable stack (project mihwar-ops, port 8092).
# Uses the real deployment/linux/backup.sh and restore.sh. Never touches the normal "mihwar" stack.
set -e
cd "$(dirname "$0")/../.."
export COMPOSE_PROJECT_NAME=mihwar-ops
export MIHWAR_HTTP_PORT=8092
TMP=$(mktemp -d)
export MIHWAR_STORAGE_PATH="$TMP/storage"
mkdir -p "$MIHWAR_STORAGE_PATH/uploads" "$MIHWAR_STORAGE_PATH/reports" "$MIHWAR_STORAGE_PATH/branding"
chmod -R 777 "$MIHWAR_STORAGE_PATH"
docker compose down -v >/dev/null 2>&1 || true
docker compose up -d --no-build
status=0
MIHWAR_OPS_URL=http://localhost:8092 MIHWAR_OPS_ROOT="$(pwd)" \
MIHWAR_OPS_ADMIN_PASSWORD="$(grep '^MIHWAR_INITIAL_ADMIN_PASSWORD=' .env | cut -d= -f2-)" \
  python -m pytest -q -p no:cacheprovider tests/ops "$@" || status=$?
docker compose down -v >/dev/null 2>&1
rm -rf "$TMP" ./backups/before-restore 2>/dev/null || true
rmdir ./backups 2>/dev/null || true
exit $status
