#!/bin/bash
# **************************************************************************** #
#                                                                              #
#                                                    ▒▓              ▓▒        #
#    braw-bootstrap.sh                              ▒▒ ▓▓▓        ▓▓▓ ▒▒       #
#                                                   ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒       #
#    By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█        #
#                                                    ███████░░░░███████        #
#    Created: 2026/12/23 19:56:51 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░       #
#    Updated: 2026/12/25 17:22:37 by Mapache            ▒ ░██  ██░ ▒           #
#                                                          ██████              #
#                                                                              #
# **************************************************************************** #

set -euo pipefail

SETUP_DIR="/boot/firmware/braw-setup"
APP_DIR="/opt/pihole-deployer"
CONFIG_DIR="/etc/pihole-deployer"
STATE_DIR="/var/lib/pihole-deployer"
LOG_DIR="/var/log/pihole-deployer"
STATUS_FILE="${STATE_DIR}/bootstrap-status.json"
LOG_FILE="${LOG_DIR}/bootstrap.log"

mkdir -p "${CONFIG_DIR}" "${STATE_DIR}" "${LOG_DIR}"
exec > >(tee -a "${LOG_FILE}") 2>&1

STATUS_PID=""
COMPLETED_STEPS=()

write_status() {
  local stage="$1"
  local percent="$2"
  local state="${3:-running}"
  COMPLETED_STEPS+=("${stage}")
  python3 - "${STATUS_FILE}" "${stage}" "${percent}" "${state}" "${COMPLETED_STEPS[@]}" <<'PY'
import json, os, sys
target, stage, percent, state = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4]
steps = sys.argv[5:]
tmp = target + ".tmp"
with open(tmp, "w", encoding="utf-8") as f:
    json.dump({"stage": stage, "percent": percent, "state": state, "steps": steps}, f, indent=2)
os.replace(tmp, target)
PY
}

cleanup_status_server() {
  if [[ -n "${STATUS_PID}" ]] && kill -0 "${STATUS_PID}" 2>/dev/null; then
    kill "${STATUS_PID}" 2>/dev/null || true
    wait "${STATUS_PID}" 2>/dev/null || true
  fi
}

on_error() {
  write_status "Bootstrap encountered an error (see bootstrap.log)" 100 "failed" || true
}
trap on_error ERR

# 1. Launch the temporary 'Setting Things Up' status page immediately on port 8085.
write_status "Starting BRAW first-boot setup screen" 10
if [[ -f "${SETUP_DIR}/status_server.py" ]]; then
  BRAW_BOOTSTRAP_STATUS="${STATUS_FILE}" python3 "${SETUP_DIR}/status_server.py" &
  STATUS_PID=$!
fi

# 2. Create restricted service user and secure directories.
write_status "Creating restricted BRAW service account and directories" 20
id -u braw >/dev/null 2>&1 || useradd --system --no-create-home --shell /usr/sbin/nologin braw

BRAW_USER="$(python3 -c "import json; print(json.load(open('${SETUP_DIR}/profile.json'))['username'])")"

# Enforce Security Layer 3: remove any passwordless sudo rules.
rm -f /etc/sudoers.d/010_pi-nopasswd /etc/sudoers.d/*nopasswd* || true
if [[ -f /etc/sudoers.d/90-cloud-init-users ]]; then
  sed -i 's/NOPASSWD://g' /etc/sudoers.d/90-cloud-init-users
fi

# Move credentials off the FAT32 boot partition into restricted /etc/pihole-deployer/.
install -m 640 -o root -g braw "${SETUP_DIR}/profile.json" "${CONFIG_DIR}/config.json"
install -m 640 -o root -g braw "${SETUP_DIR}/auth.json" "${CONFIG_DIR}/auth.json"
rm -f "${SETUP_DIR}/auth.json"

chown root:braw "${CONFIG_DIR}"
chmod 770 "${CONFIG_DIR}"
chown -R braw:braw "${STATE_DIR}" "${LOG_DIR}"
chmod 750 "${STATE_DIR}" "${LOG_DIR}"

# 3. Install core OS dependencies (including zsh, avahi-daemon for braw.local, and ssh).
write_status "Installing required Linux packages" 40
export DEBIAN_FRONTEND=noninteractive
apt-get update -y
apt-get install -y \
  git curl python3-venv python3-pip dnsutils iproute2 sqlite3 \
  avahi-daemon zsh openssh-server

systemctl enable --now avahi-daemon.service ssh.service

# 3b. Lock the Pi's detected LAN IP statically so it always requests the same address.
write_status "Locking Raspberry Pi static IP address" 50
lock_static_ip() {
  local iface cidr ip gw nm_con method
  iface="$(ip -o -4 route show to default 2>/dev/null | awk '{print $5; exit}' || true)"
  cidr="$(ip -o -4 addr show dev "${iface}" scope global 2>/dev/null | awk '{print $4; exit}' || true)"
  gw="$(ip -o -4 route show to default dev "${iface}" 2>/dev/null | awk '{print $3; exit}' || true)"

  if [[ -z "${iface}" || -z "${cidr}" || -z "${gw}" ]]; then
    echo "Warning: Could not detect active IPv4 route; skipping static IP lock."
    return 0
  fi

  ip="${cidr%%/*}"
  nm_con=""
  method="none"

  if command -v nmcli >/dev/null 2>&1; then
    nm_con="$(nmcli -t -f NAME,DEVICE con show --active 2>/dev/null | awk -F: -v dev="${iface}" '$2 == dev {print $1; exit}' || true)"
  fi

  # Prevent cloud-init from overwriting our static IP on future reboots.
  mkdir -p /etc/cloud/cloud.cfg.d
  echo "network: {config: disabled}" >/etc/cloud/cloud.cfg.d/99-disable-network-config.cfg

  if [[ -n "${nm_con}" && "${nm_con}" == netplan-* && ! -d "/sys/class/net/${iface}/wireless" ]] && command -v netplan >/dev/null 2>&1; then
    # Ethernet managed by netplan: write a persistent override so reboots keep the static IP.
    cat >/etc/netplan/99-braw-static-ip.yaml <<EOF
network:
  version: 2
  ethernets:
    ${iface}:
      dhcp4: false
      addresses:
        - ${cidr}
      routes:
        - to: default
          via: ${gw}
      nameservers:
        addresses: [1.1.1.1, 1.0.0.1]
EOF
    chmod 600 /etc/netplan/99-braw-static-ip.yaml
    netplan apply || true
    method="netplan"
  elif [[ -n "${nm_con}" ]]; then
    nmcli con mod "${nm_con}" \
      ipv4.addresses "${cidr}" \
      ipv4.gateway "${gw}" \
      ipv4.dns "1.1.1.1 1.0.0.1" \
      ipv4.method manual
    nmcli con up "${nm_con}" || true
    method="nmcli"
  fi

  python3 - "${STATE_DIR}/static-ip.json" "${ip}" "${cidr}" "${gw}" "${iface}" "${nm_con}" "${method}" <<'PY'
import json, os, sys
target, ip, cidr, gw, iface, profile, method = sys.argv[1:8]
tmp = target + ".tmp"
with open(tmp, "w", encoding="utf-8") as f:
    json.dump({
        "configured": method != "none",
        "ip": ip,
        "cidr": cidr,
        "gateway": gw,
        "interface": iface,
        "profile": profile,
        "method": method,
    }, f, indent=2)
    f.write("\n")
os.chmod(tmp, 0o644)
os.replace(tmp, target)
PY
  chown braw:braw "${STATE_DIR}/static-ip.json" || true
}
lock_static_ip || echo "Warning: Static IP auto-lock skipped; keeping current network settings."

# 4. Install Oh My Zsh in unattended mode (fallback gracefully to bash if anything fails).
write_status "Installing Oh My Zsh for ${BRAW_USER}" 60
if [[ ! -d "/home/${BRAW_USER}/.oh-my-zsh" ]]; then
  sudo -u "${BRAW_USER}" env HOME="/home/${BRAW_USER}" RUNZSH=no CHSH=no \
    sh -c "$(curl -fsSL https://raw.githubusercontent.com/ohmyzsh/ohmyzsh/master/tools/install.sh)" "" --unattended \
    && chsh -s "$(command -v zsh)" "${BRAW_USER}" \
    || echo "Warning: Oh My Zsh install skipped; defaulting ${BRAW_USER} to bash."
fi

# 5. Install BRAW application & isolated Python virtual environment (PEP 668 safe).
write_status "Installing BRAW application and Python environment" 75
rm -rf "${APP_DIR}"
mkdir -p "${APP_DIR}"
cp -a "${SETUP_DIR}/repo/." "${APP_DIR}/"

python3 -m venv "${APP_DIR}/.venv"
"${APP_DIR}/.venv/bin/pip" install --upgrade pip
"${APP_DIR}/.venv/bin/pip" install -e "${APP_DIR}"
ln -sf "${APP_DIR}/.venv/bin/braw" /usr/local/bin/braw

# Copy ONLY the three approved brand logos from .assets/ into web static/img/.
"${APP_DIR}/.venv/bin/python" -c \
  "from pathlib import Path; from braw.provisioning.payload import copy_brand_assets; \
   copy_brand_assets(Path('${APP_DIR}'), Path('${APP_DIR}/src/braw/web/static/img'))"

chown -R root:braw "${APP_DIR}"
chmod -R g+rX "${APP_DIR}"
chmod 750 "${APP_DIR}/scripts/braw-priv-helper.sh"
if [[ -f "${APP_DIR}/scripts/braw-update.sh" ]]; then
  chown root:root "${APP_DIR}/scripts/braw-update.sh"
  chmod 750 "${APP_DIR}/scripts/braw-update.sh"
fi

# Grant the restricted braw service user permission to run ONLY our whitelisted helper.
cat >/etc/sudoers.d/braw-helper <<EOF
braw ALL=(root) NOPASSWD: ${APP_DIR}/scripts/braw-priv-helper.sh
EOF
chmod 440 /etc/sudoers.d/braw-helper
visudo -cf /etc/sudoers.d/braw-helper

# 6. Register systemd service so BRAW auto-starts on every boot.
write_status "Registering BRAW background service" 90
cat >/etc/systemd/system/braw.service <<EOF
[Unit]
Description=BRAW — Beginner-friendly Raspberry Pi Ad-blocking Workbench
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=braw
Group=braw
WorkingDirectory=${APP_DIR}
Environment=BRAW_ENV=production
ExecStart=${APP_DIR}/.venv/bin/gunicorn --workers 1 --threads 8 --bind 0.0.0.0:8085 braw.web.wsgi:app
Restart=on-failure
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF

systemctl daemon-reload
systemctl enable braw.service

# 7. Hand off port 8085 from temporary status server to BRAW web service.
write_status "BRAW first-boot provisioning complete!" 100 "ready"
cleanup_status_server
systemctl start braw.service || true

# Clean up copied payload from bootfs now that installation is stored in /opt.
rm -rf "${SETUP_DIR}"
