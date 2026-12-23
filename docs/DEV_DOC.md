<!-- ********************************************************************** -->
<!--                                                                        -->
<!--                                                 ▒▓              ▓▒     -->
<!-- DEV_DOC.md                                     ▒▒ ▓▓▓        ▓▓▓ ▒▒    -->
<!--                                                ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒    -->
<!-- By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█     -->
<!--                                                 ███████░░░░███████     -->
<!-- Created: 2026/12/23 18:35:24 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░    -->
<!-- Updated: 2026/12/23 18:35:37 by Mapache            ▒ ░██  ██░ ▒        -->
<!--                                                       ██████           -->
<!--                                                                        -->
<!-- ********************************************************************** -->

# 🛠️ BRAW — Developer Documentation

**Project:** BRAW — Beginner-friendly Raspberry Pi Ad-blocking Workbench
**Scope:** Architecture snapshot, local Linux development setup, build/launch workflow, operational commands, and data persistence model (MVP v1.0).

> **Milestone Status Note:** This document serves as the architectural blueprint and reference manual for BRAW v1.0. Commands marked *(implemented in Milestone X)* define the exact interfaces we are building incrementally across Milestones 1–6.

---

## 1. Repository & Codebase Structure

BRAW follows a **Core-First Architecture**: all hardware inspection, networking, installation, router discovery, and diagnostic logic lives inside a shared Python Core Engine (`src/braw/core/`). Both the Command-Line Interface (CLI) and the local Flask web dashboard are thin interfaces calling that same engine.

```text
braw/
├── README.md                           # Project overview, quick start, hardware & software tables
├── LICENSE.md                          # Source-visible proprietary license notice
├── pyproject.toml                      # Python package metadata, entry points, pinned dependencies
├── .gitignore                          # Excludes venvs, caches, .braw-tools/, secrets, local DBs
├── .assets/                            # Source brand artwork (transparent PNGs)
│   ├── banner.jpeg                      # README header banner
│   ├── main.png                        # Full-color navbar & login logo
│   ├── silhouette.png                  # Favicon & blocking-overlay spinner icon
│   └── bw.png                          # Low-opacity watermark & error-state emblem
├── docs/
│   ├── USER_DOC.md                     # End-user & administrator manual
│   ├── DEV_DOC.md                      # This developer handbook
│   └── VIBE.md                         # Visual & aesthetic design system
├── scripts/
│   ├── prepare-sd.sh                   # Linux workstation script to prepare the Pi microSD card
│   ├── braw-bootstrap.sh               # First-boot script executed via cloud-init on the Pi
│   └── braw-priv-helper.sh             # Strictly whitelisted helper invoked via sudoers
├── src/
│   └── braw/
│       ├── __init__.py
│       ├── cli.py                      # CLI entry point (inspect, install --dry-run, diagnose)
│       ├── core/
│       │   ├── system.py               # Hardware, OS, CPU temp, RAM, storage, port-53 checks
│       │   ├── network.py              # Interfaces, IPv4/IPv6, subnet, gateway, MAC, live traffic
│       │   ├── storage.py              # SQLite DB wrapper, atomic JSON writer, state machine
│       │   ├── jobs.py                 # Background job runner & server-side action lock
│       │   ├── logger.py               # Rotating file logger + secret redaction + notifications
│       │   ├── backup.py               # Pre-change config snapshots & restore helpers
│       │   ├── installer.py            # Idempotent Pi-hole installer & dry-run planner
│       │   ├── pihole_client.py        # Direct sync client for Pi-hole v6 API & CLI (single source of truth)
│       │   └── diagnostics.py          # End-to-end health checks & sanitized support bundle export
│       ├── routers/
│       │   ├── base.py                 # Standard RouterAdapter interface contract
│       │   ├── discovery.py            # Gateway & router vendor identification
│       │   ├── manual.py               # Level 3 guided manual router assistant (always available)
│       │   └── adapters/               # Phase 2 vendor adapters (OpenWrt, FRITZ!Box)
│       └── web/
│           ├── app.py                  # Flask application factory & auth session handling
│           ├── wsgi.py                 # Waitress production WSGI entry point
│           ├── terminal.py             # WebSocket bridge to local SSH + xterm.js (10-min idle timeout)
│           ├── routes/                 # Blueprints: setup, panel, metrics, router, logs, faq, terminal
│           ├── templates/              # Jinja2 HTML templates + HTMX partial fragments
│           ├── faq/                    # Searchable Markdown troubleshooting articles
│           └── static/
│               ├── css/                # Custom Abyssal Bioluminescence theme styles
│               ├── js/                 # Bioluminescent oil-slick canvas, action-lock modal, reconnect logic
│               ├── img/                # Safely synced copies of main.png, silhouette.png, bw.png
│               └── vendor/             # Locally bundled HTMX, Pico.css, Chart.js, xterm.js
└── tests/
    ├── test_system.py                  # Mocked hardware/OS compatibility tests
    ├── test_network.py                 # Network & gateway parsing tests
    ├── test_storage.py                 # Atomic write, lock, and state-machine tests
    └── test_pihole_client.py           # API sync & dry-run verification tests
```

---

## 2. Setting Up the Development Environment From Scratch

BRAW's MVP is developed and tested on **Linux** (both on your Linux development workstation and on the target Raspberry Pi 4 running 64-bit Raspberry Pi OS Lite).

### 2.1 System Prerequisites (Linux Workstation & Raspberry Pi)

Install the required OS packages before setting up Python:

```bash
sudo apt update
sudo apt install -y \
  git \
  curl \
  python3 \
  python3-venv \
  python3-pip \
  dnsutils \
  iproute2 \
  sqlite3
```

*Why each tool is needed:*
- **`python3-venv`**: Modern Debian and Raspberry Pi OS enforce **PEP 668** (blocking global `pip install` to protect OS Python packages). All BRAW dependencies must live inside an isolated virtual environment.
- **`dnsutils`**: Provides `dig`, used by BRAW's diagnostics engine to run real DNS resolution and ad-blocking verification queries.
- **`iproute2`**: Provides `ip` and `ss`, used to inspect network interfaces, routes, and port `53` / `8085` conflicts.
- **`sqlite3`**: Allows direct command-line inspection of BRAW's state and notification database during debugging.

### 2.2 Clone the Repository & Create the Virtual Environment

```bash
git clone https://github.com/Raccoonatic/BRAW.git
cd braw

# Create and activate an isolated Python virtual environment
python3 -m venv .venv
source .venv/bin/activate

# Upgrade pip and install BRAW in editable mode with dev/test tools (Milestone 1+)
pip install --upgrade pip
pip install -e ".[dev]"
```

*(Editable mode `-e` lets you modify files in `src/braw/` and test them immediately without reinstalling the package.)*

### 2.3 Brand Assets Pipeline (`.assets/` → `static/img/`)

Never serve files directly from the repository root or hidden `.assets/` directory through Flask. Instead:

1. Place transparent-background PNGs in `.assets/` at the repo root:
   - `.assets/main.png`
   - `.assets/silhouette.png`
   - `.assets/bw.png`
   - `.assets/banner.jpeg` *(used by `README.md` only; not deployed to the web app)*
2. During local setup or Pi provisioning, the asset sync step copies **only** `main.png`, `silhouette.png`, and `bw.png` into `src/braw/web/static/img/` so Flask serves strictly whitelisted static files.

### 2.4 Local Development Configuration Files

When developing on your Linux laptop (without root permissions or `/etc/pihole-deployer`), configure BRAW to use a local sandbox directory via environment variables so it never touches your workstation's system directories:

```bash
# Copy the example env file (created in Milestone 2)
cp .env.example .env
```

Key environment variables used during development:

| Variable | Dev Sandbox Value | Production (Pi) Default | Purpose |
| :--- | :--- | :--- | :--- |
| `BRAW_ENV` | `development` | `production` | Enables verbose debug output and disables production-only OS checks. |
| `BRAW_DRY_RUN` | `1` | `0` | Prevents destructive system, Pi-hole, or router mutations. |
| `BRAW_CONFIG_DIR` | `./.dev-data/etc` | `/etc/pihole-deployer` | Persistent settings & restricted credential hashes. |
| `BRAW_STATE_DIR` | `./.dev-data/lib` | `/var/lib/pihole-deployer` | SQLite DB, JSON snapshots, backups, diagnostic bundles. |
| `BRAW_LOG_DIR` | `./.dev-data/log` | `/var/log/pihole-deployer` | Rotating plain-text application & error logs. |
| `BRAW_HOST` | `127.0.0.1` | `0.0.0.0` | Bind address (`127.0.0.1` keeps dev builds local-only). |
| `BRAW_PORT` | `8085` | `8085` | HTTP port for the BRAW web dashboard. |

> **Security Rule:** `.env` and `./.dev-data/` are listed in `.gitignore`. Never commit secrets, password hashes, or local SQLite databases to GitHub.

---

## 3. Building, Testing, and Launching BRAW

### 3.1 Running Automated Tests (Workstation Safe)

All core modules are tested with **`pytest`** using mocked Raspberry Pi hardware, network, and Pi-hole responses—so you can validate logic safely on your Linux laptop before touching a real Pi:

```bash
source .venv/bin/activate

# Run the full test suite
pytest

# Run with verbose output and stop on first failure
pytest -v -x

# Run a single module's tests
pytest tests/test_system.py
```

### 3.2 Launching the Web Dashboard in Development Mode

Run the Flask development server bound locally on port `8085` *(Milestone 6)*:

```bash
source .venv/bin/activate
export BRAW_ENV=development
export BRAW_DRY_RUN=1
python3 -m braw.web.app
```

Open `http://127.0.0.1:8085` in your browser.

### 3.3 Launching the Production Server on the Raspberry Pi

In production on the Raspberry Pi, BRAW runs under **Waitress** (a production WSGI server) managed by **`systemd`** as a low-privilege service user (`braw`):

- **Service Unit File:** `/etc/systemd/system/braw.service`
- **Virtual Environment:** `/opt/pihole-deployer/.venv/`
- **Working Entry Point:** `/opt/pihole-deployer/.venv/bin/waitress-serve --host=0.0.0.0 --port=8085 braw.web.wsgi:app`
- **Scoped Privilege Boundary:** `/etc/sudoers.d/braw-helper` allows the `braw` service user to invoke *only* specific validated commands in `/opt/pihole-deployer/scripts/braw-priv-helper.sh` (e.g., Pi-hole install, Gravity update, DNS restart, controlled reboot)—never unrestricted shell execution.
- **First-Boot Status Server:** During initial `cloud-init` provisioning (before Waitress and Flask finish installing), `braw-bootstrap.sh` launches a minimal zero-dependency Python HTTP server on port `8085` displaying live setup progress, then cleanly hands port `8085` over to `braw.service` once ready.

### 3.4 Testing the SD Card Provisioning Flow

To test the plug-and-play provisioning script on Linux *(Milestone 2)*:

```bash
chmod +x ./scripts/prepare-sd.sh
./scripts/prepare-sd.sh
```

- On first run, it downloads Raspberry Pi Imager to `./.braw-tools/rpi-imager.AppImage` (git-ignored), runs it, and instructs you to unplug and re-plug the flashed microSD card.
- On subsequent runs when the file already exists, it asks whether you have already flashed, unplugged, and re-inserted the card (`y/n`) before hashing credentials, validating Ethernet/Wi-Fi details, and writing `braw-setup` to the `bootfs` partition.

---

## 4. Operational, Management & Debugging Commands

### 4.1 BRAW CLI Commands *(Milestones 1–5)*

```bash
# Run read-only hardware, OS, storage, temperature, and port-53 compatibility check
braw inspect

# Preview every installation and configuration step without changing the system
sudo braw install --dry-run

# Run full end-to-end diagnostics and generate a sanitized troubleshooting report
braw diagnose --export /var/lib/pihole-deployer/diagnostic-report.txt
```

### 4.2 Managing the BRAW Background Service (`systemd`)

```bash
# Check whether the BRAW dashboard service is active and healthy
sudo systemctl status braw.service

# Start, stop, or restart the web dashboard
sudo systemctl start braw.service
sudo systemctl stop braw.service
sudo systemctl restart braw.service

# Enable or disable automatic launch on boot
sudo systemctl enable braw.service
sudo systemctl disable braw.service

# Reload systemd after editing /etc/systemd/system/braw.service
sudo systemctl daemon-reload
```

### 4.3 Inspecting Logs & Assessing Errors

```bash
# Stream live systemd output for the BRAW service
sudo journalctl -u braw.service -f

# Show the last 100 service log entries with error priority or higher
sudo journalctl -u braw.service -p err -n 100

# Tail BRAW's persistent application and error log files
tail -f /var/log/pihole-deployer/installation.log
tail -f /var/log/pihole-deployer/errors.log

# Inspect recent events & notifications stored in SQLite
sqlite3 /var/lib/pihole-deployer/braw.db \
  "SELECT timestamp, level, component, message FROM events ORDER BY id DESC LIMIT 20;"
```

### 4.4 Verifying Network, Ports, Pi-hole & Terminal Services

```bash
# Check which processes are listening on DNS (53), Pi-hole HTTP (80), and BRAW (8085)
sudo ss -tulpn | grep -E ':(53|80|443|8085)\b'

# Verify Pi-hole core & FTL DNS engine status
pihole status
sudo systemctl status pihole-FTL.service

# Test real DNS resolution and ad-blocking directly against the Pi
dig @127.0.0.1 example.com +short
dig @127.0.0.1 doubleclick.net +short

# Verify mDNS (braw.local) broadcast service
sudo systemctl status avahi-daemon.service

# Verify SSH daemon (used by the 3-layer xterm.js web terminal)
sudo systemctl status ssh.service

# Verify Raspberry Pi CPU temperature (passive heatsink thermal check)
vcgencmd measure_temp
```

---

## 5. Data Storage & Persistence Architecture

BRAW strictly separates **application code**, **configuration**, **runtime state/backups**, and **logs** following the Linux Filesystem Hierarchy Standard (FHS). All runtime data lives on persistent storage outside the web server's static root so it survives reboots and software updates.

### 5.1 Directory & File Map on the Raspberry Pi

| Directory | Permissions | Purpose & Key Files |
| :--- | :--- | :--- |
| **`/opt/pihole-deployer/`** | `root:braw` (`755`) | Installed application source code, `scripts/`, and isolated Python `.venv/`. Treated as read-only at runtime. |
| **`/etc/pihole-deployer/`** | `root:braw` (`750`) | Persistent configuration and restricted secrets (`600`/`640`):<br>• `config.json` — user profile (username, email), upstream preference, UI preferences<br>• `auth.json` — salted password hashes only (never plain-text passwords)<br>• `router.json` — detected router metadata & integration state |
| **`/var/lib/pihole-deployer/`** | `braw:braw` (`750`) | Persistent state, snapshots, and backups:<br>• `braw.db` — SQLite database (installation state machine, background job history, persistent notifications, metrics cache)<br>• `hardware.json` & `operating-system.json` — latest compatibility snapshots<br>• `network.json` & `installation-report.json` — network & deployment reports<br>• `diagnostic-report.txt` — latest sanitized troubleshooting export<br>• `backups/<timestamp>/` — pre-change copies of modified configs |
| **`/var/log/pihole-deployer/`** | `braw:braw` (`750`) | Rotating plain-text logs (capped size to protect microSD longevity):<br>• `installation.log` — step-by-step deployment transcript<br>• `network.log` — connectivity, router discovery, and DNS test results<br>• `errors.log` — structured errors with timestamps, likely causes, and next steps |

### 5.2 Persistence, Recovery & SD Card Protection Rules

1. **Atomic File Writes:** Every JSON snapshot and configuration update is written to a temporary sibling file (`*.tmp`), flushed to disk (`fsync`), and renamed atomically (`os.replace`). An unexpected power cut can never leave a half-written, corrupted config file.
2. **SQLite WAL Mode:** `braw.db` runs in **Write-Ahead Logging (`WAL`)** mode so the web dashboard can read notifications and metrics smoothly while background jobs record progress—without database lock errors.
3. **Log Rotation & Size Caps:** Python's `RotatingFileHandler` (plus `logrotate` rules) caps each log file (e.g., 5 MB max × 3 backups) to prevent runaway writes from filling or wearing out the 64 GB microSD card.
4. **Secret Redaction:** The centralized `logger.py` filter strips passwords, Pi-hole API session tokens, and Wi-Fi keys before writing to any `.log` file, SQLite event row, or exported `diagnostic-report.txt`.
5. **Single Source of Truth with Pi-hole:** BRAW never stores a shadow copy of Pi-hole's blocking state, allowlists, denylists, or blocklists inside `braw.db`. All control-panel reads and writes go straight to Pi-hole's native engine (`/etc/pihole/pihole.toml`, Gravity DB, and local API) so BRAW and Pi-hole's native `/admin` UI are always 100% consistent.
6. **Server-Side Task Lock:** Only one mutating job (install, Gravity update, DNS restart, Pi reboot) may hold the runtime lock at a time. The lock state is exposed to the frontend so all open browser tabs immediately display the blocking progress overlay until the operation completes.

---

## 6. Contributing & Development Workflow

1. **Milestone-Driven Changes:** Work on one milestone at a time; update the **Tested Version** table in `README.md` whenever a dependency or OS baseline is verified on hardware.
2. **Dry-Run First:** Every new installation, networking, or router mutation must support `--dry-run` before being tested live on a Raspberry Pi.
3. **Never Bypass Privilege Boundaries:** Keep `braw.service` running as an unprivileged user; add new admin operations explicitly to `scripts/braw-priv-helper.sh` and validate all arguments strictly.
4. **Verify Outcomes, Not Just Exit Codes:** After any configuration change (such as setting upstream DNS or updating Gravity), always run a live verification check (e.g., `dig`) before marking the job successful.
