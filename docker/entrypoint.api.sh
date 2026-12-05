#!/bin/sh
set -eu

echo "Running database migrations..."
alembic upgrade head

echo "Starting CrawlForge API..."
exec uvicorn crawlforge.main:app --host "${APP_HOST:-0.0.0.0}" --port "${APP_PORT:-8787}"
