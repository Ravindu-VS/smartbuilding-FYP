#!/bin/bash
# Host hardening of the Raspberry Pi that runs the edge stack (docs/SECURITY.md, "On the Pi"). Run from this folder:
#   sudo ./harden.sh --lan 192.168.1.0/24            # shows what it would do, changes nothing
#   sudo ./harden.sh --lan 192.168.1.0/24 --apply    # does it
# Steps (each is skipped when already in place, so running it again is harmless):
#   1. automatic security updates (unattended-upgrades)
#   2. firewall: ufw denies incoming connections except SSH, MQTT 1883 and the dashboard 8001 from the LAN
#   3. Docker-published ports: Docker's own iptables rules bypass ufw, so the DOCKER-USER chain gets the same LAN-only
#      rule (re-applied at every boot by smartbuilding-firewall.service)
#   4. SSH: passwords off and root login off, but only when the invoking user already has an authorized key
#      (otherwise this step is skipped, so you cannot lock yourself out)
#   5. fail2ban for SSH
# It installs packages with apt (ufw, unattended-upgrades, fail2ban) and deletes nothing.
set -euo pipefail
cd "$(dirname "$0")"
PI_DIR=$(pwd)
LAN="" APPLY=0
while [ $# -gt 0 ]; do
  case "$1" in
    --lan) LAN=${2:?--lan needs a CIDR such as 192.168.1.0/24}; shift 2 ;;
    --apply) APPLY=1; shift ;;
    *) echo "unknown option $1" >&2; exit 2 ;;
  esac
done
[[ "$LAN" =~ ^([0-9]{1,3}\.){3}[0-9]{1,3}/([0-9]|[12][0-9]|3[0-2])$ ]] || { echo "usage: sudo ./harden.sh --lan <CIDR> [--apply]" >&2; exit 2; }
[ "$(id -u)" = 0 ] || { echo "run with sudo" >&2; exit 1; }
PORTS="22 1883 8001"
ADMIN_USER=${SUDO_USER:-pi}
ADMIN_HOME=$(getent passwd "$ADMIN_USER" | cut -d: -f6 || true)

run() { if [ "$APPLY" = 1 ]; then echo "+ $*"; "$@"; else echo "would run: $*"; fi; }
step() { printf '\n== %s\n' "$*"; }
need_pkg() { dpkg -s "$1" >/dev/null 2>&1 || run apt-get install -y --no-install-recommends "$1"; }
[ "$APPLY" = 1 ] || echo "dry run: nothing is changed (add --apply)"

step "1/5 automatic security updates"
need_pkg unattended-upgrades
if [ "$APPLY" = 1 ]; then
  printf 'APT::Periodic::Update-Package-Lists "1";\nAPT::Periodic::Unattended-Upgrade "1";\n' > /etc/apt/apt.conf.d/20auto-upgrades
  echo "wrote /etc/apt/apt.conf.d/20auto-upgrades"
else
  echo "would write /etc/apt/apt.conf.d/20auto-upgrades (daily package lists and unattended upgrades)"
fi

step "2/5 ufw: deny incoming, allow $PORTS/tcp from $LAN"
need_pkg ufw
run ufw default deny incoming
run ufw default allow outgoing
for p in $PORTS; do run ufw allow from "$LAN" to any port "$p" proto tcp comment smartbuilding; done
run ufw --force enable

step "3/5 Docker-published ports (1883, 8001): LAN only in the DOCKER-USER chain"
FW=/usr/local/sbin/smartbuilding-docker-user
if [ "$APPLY" = 1 ]; then
  cat > "$FW" <<EOF
#!/bin/sh
# Written by infrastructure/pi/harden.sh: packets forwarded to containers must come from $LAN (replies to
# connections the containers opened are allowed). Idempotent; run after Docker starts.
set -e
iptables -N DOCKER-USER 2>/dev/null || true
iptables -N SMARTBUILDING 2>/dev/null || iptables -F SMARTBUILDING
iptables -A SMARTBUILDING -m conntrack --ctstate RELATED,ESTABLISHED -j RETURN
iptables -A SMARTBUILDING -i docker0 -j RETURN
iptables -A SMARTBUILDING -i br-+ -j RETURN
iptables -A SMARTBUILDING -s $LAN -j RETURN
iptables -A SMARTBUILDING -p tcp -m multiport --dports 1883,8001 -j DROP
iptables -C DOCKER-USER -j SMARTBUILDING 2>/dev/null || iptables -I DOCKER-USER 1 -j SMARTBUILDING
EOF
  chmod 0755 "$FW"
  sed "s#@FW@#$FW#g" systemd/smartbuilding-firewall.service > /etc/systemd/system/smartbuilding-firewall.service
  systemctl daemon-reload
  systemctl enable smartbuilding-firewall.service
  if systemctl is-active --quiet docker; then systemctl restart smartbuilding-firewall.service; fi
  echo "installed $FW and smartbuilding-firewall.service"
else
  echo "would install $FW (DOCKER-USER: drop 1883/8001 unless from $LAN) and smartbuilding-firewall.service"
fi

step "4/5 SSH: keys only"
KEYS="$ADMIN_HOME/.ssh/authorized_keys"
if [ -n "$ADMIN_HOME" ] && [ -s "$KEYS" ] && grep -qE '^(ssh-|ecdsa-|sk-)' "$KEYS"; then
  CONF=/etc/ssh/sshd_config.d/50-smartbuilding.conf
  if [ "$APPLY" = 1 ]; then
    mkdir -p /etc/ssh/sshd_config.d
    printf 'PasswordAuthentication no\nKbdInteractiveAuthentication no\nPermitRootLogin no\n' > "$CONF"
    if sshd -t; then systemctl reload ssh 2>/dev/null || systemctl reload sshd 2>/dev/null || true; echo "wrote $CONF"
    else rm -f "$CONF"; echo "sshd rejected the settings; left SSH unchanged" >&2; fi
  else
    echo "would write $CONF (no passwords, no root login); $ADMIN_USER has an authorized key"
  fi
else
  echo "skipped: $ADMIN_USER has no key in $KEYS. Add one first (ssh-copy-id $ADMIN_USER@<pi>), then run again."
fi

step "5/5 fail2ban for SSH"
need_pkg fail2ban
run systemctl enable --now fail2ban

printf '\ndone (%s). Check: sudo ufw status verbose; sudo iptables -L DOCKER-USER -n\n' "$([ "$APPLY" = 1 ] && echo applied || echo dry run)"
echo "Stack folder: $PI_DIR"
