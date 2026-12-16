#!/bin/sh
# Runs inside the "backup" service (postgres:16-alpine): one backup a day at BACKUP_HOUR_UTC,
# keeping the newest BACKUP_KEEP. Same layout as backup.sh so restore.sh can use either.
set -u
umask 077
run_backup() {
  STAMP=$(date -u +%Y%m%d-%H%M%S)
  DEST="/backups/mihwar-$STAMP"
  mkdir -p "$DEST"
  ok=1
  pg_dump -Fc --no-owner -f "$DEST/database.dump" || ok=0
  [ $ok = 1 ] && { pg_restore --list "$DEST/database.dump" > /dev/null || ok=0; }
  [ $ok = 1 ] && { tar -czf "$DEST/storage.tar.gz" -C /storage uploads branding 2>/dev/null \
                   || tar -czf "$DEST/storage.tar.gz" -C /storage uploads || ok=0; }
  if [ $ok = 1 ]; then
    REV=$(psql -tAc "SELECT version_num FROM alembic_version" 2>/dev/null)
    printf "system=MIHWAR\ncreated_utc=%s\nschema_revision=%s\nsource=automatic\n" "$STAMP" "$REV" > "$DEST/backup-info.txt"
    (cd "$DEST" && sha256sum database.dump storage.tar.gz > SHA256SUMS)
    echo "$(date -u) backup ok: $DEST"
  else
    echo "$(date -u) BACKUP FAILED: $DEST" >&2
    mv "$DEST" "$DEST.failed"
  fi
  ls -1d /backups/mihwar-* 2>/dev/null | grep -v failed | sort -r | tail -n +$((BACKUP_KEEP + 1)) | while read -r old; do rm -rf -- "$old"; done
}
if [ "${1:-}" = "--once" ]; then run_backup; exit 0; fi  # manual run / test
echo "MIHWAR backup service: daily at ${BACKUP_HOUR_UTC}:00 UTC, keeping ${BACKUP_KEEP}"
while true; do
  now=$(date -u +%s)
  next=$(date -u -d "@$(( (now / 86400) * 86400 + BACKUP_HOUR_UTC * 3600 ))" +%s 2>/dev/null || echo $((now + 86400)))
  [ "$next" -le "$now" ] && next=$((next + 86400))
  sleep $((next - now))
  run_backup
done
