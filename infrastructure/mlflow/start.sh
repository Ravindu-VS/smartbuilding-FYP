#!/bin/sh
# MLflow tracking server + model registry behind MLflow's basic-auth app (see basic_auth.ini).
# The user store lives in /tmp/mlflow-auth and is rebuilt from the environment at every start.
set -eu
: "${MLFLOW_BACKEND_STORE_URI:?MLFLOW_BACKEND_STORE_URI is required}"
: "${MLFLOW_AUTH_ADMIN_PASSWORD:?MLFLOW_AUTH_ADMIN_PASSWORD is required (MLFLOW_ADMIN_PASSWORD in .env)}"
AUTH_DIR=/tmp/mlflow-auth
mkdir -p "$AUTH_DIR"
rm -f "$AUTH_DIR/basic_auth.db" "$AUTH_DIR/ready"
export MLFLOW_AUTH_CONFIG_PATH="${MLFLOW_AUTH_CONFIG_PATH:-/etc/mlflow/basic_auth.ini}"
if [ -z "${MLFLOW_FLASK_SERVER_SECRET_KEY:-}" ]; then
  # CSRF key for the auth app; one server per container, so a key per start is enough
  MLFLOW_FLASK_SERVER_SECRET_KEY=$(python -c 'import secrets; print(secrets.token_hex(32))')
  export MLFLOW_FLASK_SERVER_SECRET_KEY
fi
mlflow server --app-name basic-auth --host 0.0.0.0 --port 5000 \
  --backend-store-uri "$MLFLOW_BACKEND_STORE_URI" --artifacts-destination /mlartifacts --serve-artifacts \
  --expose-prometheus /tmp/mlflow-metrics --allowed-hosts "${MLFLOW_ALLOWED_HOSTS:-*}" \
  --workers "${MLFLOW_WORKERS:-1}" &
pid=$!
# /metrics on 5000 needs the admin login; the same metrics are served without one on 5001 (internal only)
python /etc/mlflow/metrics_exporter.py &
trap 'kill -TERM "$pid" 2>/dev/null' TERM INT
if ! python /etc/mlflow/ensure_users.py; then
  kill -TERM "$pid" 2>/dev/null || true
  wait "$pid" || true
  exit 1
fi
wait "$pid"
