# Security

What is protected, how, and what is still open. This is a student research prototype, not a certified system.

## Secrets

| Secret | Kept in | Never in |
|---|---|---|
| Wi-Fi and MQTT credentials of the board | `esp32/esp32_smart_building/secrets.h` (git-ignored, template `secrets.example.h`) | git, logs |
| Container stack passwords and tokens | `.env` (git-ignored, template `.env.example`), random per install | git, images, compose file, logs |
| Kubernetes | `secretGenerator` from git-ignored `overlays/*/secrets.env` and `mqtt.env` → Secrets | manifests |
| Azure | Key Vault (RBAC; the VM reads with its managed identity); GitHub OIDC federation for CI (no client secret) | Terraform state, tfvars in git |
| CI | GitHub Secrets (`AZURE_*`, `VM_SSH_KEY`, `MLFLOW_TRACKING_*`); the stack job generates throw-away secrets and masks them | workflow files |

Further protections:
* `.dockerignore` keeps `.env`, `secrets.h`, `.git` and Terraform state out of build contexts.
* Logs redact secret-looking keys (`monitoring/logs.py`); a test checks that MQTT credentials are never logged.
* The evidence files were scanned for the live `.env` values before commit.

## Network exposure

| Port | Service | Default exposure |
|---|---|---|
| 1883 | MQTT (Mosquitto) | Compose: 127.0.0.1 (`MQTT_BIND` for the LAN); Pi stack: the LAN, password and ACL required |
| 8883 | MQTT over TLS | cloud VM only, NSG allows the edge's public IP only |
| 8001 | edge brain + dashboard | Pi LAN; Compose 127.0.0.1 (`BIND_ADDR`) |
| 8080, 5000, 9090, 9093, 3000 | ML API, MLflow, Prometheus, Alertmanager, Grafana | 127.0.0.1; in the cloud behind a TLS reverse proxy on 443, reachable from your IP only |
| 5432 | PostgreSQL | 127.0.0.1 (Compose), cluster-internal (Kubernetes), not published on the Pi |
| 22 | SSH (cloud VM) | your IP only, keys only, fail2ban |

**Firewall rules.**
* *Azure NSG (Terraform):* allows 22 and 443 from `admin_cidr` and 8883 from `edge_cidr`, and explicitly denies
  everything else from the Internet.
* *On the Pi:* `sudo infrastructure/pi/harden.sh --lan <LAN CIDR>` shows the plan, `--apply` does it:
  * ufw denies incoming connections except 22, 1883 and 8001 from the LAN;
  * the same LAN-only rule for the ports Docker publishes, in the `DOCKER-USER` chain (Docker's own iptables
    rules bypass ufw), re-applied at boot by `smartbuilding-firewall.service`;
  * automatic security updates (unattended-upgrades) and fail2ban for SSH;
  * SSH keys only and no root login, applied only when the user already has an authorized key, so the script cannot
    lock you out.

  Tested in an Ubuntu 24.04 container ([evidence/pi-hardening.txt](evidence/pi-hardening.txt)), not yet on the Pi.

**Segmentation.**
* *Compose:* three networks (`edge`, `backend`, `monitoring`). PostgreSQL and MLflow are not on the `edge`
  network, so the MQTT side cannot reach them directly.
* *Kubernetes:* default-deny ingress NetworkPolicies, then explicit allows:
  * PostgreSQL ← MLflow and ingestion
  * MLflow ← trainer, ML API and the ingress controller
  * ML API ← ingestion and the ingress controller
  * MQTT ← the bridge

## Authentication and authorization

**MQTT.** Anonymous access is off. There are three users with an ACL (`edge/mqtt/mosquitto/acl`):
* `device`: publishes its telemetry, status and acks; reads commands.
* `ingest`: read-only.
* `edge`: full access under `sb/v1/#`.

The edge brain validates every message's schema, room, `msg_id` and value ranges before using it (same code in
ingestion).

**Other services.**

| Service | Access control |
|---|---|
| Grafana | Admin password from `.env`; sign-up and anonymous access off |
| PostgreSQL | One role per service (`mlflow`, `ingest`, `edge`) owning only its own database; `grafana_ro` read-only; `PUBLIC` revoked. The store's status output never shows the password. |
| BLE on the Pi | The edge-brain container talks to BlueZ through the host's D-Bus socket; a D-Bus policy allows its uid to reach `org.bluez` and nothing else. No privileged mode, capabilities dropped, `no-new-privileges`. |
| ML API | `POST /model/reload` needs `X-Admin-Token` (compared in constant time) and is disabled while unset |
| Edge brain | Model promote/rollback need `ADMIN_TOKEN` when set |
| MLflow | MLflow's basic-auth app (`infrastructure/mlflow`): `admin` (trainer, operators) and the read-only `ml-api` user, passwords from `.env` / the Kubernetes secret, user store rebuilt at every start. Readers cannot change or delete what the admin created. `/health` is open; Prometheus reads the metrics on the internal port 5001, which is never published. Allowed-hosts list against DNS rebinding. Still reached only through localhost, the cluster or the TLS proxy with your IP. |

## TLS strategy

| Link | Protection |
|---|---|
| Board ↔ Pi | MQTT on the local network without TLS (the firmware uses a plain `WiFiClient`). The firmware sends `MQTT_USERNAME`/`MQTT_PASSWORD` from `secrets.h`: the `device` user of the Pi stack, whose broker has `allow_anonymous false` and the ACL. `WiFiClientSecure` with the Pi's CA certificate is the next step if the LAN is shared. |
| Pi → cloud | Mosquitto bridge over TLS 8883 (`edge/mqtt/mosquitto/bridge-to-cloud.conf.example`, `tls-listener.conf.example`). Certificates: Let's Encrypt for a DNS name, or a private CA. |
| Browser → cloud UIs | TLS reverse proxy on 443 (Caddy or Traefik with Let's Encrypt), source-restricted by the NSG. Kubernetes: add a `tls:` section to the Ingress with cert-manager. |
| Inside the cloud host or cluster | Plain HTTP on private networks |

## Containers and supply chain

**Container hardening.**
* Non-root users (uid 10001) in every image built here.
* Kubernetes: `runAsNonRoot`, no privilege escalation, capabilities dropped, seccomp RuntimeDefault, read-only root
  filesystem where the app allows it, and resource limits.

**Supply chain.**
* Dependencies are pinned (`requirements/*.txt`, image tags, workflow action versions).
* Images are scanned with Trivy in CI. The report lists fixable HIGH and CRITICAL findings; the build fails on a
  fixable CRITICAL unless `.trivyignore` accepts it (each entry with a reason and a review date).
* Dependencies are audited in CI: `pip-audit` on every `requirements/*.txt` (fails on any known vulnerability) and
  `npm audit` on the dashboard's production packages (fails on high or critical). On 29 Nov 2026 both were clean
  after the dashboard moved to Next.js 16.4.6.
* Dockerfiles are linted with hadolint.
* Models are stored in skops format, so loading one cannot run arbitrary code (unlike pickle). Only two reviewed
  scikit-learn tree types are trusted.
* MLflow and the trainer have telemetry disabled.

## Open items

* Board ↔ Pi MQTT runs without TLS on the LAN. The Pi stack requires passwords and the ACL; a Pi still on the native
  set-up keeps its anonymous broker until it moves to `infrastructure/pi/`.
* The Trivy gate has not run yet: it runs in the first CI build after the push. If a base image has a fixable
  CRITICAL that day, update the image or accept it in `.trivyignore` with a reason.
* `harden.sh` and the container stack have not been run on the Raspberry Pi itself yet.
* MLflow's basic auth is a shared-password scheme; for more users put an OAuth proxy in front of it.
