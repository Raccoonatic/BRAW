#!/bin/bash
# **************************************************************************** #
#                                                                              #
#                                                    ▒▓              ▓▒        #
#    prepare-sd.sh                                  ▒▒ ▓▓▓        ▓▓▓ ▒▒       #
#                                                   ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒       #
#    By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█        #
#                                                    ███████░░░░███████        #
#    Created: 2026/12/23 19:55:26 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░       #
#    Updated: 2026/12/23 20:12:35 by Mapache            ▒ ░██  ██░ ▒           #
#                                                          ██████              #
#                                                                              #
# **************************************************************************** #

set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TOOLS_DIR="${REPO_ROOT}/.braw-tools"
IMAGER_FILE="${TOOLS_DIR}/rpi-imager.AppImage"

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

download_and_run_imager() {
  mkdir -p "${TOOLS_DIR}"
  local arch
  arch="$(uname -m)"
  if [[ "${arch}" != "x86_64" ]]; then
    echo "Auto-download supports x86_64 Linux PCs (detected: ${arch})."
    echo "Install Raspberry Pi Imager with: sudo apt install rpi-imager"
    exit 1
  fi

  local url="https://downloads.raspberrypi.com/imager/imager_latest_amd64.AppImage"
  echo "Downloading Raspberry Pi Imager to ${IMAGER_FILE}..."
  curl -fL "${url}" -o "${IMAGER_FILE}"
  chmod +x "${IMAGER_FILE}"

  print_imager_instructions
  echo "Launching Raspberry Pi Imager (enter your PC password if prompted)..."
  sudo "${IMAGER_FILE}" || true

  echo ""
  echo "Once flashing finishes, unplug your microSD card, plug it back in,"
  echo "and run ./scripts/prepare-sd.sh again to install the BRAW setup files."
}

echo "=== BRAW MicroSD Preparation Tool (Linux) ==="

if [[ ! -f "${IMAGER_FILE}" ]]; then
  download_and_run_imager
  exit 0
fi

read -r -p "Raspberry Pi Imager is already downloaded. Have you run the installer, unplugged, and plugged the SD card back in? (y/n): " answer
if [[ "${answer,,}" != "y" ]]; then
  print_imager_instructions
  read -r -p "Would you like to launch Raspberry Pi Imager now? (y/n): " launch_now
  if [[ "${launch_now,,}" == "y" ]]; then
    sudo "${IMAGER_FILE}" || true
  fi
  exit 0
fi

PYTHONPATH="${REPO_ROOT}/src" python3 -m braw.provisioning.wizard
sync
print_final_instructions
