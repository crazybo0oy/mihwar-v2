#!/bin/sh
# MIHWAR update on a Linux server: backup, build the new version, apply migrations, restart.
# Usage (from the folder that holds the NEW release files): deployment/linux/update.sh
# .env, ./storage, ./backups and the database volume are kept.
set -eu
cd "$(dirname "$0")/../.."
COMPOSE=${MIHWAR_COMPOSE:-docker compose -f docker-compose.yml -f docker-compose.prod.yml}
export MIHWAR_COMPOSE="$COMPOSE"
echo "[..] Backup before update"
sh deployment/linux/backup.sh
echo "[..] Building and restarting"
$COMPOSE build backend
$COMPOSE up -d
$COMPOSE ps
echo "[OK] Updated. Check: $COMPOSE logs --tail=50 backend"
