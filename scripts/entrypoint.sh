#!/usr/bin/env bash
# ==============================================================================
# OBSERVOX Container Entrypoint Script
# Handles graceful signal termination, directory initialization, and service dispatch.
# ==============================================================================

set -eo pipefail

# Ensure essential directories exist
mkdir -p /app/data /app/logs /app/exports /app/models

# Trap SIGINT and SIGTERM for graceful shutdown
trap 'echo "OBSERVOX container stopping gracefully..."; exit 0' SIGINT SIGTERM

SERVICE_MODE="${1:-app}"

echo "Starting OBSERVOX in mode: ${SERVICE_MODE}"

if [ "${SERVICE_MODE}" = "app" ] || [ "${SERVICE_MODE}" = "streamlit" ]; then
    exec streamlit run app.py --server.port=8501 --server.address=0.0.0.0
elif [ "${SERVICE_MODE}" = "api" ] || [ "${SERVICE_MODE}" = "fastapi" ]; then
    exec uvicorn observox.api.app:app --host 0.0.0.0 --port 8000
elif [ "${SERVICE_MODE}" = "both" ]; then
    echo "Launching both FastAPI (8000) and Streamlit (8501)..."
    uvicorn observox.api.app:app --host 0.0.0.0 --port 8000 &
    API_PID=$!
    streamlit run app.py --server.port=8501 --server.address=0.0.0.0 &
    APP_PID=$!
    wait -n $API_PID $APP_PID
else
    exec "$@"
fi

