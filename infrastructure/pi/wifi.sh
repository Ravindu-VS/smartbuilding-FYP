#!/bin/bash
# Wi-Fi networks for the Raspberry Pi (NetworkManager, Raspberry Pi OS Bookworm). The Pi joins the
# highest-priority network in range and falls back to the next one on its own.
#   sudo ./wifi.sh add "<SSID>" <priority>     # asks for the password (not shown, not stored in shell history)
#   sudo ./wifi.sh list                         # saved networks, priorities, the active one, and the Pi's name
# Example: sudo ./wifi.sh add "Dialog 4G 342" 20 ; sudo ./wifi.sh add "Vxha" 10
# The board finds the Pi as <hostname>.local (mDNS, avahi-daemon), so the Pi's address may change between networks.
set -euo pipefail
[ "$(id -u)" = 0 ] || { echo "run with sudo" >&2; exit 1; }
command -v nmcli >/dev/null || { echo "nmcli not found: this needs NetworkManager (Raspberry Pi OS Bookworm)" >&2; exit 1; }

case "${1:-}" in
  add)
    SSID=${2:?usage: sudo ./wifi.sh add \"<SSID>\" <priority>}
    PRIO=${3:-10}
    [[ "$PRIO" =~ ^-?[0-9]+$ ]] || { echo "priority must be a number" >&2; exit 2; }
    read -r -s -p "Password for \"$SSID\": " PSK; echo
    [ ${#PSK} -ge 8 ] || { echo "a WPA password has at least 8 characters" >&2; exit 2; }
    NAME="sb-$SSID"
    if nmcli -t -f NAME connection show | grep -Fxq "$NAME"; then
      nmcli connection modify "$NAME" wifi-sec.psk "$PSK" connection.autoconnect-priority "$PRIO"
      echo "updated \"$SSID\" (priority $PRIO)"
    else
      nmcli connection add type wifi ifname wlan0 con-name "$NAME" ssid "$SSID" \
        wifi-sec.key-mgmt wpa-psk wifi-sec.psk "$PSK" \
        connection.autoconnect yes connection.autoconnect-priority "$PRIO" >/dev/null
      echo "added \"$SSID\" (priority $PRIO)"
    fi
    unset PSK
    # if nothing is connected yet, join now
    if ! nmcli -t -f DEVICE,STATE device | grep -q '^wlan0:connected'; then
      nmcli connection up "$NAME" >/dev/null 2>&1 && echo "connected to \"$SSID\"" || echo "\"$SSID\" not in range now; it will be used when it is"
    fi
    ;;
  list)
    nmcli -f NAME,TYPE,AUTOCONNECT,AUTOCONNECT-PRIORITY connection show | grep -E 'NAME|wifi'
    echo "active: $(nmcli -t -f ACTIVE,SSID dev wifi | awk -F: '$1=="yes"{print $2}')"
    echo "Pi address: $(hostname -I | awk '{print $1}')   mDNS name for secrets.h: $(hostname).local"
    systemctl is-active --quiet avahi-daemon && echo "avahi-daemon: running" || echo "avahi-daemon: NOT running (sudo systemctl enable --now avahi-daemon)"
    ;;
  *) sed -n '2,8p' "$0"; exit 2 ;;
esac
