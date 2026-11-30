"""Serve the MLflow server's Prometheus metrics on an internal port without a login.

MLflow's basic-auth app protects /metrics on port 5000 for every user but the admin. The server writes its
metrics as multiprocess files (mlflow server --expose-prometheus /tmp/mlflow-metrics); this reads those files
and serves them on port 5001, which is reachable only inside the backend network (never published). The
metrics hold request counts and latencies per endpoint, no data and no credentials.
"""
import os
import time

from prometheus_client import CollectorRegistry, multiprocess, start_http_server

PATH = os.environ.get("MLFLOW_METRICS_DIR", "/tmp/mlflow-metrics")
PORT = int(os.environ.get("MLFLOW_METRICS_PORT", "5001"))

if __name__ == "__main__":
    os.makedirs(PATH, exist_ok=True)
    registry = CollectorRegistry()
    multiprocess.MultiProcessCollector(registry, path=PATH)
    start_http_server(PORT, registry=registry)
    while True:
        time.sleep(3600)
