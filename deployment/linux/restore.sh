#!/bin/sh
# MIHWAR restore from a backup folder made by backup.sh (or backup_mihwar.bat).
# Usage: deployment/linux/restore.sh <backup-folder> [--yes]
# Replaces ALL current data. A safety backup of the current state is taken first.
set -eu
cd "$(dirname "$0")/../.."
COMPOSE=${MIHWAR_COMPOSE:-docker compose}
STORAGE=${MIHWAR_STORAGE_PATH:-./storage}
SRC=${1:?usage: restore.sh <backup-folder> [--yes]}
[ -f "$SRC/database.dump" ] && [ -f "$SRC/storage.tar.gz" ] || { echo "[X] $SRC is not a MIHWAR backup"; exit 1; }
if [ -f "$SRC/SHA256SUMS" ]; then (cd "$SRC" && sha256sum -c --quiet SHA256SUMS) || { echo "[X] Checksum mismatch"; exit 1; }; fi
if [ "${2:-}" != "--yes" ]; then
  printf "This replaces ALL current MIHWAR data with %s. Type RESTORE to continue: " "$SRC"
  read -r answer
  [ "$answer" = "RESTORE" ] || { echo "Cancelled."; exit 1; }
fi

echo "[..] Safety backup of the current state"
MIHWAR_BACKUP_KEEP=1000 sh deployment/linux/backup.sh ./backups/before-restore

echo "[..] Stopping application (database stays up)"
$COMPOSE stop web backend

echo "[..] Recreating database"
$COMPOSE exec -T db sh -c 'psql -U "$POSTGRES_USER" -d postgres -v ON_ERROR_STOP=1 -c "DROP DATABASE IF EXISTS \"$POSTGRES_DB\" WITH (FORCE)" -c "CREATE DATABASE \"$POSTGRES_DB\" OWNER \"$POSTGRES_USER\""'
$COMPOSE exec -T db sh -c 'pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --no-owner --exit-on-error' < "$SRC/database.dump"

echo "[..] Restoring files"
for d in uploads branding; do
  if [ -d "$STORAGE/$d" ]; then rm -rf -- "$STORAGE/$d.before-restore"; mv "$STORAGE/$d" "$STORAGE/$d.before-restore"; fi
done
tar -xzf "$SRC/storage.tar.gz" -C "$STORAGE"
for d in uploads branding; do rm -rf -- "$STORAGE/$d.before-restore"; done

echo "[..] Starting application (migrations run automatically if the backup is older)"
$COMPOSE up -d backend web
echo "[OK] Restore complete from $SRC"
