"""Create MLflow's read-only service users from the environment once the server answers, then mark it ready.

Run by start.sh at every start (the user store is rebuilt each time). MLflow creates the admin itself from
MLFLOW_AUTH_ADMIN_PASSWORD. Passwords are never printed. Exit status 1 stops the container.
"""
import os
import sys
import time
import urllib.request

URL = os.environ.get("MLFLOW_LOCAL_URL", "http://127.0.0.1:5000")
READY = os.environ.get("MLFLOW_AUTH_READY_FILE", "/tmp/mlflow-auth/ready")
# user -> (password variable, required)
USERS = {"ml-api": ("MLFLOW_READER_PASSWORD", True)}


def wait_healthy(timeout_s: float = 300.0) -> None:
    end = time.time() + timeout_s
    while time.time() < end:
        try:
            if urllib.request.urlopen(URL + "/health", timeout=3).status == 200:
                return
        except OSError:
            pass
        time.sleep(2)
    raise RuntimeError(f"MLflow did not answer {URL}/health within {timeout_s:.0f} s")


def main() -> int:
    wait_healthy()
    os.environ["MLFLOW_TRACKING_USERNAME"] = os.environ.get("MLFLOW_AUTH_ADMIN_USERNAME", "admin")
    os.environ["MLFLOW_TRACKING_PASSWORD"] = os.environ["MLFLOW_AUTH_ADMIN_PASSWORD"]
    from mlflow.server.auth.client import AuthServiceClient
    client = AuthServiceClient(URL)
    for user, (var, required) in USERS.items():
        password = os.environ.get(var, "")
        if not password and not required:
            print(f"ensure_users: {var} not set, no '{user}' user")
            continue
        if len(password) < 12:
            print(f"ensure_users: {var} is missing or shorter than 12 characters", file=sys.stderr)
            return 1
        client.create_user(user, password)
        print(f"ensure_users: MLflow user '{user}' created (read-only)")
    with open(READY, "w") as f:
        f.write("ok\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
