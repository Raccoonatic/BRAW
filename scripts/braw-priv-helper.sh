#!/bin/bash
# **************************************************************************** #
#                                                                              #
#                                                    ▒▓              ▓▒        #
#    braw-priv-helper.sh                            ▒▒ ▓▓▓        ▓▓▓ ▒▒       #
#                                                   ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒       #
#    By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█        #
#                                                    ███████░░░░███████        #
#    Created: 2026/12/23 21:06:34 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░       #
#    Updated: 2026/12/24 21:20:29 by Mapache            ▒ ░██  ██░ ▒           #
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
    # Expects a JSON array of IPv4 addresses, e.g. '["1.1.1.1", "1.0.0.1"]'
    UPSTREAMS_RE='^\[("[0-9.]+"(,[[:space:]]*)?)+\]$'
    [[ "${ARG1}" =~ ${UPSTREAMS_RE} ]] || { echo "Invalid upstreams JSON" >&2; exit 2; }
    pihole-FTL --config dns.upstreams "${ARG1}"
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
    # Grant the restricted braw service user read-only group access to Pi-hole DBs.
    id -u braw >/dev/null 2>&1 && getent group pihole >/dev/null 2>&1 && usermod -aG pihole braw || true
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
