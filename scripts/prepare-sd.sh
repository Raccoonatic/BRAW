#!/bin/bash
# **************************************************************************** #
#                                                                              #
#                                                    ▒▓              ▓▒        #
#    prepare-sd.sh                                  ▒▒ ▓▓▓        ▓▓▓ ▒▒       #
#                                                   ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒       #
#    By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█        #
#                                                    ███████░░░░███████        #
#    Created: 2026/12/23 19:55:26 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░       #
#    Updated: 2026/12/24 11:57:40 by Mapache            ▒ ░██  ██░ ▒           #
#                                                          ██████              #
#                                                                              #
# **************************************************************************** #

#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TOOLS_DIR="${REPO_ROOT}/.braw-tools"
IMAGER_FILE="${TOOLS_DIR}/rpi-imager.AppImage"
IMAGER_MARKER="${TOOLS_DIR}/.imager-ready"

print_imager_instructions() {
  cat <<'EOF'

======================================================================
  NEXT STEPS IN RASPBERRY PI IMAGER
======================================================================
  1. Device  : Choose "Raspberry Pi 4"
  2. OS      : Choose "Raspberry Pi OS (other)" -> "Raspberry Pi OS Lite (64-bit)"
  3. Storage : Select your 64 GB microSD card (double-check it's the right drive!)
  4. Custom  : SKIP OS customisation in Imager (BRAW configures everything for you!)
  5. Write   : Wait for writing + verification to finish.
  6. Re-plug : Unplug the microSD card from your PC, wait 3 seconds, plug it back in,
               and run ./scripts/prepare-sd.sh again.
======================================================================
EOF
}

print_final_instructions() {
  cat <<'EOF'

======================================================================
  ALL SET! PLUG-AND-PLAY BOOT INSTRUCTIONS
======================================================================
  1. Safely eject the microSD card from this computer.
  2. Insert the microSD card into your Raspberry Pi 4.
  3. Connect Ethernet (if chosen) and plug in the 15 W USB-C power supply.
  4. Wait 3-5 minutes, then open this link from any computer on your network:

       http://braw.local:8085

     At first the link will be unreachable while the Pi boots. Soon you will
     see a live "Setting Things Up" progress screen. Allow up to 15 minutes
     total for background setup to finish and show your login screen.

  TROUBLESHOOTING (If still unreachable after 15 minutes):
  - Make sure your computer is not on a VPN or Guest Wi-Fi.
  - Find the Pi's numeric IP address in your router's connected devices list
    (look for "braw"), OR plug the included Micro HDMI cable into a TV/monitor
    to check the Pi's IP address, then open:  http://<PI_IP_ADDRESS>:8085
======================================================================
EOF
}

apt_pkg_installed() {
  dpkg -s "$1" >/dev/null 2>&1
}

apt_pkg_available() {
  apt-cache show "$1" >/dev/null 2>&1
}

# Install any missing base or Qt6 desktop libraries upfront on Debian/Ubuntu PCs.
ensure_linux_deps() {
  if ! command -v apt-get >/dev/null 2>&1 || ! command -v dpkg >/dev/null 2>&1; then
    return 0
  fi

  local candidates=(
    curl
    python3
    openssl
    libxcb-cursor0
    libxcb-icccm4
    libxcb-keysyms1
    libxcb-shape0
    libxcb-xinerama0
    libxkbcommon-x11-0
    libegl1
    libopengl0
  )

  local missing=()
  local pkg
  for pkg in "${candidates[@]}"; do
    if ! apt_pkg_installed "${pkg}"; then
      missing+=("${pkg}")
    fi
  done

  # AppImages require FUSE2 (named libfuse2t64 on Ubuntu 24.04+/26.04, libfuse2 on older).
  if ! apt_pkg_installed libfuse2t64 && ! apt_pkg_installed libfuse2; then
    if apt_pkg_available libfuse2t64; then
      missing+=(libfuse2t64)
    elif apt_pkg_available libfuse2; then
      missing+=(libfuse2)
    fi
  fi

  if [[ "${#missing[@]}" -eq 0 ]]; then
    return 0
  fi

  echo "Installing required Linux dependencies: ${missing[*]}"
  sudo apt-get update -y

  # Filter to packages present in this distro's apt catalog so apt-get never aborts.
  local installable=()
  for pkg in "${missing[@]}"; do
    if apt_pkg_available "${pkg}"; then
      installable+=("${pkg}")
    fi
  done

  if [[ "${#installable[@]}" -gt 0 ]]; then
    sudo apt-get install -y "${installable[@]}"
  fi
}

download_appimage_if_needed() {
  mkdir -p "${TOOLS_DIR}"
  if [[ -f "${IMAGER_FILE}" ]]; then
    return 0
  fi
  if [[ "$(uname -m)" != "x86_64" ]]; then
    return 1
  fi

  local url="https://downloads.raspberrypi.com/imager/imager_latest_amd64.AppImage"
  echo "Downloading Raspberry Pi Imager to ${IMAGER_FILE}..."
  curl -fL "${url}" -o "${IMAGER_FILE}"
  chmod +x "${IMAGER_FILE}"
}

run_native_imager() {
  local bin_path="$1"
  # Native rpi-imager elevates via polkit when writing; fallback to sudo if needed.
  if "${bin_path}"; then
    return 0
  fi
  sudo "${bin_path}"
}

launch_imager() {
  mkdir -p "${TOOLS_DIR}"
  ensure_linux_deps
  print_imager_instructions

  # Fast path: if native rpi-imager is already installed, prefer it directly.
  if command -v rpi-imager >/dev/null 2>&1; then
    echo "Launching installed Raspberry Pi Imager..."
    if run_native_imager "$(command -v rpi-imager)"; then
      touch "${IMAGER_MARKER}"
      return 0
    fi
    echo "Installed rpi-imager did not start cleanly — trying fallback options..."
  fi

  # AppImage cascade (x86_64 PCs)
  if download_appimage_if_needed; then
    local uid_runtime="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}"

    # Option A: Native Wayland (avoids Qt6 XCB issues on Ubuntu GNOME/Wayland)
    if [[ -n "${WAYLAND_DISPLAY:-}" ]]; then
      echo "Trying Option A: Raspberry Pi Imager (Wayland)..."
      if sudo env -u DISPLAY WAYLAND_DISPLAY="${WAYLAND_DISPLAY}" XDG_RUNTIME_DIR="${uid_runtime}" QT_QPA_PLATFORM=wayland "${IMAGER_FILE}"; then
        touch "${IMAGER_MARKER}"
        return 0
      fi
      echo "Option A did not start cleanly — trying Option B..."
    fi

    # Option B: X11 / XCB with all Qt6 XCB dependencies installed
    echo "Trying Option B: Raspberry Pi Imager (X11/XCB)..."
    if sudo env QT_QPA_PLATFORM=xcb "${IMAGER_FILE}"; then
      touch "${IMAGER_MARKER}"
      return 0
    fi
    echo "Option B did not start cleanly — trying Option C..."

    # Option C: AppImage extract-and-run (works even without FUSE)
    echo "Trying Option C: Raspberry Pi Imager (no-FUSE extract mode)..."
    if sudo env APPIMAGE_EXTRACT_AND_RUN=1 "${IMAGER_FILE}"; then
      touch "${IMAGER_MARKER}"
      return 0
    fi
    echo "AppImage options failed — installing native Raspberry Pi Imager instead..."
  fi

  # Option D: Native OS package via apt (linked directly to this PC's Qt libraries)
  if command -v apt-get >/dev/null 2>&1 && apt_pkg_available rpi-imager; then
    echo "Trying Option D: Installing native rpi-imager via apt..."
    if sudo apt-get update -y && sudo apt-get install -y rpi-imager; then
      if run_native_imager "$(command -v rpi-imager)"; then
        touch "${IMAGER_MARKER}"
        return 0
      fi
    fi
    echo "Option D did not start cleanly — trying Option E..."
  fi

  # Option E: Snap package fallback
  if command -v snap >/dev/null 2>&1; then
    echo "Trying Option E: Installing rpi-imager via snap..."
    if sudo snap install rpi-imager; then
      if run_native_imager /snap/bin/rpi-imager; then
        touch "${IMAGER_MARKER}"
        return 0
      fi
    fi
  fi

  echo ""
  echo "ERROR: Could not launch Raspberry Pi Imager automatically on this system." >&2
  echo "Please install Raspberry Pi Imager manually from https://www.raspberrypi.com/software/," >&2
  echo "flash 'Raspberry Pi OS Lite (64-bit)' (skipping OS customisation), re-plug your SD card," >&2
  echo "and run ./scripts/prepare-sd.sh again." >&2
  return 1
}

echo "=== BRAW MicroSD Preparation Tool (Linux) ==="

if [[ ! -f "${IMAGER_FILE}" && ! -f "${IMAGER_MARKER}" ]]; then
  if launch_imager; then
    echo ""
    echo "Once flashing finishes, unplug your microSD card, plug it back in,"
    echo "and run ./scripts/prepare-sd.sh again to install the BRAW setup files."
  else
    exit 1
  fi
  exit 0
fi

read -r -p "Have you already flashed the SD card, unplugged it, and plugged it back in? (y/n): " answer
if [[ "${answer,,}" != "y" ]]; then
  read -r -p "Would you like to launch Raspberry Pi Imager now? (y/n): " launch_now
  if [[ "${launch_now,,}" == "y" ]]; then
    launch_imager
  else
    print_imager_instructions
  fi
  exit 0
fi

ensure_linux_deps
PYTHONPATH="${REPO_ROOT}/src" python3 -m braw.provisioning.wizard
sync
print_final_instructions
