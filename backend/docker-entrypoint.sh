#!/bin/sh
# Apply database migrations and bootstrap reference data, then start the server.
set -e
echo "[mihwar] applying database migrations..."
alembic upgrade head
echo "[mihwar] bootstrapping roles, permissions and settings..."
python -m app.cli bootstrap
exec "$@"
