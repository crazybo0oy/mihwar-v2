#!/bin/sh
# MIHWAR backup: database (pg_dump custom format) + protected files (uploads, branding).
# Usage: deployment/linux/backup.sh [backup-root]      (default: ./backups)
# Keeps the newest MIHWAR_BACKUP_KEEP backups (default 14). Safe to run while the system is in use.
# Compose command can be overridden, e.g. MIHWAR_COMPOSE="docker compose -f docker-compose.yml -f docker-compose.prod.yml"
set -eu
cd "$(dirname "$0")/../.."
COMPOSE=${MIHWAR_COMPOSE:-docker compose}
ROOT=${1:-./backups}
KEEP=${MIHWAR_BACKUP_KEEP:-14}
STORAGE=${MIHWAR_STORAGE_PATH:-./storage}
STAMP=$(date -u +%Y%m%d-%H%M%S)
DEST="$ROOT/mihwar-$STAMP"
umask 077
mkdir -p "$DEST"

echo "[..] Database dump -> $DEST/database.dump"
$COMPOSE exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc --no-owner' > "$DEST/database.dump.part"
mv "$DEST/database.dump.part" "$DEST/database.dump"
# verify the dump can be read back before calling the backup good
$COMPOSE exec -T db pg_restore --list < "$DEST/database.dump" > /dev/null

echo "[..] Files -> $DEST/storage.tar.gz"
mkdir -p "$STORAGE/uploads" "$STORAGE/branding"
tar -czf "$DEST/storage.tar.gz" -C "$STORAGE" uploads branding

REV=$($COMPOSE exec -T db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -tAc "SELECT version_num FROM alembic_version"' | tr -d '\r')
{
  echo "system=MIHWAR"
  echo "created_utc=$STAMP"
  echo "schema_revision=$REV"
  echo "database_bytes=$(wc -c < "$DEST/database.dump")"
  echo "storage_bytes=$(wc -c < "$DEST/storage.tar.gz")"
} > "$DEST/backup-info.txt"
(cd "$DEST" && sha256sum database.dump storage.tar.gz > SHA256SUMS)

# retention: newest $KEEP backups are kept
ls -1d "$ROOT"/mihwar-* 2>/dev/null | sort -r | tail -n +$((KEEP + 1)) | while read -r old; do
  echo "[..] Removing old backup $old"
  rm -rf -- "$old"
done
echo "[OK] Backup complete: $DEST"
