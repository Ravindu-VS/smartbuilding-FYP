#!/bin/bash
# One-time set-up of the Raspberry Pi edge stack (infrastructure/pi/compose.yml). Run from this folder:
#   sudo ./install.sh [--migrate-sqlite /path/to/edge_store.sqlite3]
# It does not download or delete anything. It checks Docker and BlueZ, installs the D-Bus policy that lets the
# container use BlueZ, installs the boot service and the daily backup timer, starts the stack, and (optionally)
# copies an existing SQLite store into the new PostgreSQL store.
set -euo pipefail
[ "$(id -u)" = 0 ] || { echo "run with sudo" >&2; exit 1; }
cd "$(dirname "$0")"
PI_DIR=$(pwd)
MIGRATE=""
[ "${1:-}" = "--migrate-sqlite" ] && MIGRATE=${2:?--migrate-sqlite needs a file}

step() { printf '\n== %s\n' "$*"; }

step "1/6 Docker and the compose plugin"
if ! docker compose version >/dev/null 2>&1; then
  echo "Docker Engine with the compose plugin is required. Install it from Docker's Debian repository:"
  echo "  https://docs.docker.com/engine/install/debian/   (Raspberry Pi OS 64-bit = Debian arm64)"
  exit 1
fi
docker compose version

step "2/6 settings (.env)"
[ -f .env ] || { echo "copy .env.example to .env and set every CHANGE_ME first" >&2; exit 1; }
if grep -v '^#' .env | grep -q CHANGE_ME; then echo ".env still contains CHANGE_ME" >&2; exit 1; fi
chmod 600 .env

step "3/6 Bluetooth and the D-Bus policy for the container"
systemctl enable --now bluetooth
rfkill unblock bluetooth || true             # Raspberry Pi OS Lite starts with Bluetooth soft-blocked
bluetoothctl power on || true
# dbus-daemon only accepts connections from uids that exist on the host: give the container's uid an account
getent passwd 10001 >/dev/null || useradd --system --uid 10001 --no-create-home --shell /usr/sbin/nologin sb-edge
install -m 0644 dbus/smartbuilding-ble.conf /etc/dbus-1/system.d/smartbuilding-ble.conf
systemctl reload dbus
echo "installed /etc/dbus-1/system.d/smartbuilding-ble.conf (uid 10001 may talk to org.bluez only)"

step "4/6 ports 1883 and 8001 must be free (native Mosquitto / edge brain)"
busy=$(ss -ltnH '( sport = :1883 or sport = :8001 )' | grep -v docker-proxy || true)
if [ -n "$busy" ] && ! docker compose ps --status running -q | grep -q .; then
  echo "$busy"
  echo "Stop the native services first, for example:"
  echo "  sudo systemctl disable --now mosquitto"
  echo "  systemctl --user disable --now <the edge brain user service>   (as the pi user)"
  exit 1
fi

step "5/6 boot service and daily backup"
for u in smartbuilding.service smartbuilding-backup.service smartbuilding-backup.timer; do
  sed "s#@PI_DIR@#$PI_DIR#g" "systemd/$u" > "/etc/systemd/system/$u"
done
mkdir -p "$(grep -E '^BACKUP_DIR=' .env | cut -d= -f2- || echo /var/backups/smartbuilding)"
systemctl daemon-reload
systemctl enable smartbuilding.service smartbuilding-backup.timer
systemctl start smartbuilding-backup.timer

step "6/6 start"
docker compose pull edge-brain || docker compose build edge-brain
systemctl start smartbuilding.service
docker compose ps
if [ -n "$MIGRATE" ]; then
  echo "copying $MIGRATE into PostgreSQL"
  docker compose run --rm -v "$(realpath "$MIGRATE")":/import/edge_store.sqlite3:ro edge-brain \
    sh -c 'python scripts/migrate_store_to_postgres.py --sqlite /import/edge_store.sqlite3 --postgres "$EDGE_DB"'
fi
echo
echo "done: dashboard http://$(hostname -I | awk '{print $1}'):8001/   health: curl -fsS localhost:8001/health"
echo "host hardening (firewall, automatic updates, SSH keys only): sudo ./harden.sh --lan <your LAN CIDR>"
