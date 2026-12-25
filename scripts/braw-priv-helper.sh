#!/bin/bash
# **************************************************************************** #
#                                                                              #
#                                                    ▒▓              ▓▒        #
#    braw-priv-helper.sh                            ▒▒ ▓▓▓        ▓▓▓ ▒▒       #
#                                                   ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒       #
#    By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█        #
#                                                    ███████░░░░███████        #
#    Created: 2026/12/23 21:06:34 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░       #
#    Updated: 2026/12/25 18:06:02 by Mapache            ▒ ░██  ██░ ▒           #
#                                                          ██████              #
#                                                                              #
# **************************************************************************** #

set -euo pipefail

# Ensure Pi-hole and APT tools never abort under systemd where no interactive TTY exists.
export TERM="${TERM:-xterm-256color}"
export DEBIAN_FRONTEND="noninteractive"

# BRAW Privileged Helper — strictly whitelisted root operations invoked via sudoers.
# Never passes unchecked input to eval or a shell.

ACTION="${1:-}"
ARG1="${2:-}"

validate_domain() {
  [[ "$1" =~ ^[a-zA-Z0-9.-]{1,253}$ ]] || { echo "Invalid domain" >&2; exit 2; }
}

validate_url() {
  [[ "$1" =~ ^https?://[^[:space:]]+$ ]] || { echo "Invalid blocklist URL" >&2; exit 2; }
}

validate_duration() {
  [[ "$1" =~ ^[1-9][0-9]{0,3}[smh]$ ]] || { echo "Invalid duration" >&2; exit 2; }
}

case "${ACTION}" in
  pihole-enable)
    exec pihole enable
    ;;

  pihole-disable)
    if [[ -n "${ARG1}" ]]; then
      validate_duration "${ARG1}"
      exec pihole disable "${ARG1}"
    else
      exec pihole disable
    fi
    ;;

  pihole-allow)
    validate_domain "${ARG1}"
    exec pihole allow "${ARG1}"
    ;;

  pihole-allow-remove)
    validate_domain "${ARG1}"
    exec pihole allow -d "${ARG1}"
    ;;

  pihole-deny)
    validate_domain "${ARG1}"
    exec pihole deny "${ARG1}"
    ;;

  pihole-deny-remove)
    validate_domain "${ARG1}"
    exec pihole deny -d "${ARG1}"
    ;;

  pihole-blocklist-add)
    validate_url "${ARG1}"
    sqlite3 /etc/pihole/gravity.db "INSERT OR IGNORE INTO adlist (address, enabled, comment) VALUES ('${ARG1//\'/\'\'}', 1, 'Added via BRAW');"
    exec pihole -g
    ;;

  pihole-blocklist-remove)
    validate_url "${ARG1}"
    sqlite3 /etc/pihole/gravity.db "DELETE FROM adlist WHERE address = '${ARG1//\'/\'\'}';"
    exec pihole -g
    ;;

  pihole-gravity)
    exec pihole -g
    ;;

  pihole-set-upstreams)
    # Expects a JSON array of IPv4 addresses with optional #port, e.g. '["127.0.0.1#5335"]'
    UPSTREAMS_RE='^\[("[0-9.]+(#[0-9]{1,5})?"(,[[:space:]]*)?)+\]$'
    [[ "${ARG1}" =~ ${UPSTREAMS_RE} ]] || { echo "Invalid upstreams JSON" >&2; exit 2; }
    pihole-FTL --config dns.upstreams "${ARG1}"
    if [[ "${ARG1}" == *"127.0.0.1#5335"* ]]; then
      # Unbound validates DNSSEC directly; disable duplicate DNSSEC validation in Pi-hole.
      pihole-FTL --config dns.dnssec false
    fi
    exec pihole reloaddns
    ;;

  pihole-set-password)
    # Reads password privately from stdin so it never shows up in ps/process lists.
    IFS= read -r NEW_PASS
    [[ -n "${NEW_PASS}" ]] || { echo "Empty password" >&2; exit 2; }
    exec pihole setpassword "${NEW_PASS}"
    ;;

  pihole-restart-dns)
    exec pihole reloaddns
    ;;

  pihole-install)
    TMP_INSTALLER="$(mktemp /tmp/pihole-install.XXXXXX.sh)"
    PRESEEDED_TOML=0
    cleanup_install() {
      rm -f "${TMP_INSTALLER}"
      # If a fresh install failed before creating the pihole binary, remove our pre-seed
      # so BRAW does not mistake an empty /etc/pihole directory for an installed Pi-hole.
      if [[ "${PRESEEDED_TOML}" -eq 1 ]] && ! command -v pihole >/dev/null 2>&1; then
        rm -f /etc/pihole/pihole.toml
        rmdir /etc/pihole 2>/dev/null || true
      fi
    }
    trap cleanup_install EXIT

    curl -fsSL https://install.pi-hole.net -o "${TMP_INSTALLER}"
    chmod 700 "${TMP_INSTALLER}"

    # Pi-hole v6 unattended install requires a pre-seeded /etc/pihole/pihole.toml on fresh hosts.
    if [[ ! -f /etc/pihole/pihole.toml ]]; then
      DEFAULT_IFACE="$(ip -o -4 route show to default 2>/dev/null | awk '{print $5; exit}' || true)"
      mkdir -p /etc/pihole
      {
        echo "[dns]"
        echo '  upstreams = [ "1.1.1.1", "1.0.0.1" ]'
        if [[ -n "${DEFAULT_IFACE}" ]]; then
          echo "  interface = \"${DEFAULT_IFACE}\""
        fi
      } >/etc/pihole/pihole.toml
      PRESEEDED_TOML=1
    fi

    bash "${TMP_INSTALLER}" --unattended
    # Default Pi-hole v6's native admin interface to High-Contrast Dark mode.
    pihole-FTL --config webserver.interface.theme "high-contrast-dark" || true
    # Grant the restricted braw service user read-only group access to Pi-hole DBs.
    id -u braw >/dev/null 2>&1 && getent group pihole >/dev/null 2>&1 && usermod -aG pihole braw || true
    ;;

  unbound-install)
    # Pre-create Unbound's port 5335 config BEFORE apt installs the package so Debian's
    # post-install hook never collides with Pi-hole on port 53.
    echo "net.core.rmem_max=1048576" >/etc/sysctl.d/99-braw-unbound.conf
    sysctl -q -p /etc/sysctl.d/99-braw-unbound.conf 2>/dev/null || true

    mkdir -p /etc/unbound/unbound.conf.d
    cat >/etc/unbound/unbound.conf.d/pi-hole.conf <<'EOF'
server:
    verbosity: 0
    interface: 127.0.0.1
    port: 5335
    do-ip4: yes
    do-udp: yes
    do-tcp: yes
    do-ip6: no
    prefer-ip6: no

    harden-glue: yes
    harden-dnssec-stripped: yes
    use-caps-for-id: no
    edns-buffer-size: 1232
    prefetch: yes
    num-threads: 1
    so-rcvbuf: 1m

    private-address: 192.168.0.0/16
    private-address: 169.254.0.0/16
    private-address: 172.16.0.0/12
    private-address: 10.0.0.0/8
    private-address: fd00::/8
    private-address: fe80::/10
EOF

    apt-get update -y
    apt-get install -y unbound dns-root-data

    # Prevent Debian openresolv/unbound-resolvconf from hijacking /etc/resolv.conf on port 53.
    systemctl disable --now unbound-resolvconf.service 2>/dev/null || true
    if [[ -f /etc/resolvconf.conf ]]; then
      sed -Ei 's/^unbound_conf=/#unbound_conf=/' /etc/resolvconf.conf
    fi
    rm -f /etc/unbound/unbound.conf.d/resolvconf_resolvers.conf

    unbound-checkconf
    systemctl reset-failed unbound.service 2>/dev/null || true
    systemctl enable unbound.service
    systemctl restart unbound.service
    ;;

  pihole-firebog-import)
    FIREBOG_URL="https://v.firebog.net/hosts/lists.php?type=tick"
    TMP_LISTS="$(mktemp /tmp/firebog-green.XXXXXX.txt)"
    trap 'rm -f "${TMP_LISTS}"' EXIT

    curl -fsSL --max-time 30 "${FIREBOG_URL}" -o "${TMP_LISTS}"
    ADDED=0
    while IFS= read -r line; do
      url="$(printf '%s' "${line}" | tr -d '\r' | xargs)"
      [[ -z "${url}" || "${url}" == \#* ]] && continue
      if [[ "${url}" =~ ^https?://[^[:space:]]+$ ]]; then
        escaped="${url//\'/\'\'}"
        sqlite3 /etc/pihole/gravity.db \
          "INSERT OR IGNORE INTO adlist (address, enabled, comment) VALUES ('${escaped}', 1, 'Firebog Green (BRAW)');"
        ADDED=$((ADDED + 1))
      fi
    done < "${TMP_LISTS}"

    if [[ "${ADDED}" -eq 0 ]]; then
      echo "No valid Firebog green lists were retrieved." >&2
      exit 1
    fi
    echo "Imported ${ADDED} Firebog green blocklists; rebuilding Gravity..."
    exec pihole -g
    ;;

  system-reboot)
    # Schedule reboot 2 seconds out so the HTTP response finishes sending cleanly.
    nohup bash -c "sleep 2 && systemctl reboot" >/dev/null 2>&1 &
    echo "Reboot scheduled"
    ;;

  *)
    echo "Unknown or disallowed action: ${ACTION}" >&2
    exit 1
    ;;
esac
