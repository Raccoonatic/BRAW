#!/bin/bash
# **************************************************************************** #
#                                                                              #
#                                                    ▒▓              ▓▒        #
#    braw_installer.sh                              ▒▒ ▓▓▓        ▓▓▓ ▒▒       #
#                                                   ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒       #
#    By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█        #
#                                                    ███████░░░░███████        #
#    Created: 2026/12/23 19:55:26 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░       #
#    Updated: 2026/12/25 19:20:21 by Mapache            ▒ ░██  ██░ ▒           #
#                                                          ██████              #
#                                                                              #
# **************************************************************************** #

set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TOOLS_DIR="${REPO_ROOT}/.braw-tools"
IMAGER_FILE="${TOOLS_DIR}/rpi-imager.AppImage"
IMAGER_MARKER="${TOOLS_DIR}/.imager-ready"
LOG_FILE="${TOOLS_DIR}/installer.log"

mkdir -p "${TOOLS_DIR}"
: >"${LOG_FILE}"

# --- Abyssal Bioluminescence ANSI Palette (gracefully disabled when not a TTY) ---
if [[ -t 1 && -z "${NO_COLOR:-}" ]]; then
  C_RESET=$'\033[0m'
  C_BOLD=$'\033[1m'
  C_DIM=$'\033[2m'
  C_ITALIC=$'\033[3m'
  C_WHITE=$'\033[97m'
  C_MINT=$'\033[38;2;9;224;163m'      # Separators, progress bar, success icons
  C_BLUE=$'\033[38;2;56;182;255m'     # Pauses, arrows, callouts (!)
  C_PURPLE=$'\033[38;2;157;125;255m'  # URLs & links
  C_GREEN=$'\033[38;2;0;230;118m'     # Step numbers & confirmed states
  C_MAGENTA=$'\033[38;2;255;26;140m'  # Errors only
else
  C_RESET="" C_BOLD="" C_DIM="" C_ITALIC="" C_WHITE=""
  C_MINT="" C_BLUE="" C_PURPLE="" C_GREEN="" C_MAGENTA=""
fi

RULE="${C_MINT}======================================================================${C_RESET}"

print_banner() {
  printf "\n%s\n" "${RULE}"
  printf "  %s%sBRAW%s %s— MicroSD Preparation Tool (Linux)%s\n" \
    "${C_BOLD}" "${C_WHITE}" "${C_RESET}" "${C_ITALIC}${C_WHITE}" "${C_RESET}"
  printf "%s\n\n" "${RULE}"
}

print_notice() {
  printf "  %s!%s %s%s%s\n" "${C_BLUE}${C_BOLD}" "${C_RESET}" "${C_WHITE}" "$1" "${C_RESET}"
}

print_ok() {
  printf "  %s✓%s %s%s%s\n" "${C_MINT}${C_BOLD}" "${C_RESET}" "${C_WHITE}" "$1" "${C_RESET}"
}

print_error() {
  printf "\n  %s[✗]%s %s%s%s\n\n" "${C_MAGENTA}${C_BOLD}" "${C_RESET}" "${C_BOLD}${C_WHITE}" "$1" "${C_RESET}" >&2
}

show_error_log() {
  local err_file="$1"
  if [[ -s "${err_file}" ]]; then
    printf "%s\n" "${C_MAGENTA}--- Command Error Output ---------------------------------------------${C_RESET}" >&2
    tail -n 35 "${err_file}" >&2
    printf "%s\n\n" "${C_MAGENTA}----------------------------------------------------------------------${C_RESET}" >&2
  fi
}

render_progress_line() {
  local pct="$1"
  local label="$2"
  local spin="$3"
  local width=20
  local filled=$(( (pct * width) / 100 ))
  local empty=$(( width - filled ))
  local bar_fill="" bar_empty=""
  [[ "${filled}" -gt 0 ]] && bar_fill="$(printf '%*s' "${filled}" '' | tr ' ' '█')"
  [[ "${empty}" -gt 0 ]] && bar_empty="$(printf '%*s' "${empty}" '' | tr ' ' '░')"

  printf "\r\033[K  %s%s%s %s[%s%s%s%s]%s %s%3d%%%s  %s%s%s" \
    "${C_BLUE}" "${spin}" "${C_RESET}" \
    "${C_DIM}" "${C_MINT}${bar_fill}" "${C_DIM}${bar_empty}" "${C_RESET}${C_DIM}" "" "${C_RESET}" \
    "${C_GREEN}" "${pct}" "${C_RESET}" \
    "${C_WHITE}" "${label}" "${C_RESET}"
}

# Run a command silently with a live progress bar; only reveal output if it fails.
run_quiet_step() {
  local pct="$1"
  local label="$2"
  shift 2

  local step_log
  step_log="$(mktemp "${TOOLS_DIR}/step.XXXXXX.log")"

  "$@" >"${step_log}" 2>&1 &
  local pid=$!

  local frames=('⠋' '⠙' '⠹' '⠸' '⠼' '⠴' '⠦' '⠧' '⠇' '⠏')
  local i=0
  if [[ -t 1 ]]; then
    while kill -0 "${pid}" 2>/dev/null; do
      render_progress_line "${pct}" "${label}" "${frames[$i]}"
      i=$(( (i + 1) % ${#frames[@]} ))
      sleep 0.1
    done
  fi

  local rc=0
  wait "${pid}" || rc=$?
  cat "${step_log}" >>"${LOG_FILE}"

  if [[ "${rc}" -eq 0 ]]; then
    if [[ -t 1 ]]; then
      printf "\r\033[K"
    fi
    print_ok "${label}"
    rm -f "${step_log}"
    return 0
  fi

  if [[ -t 1 ]]; then
    printf "\r\033[K"
  fi
  print_error "${label} failed."
  show_error_log "${step_log}"
  rm -f "${step_log}"
  return "${rc}"
}

# Request sudo cleanly upfront before any spinner runs so password prompts never collide.
ensure_sudo() {
  if sudo -n true 2>/dev/null; then
    return 0
  fi
  printf "\n"
  print_notice "Administrator permission is required to prepare dependencies or launch the imager."
  printf "\n"
  sudo -v
  printf "\n"
}

print_imager_instructions() {
  printf "\n%s\n" "${RULE}"
  printf "  %s%sNEXT STEPS IN RASPBERRY PI IMAGER%s\n" "${C_BOLD}" "${C_WHITE}" "${C_RESET}"
  printf "%s\n\n" "${RULE}"

  printf "  %s1.%s %sDevice%s  : Choose %s\"Raspberry Pi 4\"%s\n\n" \
    "${C_GREEN}${C_BOLD}" "${C_RESET}" "${C_BOLD}${C_WHITE}" "${C_RESET}" "${C_ITALIC}${C_WHITE}" "${C_RESET}"

  printf "  %s2.%s %sOS%s      : Choose %s\"Raspberry Pi OS (other)\"%s %s→%s %s\"Raspberry Pi OS Lite (64-bit)\"%s\n\n" \
    "${C_GREEN}${C_BOLD}" "${C_RESET}" "${C_BOLD}${C_WHITE}" "${C_RESET}" \
    "${C_ITALIC}${C_WHITE}" "${C_RESET}" "${C_BLUE}" "${C_RESET}" "${C_BOLD}${C_WHITE}" "${C_RESET}"

  printf "  %s3.%s %sStorage%s : Select your microSD card %s(double-check it is the right drive!)%s\n\n" \
    "${C_GREEN}${C_BOLD}" "${C_RESET}" "${C_BOLD}${C_WHITE}" "${C_RESET}" "${C_ITALIC}${C_WHITE}" "${C_RESET}"

  printf "  %s4.%s %sCustom%s  : %sSKIP OS customisation%s in Imager — BRAW configures everything for you.\n\n" \
    "${C_GREEN}${C_BOLD}" "${C_RESET}" "${C_BOLD}${C_WHITE}" "${C_RESET}" "${C_BOLD}${C_WHITE}" "${C_RESET}"

  printf "  %s5.%s %sWrite%s   : Wait for writing and verification to finish cleanly.\n\n" \
    "${C_GREEN}${C_BOLD}" "${C_RESET}" "${C_BOLD}${C_WHITE}" "${C_RESET}"

  printf "  %s6.%s %sRe-plug%s : Unplug the microSD card, wait %s3%s seconds, plug it back in,\n" \
    "${C_GREEN}${C_BOLD}" "${C_RESET}" "${C_BOLD}${C_WHITE}" "${C_RESET}" "${C_GREEN}" "${C_RESET}"
  printf "               and run %s./braw_installer.sh%s again.\n" "${C_BOLD}${C_WHITE}" "${C_RESET}"

  printf "\n%s\n\n" "${RULE}"
}

print_final_instructions() {
  printf "\n%s\n" "${RULE}"
  printf "  %s%sALL SET! PLUG-AND-PLAY BOOT INSTRUCTIONS%s\n" "${C_BOLD}" "${C_WHITE}" "${C_RESET}"
  printf "%s\n\n" "${RULE}"

  printf "  %s1.%s Safely eject the microSD card from this computer.\n\n" \
    "${C_GREEN}${C_BOLD}" "${C_RESET}"

  printf "  %s2.%s Insert the microSD card into your %sRaspberry Pi 4%s.\n\n" \
    "${C_GREEN}${C_BOLD}" "${C_RESET}" "${C_BOLD}${C_WHITE}" "${C_RESET}"

  printf "  %s3.%s Connect Ethernet %s(if chosen)%s and plug in the %s15 W%s USB-C power supply.\n\n" \
    "${C_GREEN}${C_BOLD}" "${C_RESET}" "${C_ITALIC}" "${C_RESET}" "${C_GREEN}" "${C_RESET}"

  printf "  %s4.%s Wait %s3–5%s minutes, then open this link from any device on your network:\n\n" \
    "${C_GREEN}${C_BOLD}" "${C_RESET}" "${C_GREEN}" "${C_RESET}"

  printf "       %s%shttp://braw.local:8085%s\n\n" "${C_BOLD}" "${C_PURPLE}" "${C_RESET}"

  printf "     %sAt first the link will be unreachable while the Pi boots. Soon you will%s\n" "${C_ITALIC}" "${C_RESET}"
  printf "     %ssee a live \"Setting Things Up\" screen. Allow up to 15 minutes total%s\n" "${C_ITALIC}" "${C_RESET}"
  printf "     %sfor background setup to finish and show your login screen.%s\n\n" "${C_ITALIC}" "${C_RESET}"

  printf "  %s!%s %sTROUBLESHOOTING%s %s(if still unreachable after 15 minutes):%s\n\n" \
    "${C_BLUE}${C_BOLD}" "${C_RESET}" "${C_BOLD}${C_WHITE}" "${C_RESET}" "${C_ITALIC}" "${C_RESET}"

  printf "    %s›%s Make sure your computer is not on a VPN or Guest Wi-Fi.\n\n" "${C_BLUE}" "${C_RESET}"
  printf "    %s›%s Find the Pi's numeric IP in your router's connected devices list\n" "${C_BLUE}" "${C_RESET}"
  printf "      (look for %sbraw%s), OR plug the Micro HDMI cable into a TV/monitor,\n" "${C_BOLD}" "${C_RESET}"
  printf "      then open:  %shttp://<PI_IP_ADDRESS>:8085%s\n" "${C_PURPLE}" "${C_RESET}"

  printf "\n%s\n\n" "${RULE}"
}

apt_pkg_installed() {
  dpkg -s "$1" >/dev/null 2>&1
}

apt_pkg_available() {
  apt-cache show "$1" >/dev/null 2>&1
}

ensure_linux_deps() {
  if ! command -v apt-get >/dev/null 2>&1 || ! command -v dpkg >/dev/null 2>&1; then
    return 0
  fi

  local candidates=(
    curl python3 openssl
    libxcb-cursor0 libxcb-icccm4 libxcb-keysyms1
    libxcb-shape0 libxcb-xinerama0 libxkbcommon-x11-0
    libegl1 libopengl0
  )

  local missing=()
  local pkg
  for pkg in "${candidates[@]}"; do
    if ! apt_pkg_installed "${pkg}"; then
      missing+=("${pkg}")
    fi
  done

  if ! apt_pkg_installed libfuse2t64 && ! apt_pkg_installed libfuse2; then
    if apt_pkg_available libfuse2t64; then
      missing+=(libfuse2t64)
    elif apt_pkg_available libfuse2; then
      missing+=(libfuse2)
    fi
  fi

  if [[ "${#missing[@]}" -eq 0 ]]; then
    print_ok "Linux dependencies verified"
    return 0
  fi

  ensure_sudo
  run_quiet_step 25 "Refreshing Linux package index" sudo apt-get update -y

  local installable=()
  for pkg in "${missing[@]}"; do
    if apt_pkg_available "${pkg}"; then
      installable+=("${pkg}")
    fi
  done

  if [[ "${#installable[@]}" -gt 0 ]]; then
    run_quiet_step 50 "Installing missing Linux dependencies (${#installable[@]} packages)" \
      sudo env DEBIAN_FRONTEND=noninteractive apt-get install -y "${installable[@]}"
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
  run_quiet_step 75 "Downloading Raspberry Pi Imager" curl -fsSL "${url}" -o "${IMAGER_FILE}"
  chmod +x "${IMAGER_FILE}"
}

try_gui_launch() {
  local label="$1"
  shift
  local attempt_log
  attempt_log="$(mktemp "${TOOLS_DIR}/imager.XXXXXX.log")"

  print_notice "Opening ${label}... (close the Imager window when flashing finishes)"
  if "$@" >"${attempt_log}" 2>&1; then
    cat "${attempt_log}" >>"${LOG_FILE}"
    rm -f "${attempt_log}"
    return 0
  fi

  cat "${attempt_log}" >>"${LOG_FILE}"
  rm -f "${attempt_log}"
  return 1
}

run_native_imager() {
  local bin_path="$1"
  if try_gui_launch "Raspberry Pi Imager" "${bin_path}"; then
    return 0
  fi
  ensure_sudo
  try_gui_launch "Raspberry Pi Imager (elevated)" sudo "${bin_path}"
}

launch_imager() {
  mkdir -p "${TOOLS_DIR}"
  ensure_linux_deps
  print_imager_instructions

  # Fast path: native rpi-imager already installed
  if command -v rpi-imager >/dev/null 2>&1; then
    if run_native_imager "$(command -v rpi-imager)"; then
      touch "${IMAGER_MARKER}"
      return 0
    fi
  fi

  # AppImage cascade (x86_64 PCs)
  if download_appimage_if_needed; then
    ensure_sudo
    local uid_runtime="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}"

    if [[ -n "${WAYLAND_DISPLAY:-}" ]]; then
      if try_gui_launch "Raspberry Pi Imager (Wayland)" \
        sudo env -u DISPLAY WAYLAND_DISPLAY="${WAYLAND_DISPLAY}" XDG_RUNTIME_DIR="${uid_runtime}" QT_QPA_PLATFORM=wayland "${IMAGER_FILE}"; then
        touch "${IMAGER_MARKER}"
        return 0
      fi
    fi

    if try_gui_launch "Raspberry Pi Imager (X11/XCB)" \
      sudo env QT_QPA_PLATFORM=xcb "${IMAGER_FILE}"; then
      touch "${IMAGER_MARKER}"
      return 0
    fi

    if try_gui_launch "Raspberry Pi Imager (no-FUSE mode)" \
      sudo env APPIMAGE_EXTRACT_AND_RUN=1 "${IMAGER_FILE}"; then
      touch "${IMAGER_MARKER}"
      return 0
    fi
  fi

  # Native OS package via apt
  if command -v apt-get >/dev/null 2>&1 && apt_pkg_available rpi-imager; then
    ensure_sudo
    if run_quiet_step 85 "Installing native Raspberry Pi Imager via apt" \
      sudo env DEBIAN_FRONTEND=noninteractive apt-get install -y rpi-imager; then
      if run_native_imager "$(command -v rpi-imager)"; then
        touch "${IMAGER_MARKER}"
        return 0
      fi
    fi
  fi

  # Snap fallback
  if command -v snap >/dev/null 2>&1; then
    ensure_sudo
    if run_quiet_step 90 "Installing Raspberry Pi Imager via snap" sudo snap install rpi-imager; then
      if run_native_imager /snap/bin/rpi-imager; then
        touch "${IMAGER_MARKER}"
        return 0
      fi
    fi
  fi

  print_error "Could not launch Raspberry Pi Imager automatically on this system."
  show_error_log "${LOG_FILE}"
  printf "  Please install Raspberry Pi Imager manually from:\n\n" >&2
  printf "    %shttps://www.raspberrypi.com/software/%s\n\n" "${C_PURPLE}${C_BOLD}" "${C_RESET}" >&2
  printf "  Flash %sRaspberry Pi OS Lite (64-bit)%s (skipping OS customisation), re-plug your card,\n" "${C_BOLD}" "${C_RESET}" >&2
  printf "  and run %s./braw_installer.sh%s again.\n\n" "${C_BOLD}" "${C_RESET}" >&2
  return 1
}

# --- Main Flow ---
print_banner

if [[ ! -f "${IMAGER_FILE}" && ! -f "${IMAGER_MARKER}" ]]; then
  if launch_imager; then
    printf "\n"
    print_ok "Raspberry Pi Imager closed."
    printf "\n"
    print_notice "Once flashing finishes, unplug your microSD card, plug it back in,"
    printf "    and run %s./braw_installer.sh%s again to install the BRAW setup files.\n\n" \
      "${C_BOLD}${C_WHITE}" "${C_RESET}"
  else
    exit 1
  fi
  exit 0
fi

printf "  %s›%s Have you already flashed the SD card, unplugged it, and plugged it back in? %s(y/n)%s: " \
  "${C_BLUE}${C_BOLD}" "${C_RESET}" "${C_ITALIC}" "${C_RESET}"
read -r answer
printf "\n"

if [[ "${answer,,}" != "y" ]]; then
  printf "  %s›%s Would you like to launch Raspberry Pi Imager now? %s(y/n)%s: " \
    "${C_BLUE}${C_BOLD}" "${C_RESET}" "${C_ITALIC}" "${C_RESET}"
  read -r launch_now
  printf "\n"

  if [[ "${launch_now,,}" == "y" ]]; then
    launch_imager
  else
    print_imager_instructions
  fi
  exit 0
fi

ensure_linux_deps
printf "\n%s\n" "${RULE}"
printf "  %s%sBRAW SETUP WIZARD%s\n" "${C_BOLD}" "${C_WHITE}" "${C_RESET}"
printf "%s\n\n" "${RULE}"

PYTHONPATH="${REPO_ROOT}/src" python3 -m braw.provisioning.wizard

printf "\n"
run_quiet_step 100 "Flushing written files safely to microSD card" sync
print_final_instructions
