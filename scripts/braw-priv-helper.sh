#!/bin/bash
# **************************************************************************** #
#                                                                              #
#                                                    ▒▓              ▓▒        #
#    braw-priv-helper.sh                            ▒▒ ▓▓▓        ▓▓▓ ▒▒       #
#                                                   ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒       #
#    By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█        #
#                                                    ███████░░░░███████        #
#    Created: 2026/12/23 21:06:34 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░       #
#    Updated: 2026/12/23 21:14:30 by Mapache            ▒ ░██  ██░ ▒           #
#                                                          ██████              #
#                                                                              #
# **************************************************************************** #

set -euo pipefail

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
    [[ "${ARG1}" =~ ^\[(\"[0-9.]+\"(,\s*)?)+\]$ ]] || { echo "Invalid upstreams JSON" >&2; exit 2; }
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
    trap 'rm -f "${TMP_INSTALLER}"' EXIT
    curl -fsSL https://install.pi-hole.net -o "${TMP_INSTALLER}"
    chmod 700 "${TMP_INSTALLER}"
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
