#!/bin/bash
# **************************************************************************** #
#                                                                              #
#                                                    ▒▓              ▓▒        #
#    braw-update.sh                                 ▒▒ ▓▓▓        ▓▓▓ ▒▒       #
#                                                   ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒       #
#    By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█        #
#                                                    ███████░░░░███████        #
#    Created: 2026/12/25 17:05:00 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░       #
#    Updated: 2026/12/25 18:40:24 by Mapache            ▒ ░██  ██░ ▒           #
#                                                          ██████              #
#                                                                              #
# **************************************************************************** #

set -euo pipefail

# BRAW Self-Updater — downloads the latest code from GitHub and atomically swaps
# /opt/pihole-deployer while preserving credentials, SQLite state, Pi-hole, and .venv.

if [[ "$(id -u)" -ne 0 ]]; then
  echo "Error: braw-update.sh must be run with sudo (or via 'braw update')." >&2
  exit 1
fi

REPO_SLUG="Raccoonatic/BRAW"
BRANCH="${1:-main}"
APP_DIR="/opt/pihole-deployer"
STATE_DIR="/var/lib/pihole-deployer"
STAGE_DIR="${APP_DIR}.new"
BACKUP_DIR="${APP_DIR}.bak"

# Strict ref validation (blocks shell/path traversal tricks).
REF_RE='^[a-zA-Z0-9._/-]{1,64}$'
if [[ ! "${BRANCH}" =~ ${REF_RE} ]] || [[ "${BRANCH}" == *".."* ]] || [[ "${BRANCH}" == /* ]]; then
  echo "Error: Invalid branch or tag name: ${BRANCH}" >&2
  exit 2
fi

if [[ ! -d "${APP_DIR}" ]] || [[ ! -d "${APP_DIR}/.venv" ]]; then
  echo "Error: Production BRAW installation not found at ${APP_DIR}." >&2
  exit 1
fi

TMP_DIR="$(mktemp -d /tmp/braw-update.XXXXXX)"
SWAPPED=0
VENV_MOVED=0

cleanup() {
  rm -rf "${TMP_DIR}"
}

rollback_on_error() {
  echo "" >&2
  echo "[!] Update encountered an error. Restoring previous working BRAW version..." >&2
  if [[ "${SWAPPED}" -eq 1 ]] && [[ -d "${BACKUP_DIR}" ]]; then
    if [[ -d "${APP_DIR}/.venv" ]] && [[ ! -d "${BACKUP_DIR}/.venv" ]]; then
      mv "${APP_DIR}/.venv" "${BACKUP_DIR}/.venv" || true
    fi
    rm -rf "${APP_DIR}" || true
    mv "${BACKUP_DIR}" "${APP_DIR}" || true
  elif [[ "${VENV_MOVED}" -eq 1 ]] && [[ -d "${STAGE_DIR}/.venv" ]] && [[ ! -d "${APP_DIR}/.venv" ]]; then
    mv "${STAGE_DIR}/.venv" "${APP_DIR}/.venv" || true
  fi
  rm -rf "${STAGE_DIR}" "${TMP_DIR}" || true
  echo "[!] Rollback complete. Your previous BRAW installation is intact." >&2
}

trap cleanup EXIT
trap rollback_on_error ERR

TARBALL_URL="https://github.com/${REPO_SLUG}/archive/refs/heads/${BRANCH}.tar.gz"
API_URL="https://api.github.com/repos/${REPO_SLUG}/commits/${BRANCH}"

echo "=== BRAW Updater (${REPO_SLUG} @ ${BRANCH}) ==="
echo "[1/6] Downloading latest release snapshot from GitHub..."
curl -fsSL --max-time 60 "${TARBALL_URL}" -o "${TMP_DIR}/braw.tar.gz"

echo "[2/6] Extracting and verifying package integrity..."
mkdir -p "${TMP_DIR}/extract"
tar -xzf "${TMP_DIR}/braw.tar.gz" -C "${TMP_DIR}/extract"
EXTRACTED_ROOT="$(find "${TMP_DIR}/extract" -mindepth 1 -maxdepth 1 -type d | head -n 1)"

if [[ -z "${EXTRACTED_ROOT}" ]] \
  || [[ ! -f "${EXTRACTED_ROOT}/pyproject.toml" ]] \
  || [[ ! -f "${EXTRACTED_ROOT}/src/braw/__init__.py" ]] \
  || [[ ! -f "${EXTRACTED_ROOT}/scripts/braw-priv-helper.sh" ]]; then
  echo "Error: Downloaded archive is missing core BRAW files. Aborting safely." >&2
  exit 1
fi

rm -rf "${STAGE_DIR}"
mkdir -p "${STAGE_DIR}"
cp -a "${EXTRACTED_ROOT}/." "${STAGE_DIR}/"
rm -rf "${STAGE_DIR}/.git" "${STAGE_DIR}/.dev-data" "${STAGE_DIR}/.braw-tools" "${STAGE_DIR}/.venv"

DEPS_CHANGED=1
if cmp -s "${APP_DIR}/pyproject.toml" "${STAGE_DIR}/pyproject.toml"; then
  DEPS_CHANGED=0
fi

echo "[3/6] Swapping application files (keeping credentials, database, and Pi-hole untouched)..."
rm -rf "${BACKUP_DIR}"
mv "${APP_DIR}/.venv" "${STAGE_DIR}/.venv"
VENV_MOVED=1
mv "${APP_DIR}" "${BACKUP_DIR}"
mv "${STAGE_DIR}" "${APP_DIR}"
SWAPPED=1

echo "[4/6] Syncing Python environment and brand assets..."
if [[ "${DEPS_CHANGED}" -eq 1 ]]; then
  echo "      pyproject.toml changed — updating Python dependencies..."
  "${APP_DIR}/.venv/bin/pip" install -e "${APP_DIR}"
else
  echo "      Dependencies unchanged — keeping existing virtual environment."
fi

"${APP_DIR}/.venv/bin/python" -c \
  "from pathlib import Path; from braw.provisioning.payload import copy_brand_assets; \
   copy_brand_assets(Path('${APP_DIR}'), Path('${APP_DIR}/src/braw/web/static/img'))"

echo "[5/6] Refreshing permissions and CLI symlink..."
chown -R root:braw "${APP_DIR}"
chmod -R g+rX "${APP_DIR}"
chmod 750 "${APP_DIR}/scripts/braw-priv-helper.sh"
if [[ -f "${APP_DIR}/scripts/braw-update.sh" ]]; then
  chown root:root "${APP_DIR}/scripts/braw-update.sh"
  chmod 750 "${APP_DIR}/scripts/braw-update.sh"
fi
ln -sf "${APP_DIR}/.venv/bin/braw" /usr/local/bin/braw

# Record installed commit metadata (best-effort; never fails the update if API is rate-limited).
COMMIT_JSON="$(curl -fsSL --max-time 8 -H 'User-Agent: BRAW-Updater' "${API_URL}" 2>/dev/null || true)"
mkdir -p "${STATE_DIR}"
"${APP_DIR}/.venv/bin/python" - "${STATE_DIR}/version.json" "${REPO_SLUG}" "${BRANCH}" "${COMMIT_JSON}" <<'PY'
import json, os, sys
from datetime import datetime, timezone

target, repo, branch, raw_api = sys.argv[1:5]
sha = ""
message = ""
if raw_api.strip():
    try:
        parsed = json.loads(raw_api)
        sha = str(parsed.get("sha", ""))
        message = str(parsed.get("commit", {}).get("message", "")).splitlines()[0]
    except Exception:
        pass

payload = {
    "repo": repo,
    "branch": branch,
    "commit_sha": sha,
    "commit_short": sha[:7] if sha else "",
    "commit_message": message,
    "updated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
}
tmp = target + ".tmp"
with open(tmp, "w", encoding="utf-8") as f:
    json.dump(payload, f, indent=2)
    f.write("\n")
os.chmod(tmp, 0o644)
os.replace(tmp, target)
PY
chown braw:braw "${STATE_DIR}/version.json" 2>/dev/null || true
install -m 644 -o root -g braw "${STATE_DIR}/version.json" "${APP_DIR}/version.json" || true

# Clean up backup after every step succeeded.
rm -rf "${BACKUP_DIR}"
trap - ERR

echo "[6/6] Update complete! Restarting braw.service in 2 seconds..."
echo "      (If you ran this inside BRAW's web terminal, refresh your browser in ~5 seconds.)"
nohup bash -c "sleep 2 && systemctl restart braw.service" >/dev/null 2>&1 &
