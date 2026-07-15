#!/bin/bash
# ==============================================
# Entrypoint script for the GCM API container.
# Runs migrations then starts the application.
# ==============================================

set -e

echo "⏳ Waiting for PostgreSQL..."
# The depends_on with healthcheck in docker-compose handles this,
# but this is an extra safety net.
sleep 2

echo "🔄 Running database migrations..."
cd /app
alembic upgrade head

echo "🚀 Starting FastAPI server..."
exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
