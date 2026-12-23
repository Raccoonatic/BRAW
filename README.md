<!-- ********************************************************************** -->
<!--                                                                        -->
<!--                                                 ▒▓              ▓▒     -->
<!-- README.md                                      ▒▒ ▓▓▓        ▓▓▓ ▒▒    -->
<!--                                                ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒    -->
<!-- By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█     -->
<!--                                                 ███████░░░░███████     -->
<!-- Created: 2026/12/23 18:09:19 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░    -->
<!-- Updated: 2026/12/23 18:09:22 by Mapache            ▒ ░██  ██░ ▒        -->
<!--                                                       ██████           -->
<!--                                                                        -->
<!-- ********************************************************************** -->

<p align="center"><i>This project was created as a Christmas present for a great brother and father</i></p>

<h3 align="center"><img src=".assets/banner.jpeg" alt="Bruce Banner" width="900"></h3>

<h1 align="center">🦝🌌 B.R.A.W. 🌌🦝</h1>
<p align="center"><b><em>Beginner-friendly Raspberry Pi Ad-blocking Workbench</em></b></p>

<p align="center">
  <a href="./docs/USER_DOC.md">User Guide</a> •
  <a href="./docs/DEV_DOC.md">Developer Docs</a> •
  <a href="./docs/VIBE.md">Visual & Design System</a> •
  <a href="./LICENSE.md">License</a>
</p>

---

## 🛡️ Description

**BRAW** is an automated, plug-and-play deployment and management workbench for running **Pi-hole** (network-wide DNS ad-blocking) on a Raspberry Pi—designed so anyone can go from a fresh microSD card to a monitored, ad-filtered home network without needing to be a Linux or networking expert.

Once provisioned, BRAW turns your Raspberry Pi into a **headless** (no monitor or keyboard required) network appliance managed from any browser on your local Wi-Fi at `http://braw.local:8085`. It handles hardware verification, network and router discovery, Pi-hole installation, live health and ad-blocking metrics, persistent diagnostics, and an emergency 3-layer-secured web terminal—all wrapped in a calm, bioluminescent dark-mode interface.

> **Honest Scope Note:** Pi-hole blocks ads and trackers at the DNS level, dramatically cleaning up everyday browsing across every device on your network. However, it cannot block ads served from the exact same domain as the content itself (such as certain in-app video ads), nor is it a replacement for a firewall, antivirus, or VPN.

---

## ✨ Key Features

- **Plug-and-Play SD Card Prep (Linux MVP):** One interactive script (`./scripts/prepare-sd.sh`) handles Raspberry Pi Imager, collects your single set of credentials (hashed safely before touching the SD card), adapts for Ethernet or Wi-Fi, and injects the automated first-boot payload.
- **Dynamic Dashboard Flow:** Opens on a guided **Next Steps** onboarding screen during initial setup, then automatically transforms into a clean **Main Action & Control Panel** once Pi-hole is live.
- **Synced Everyday Controls:** Toggle blocking on/off, trigger timed pauses, manage blocklists/allowlists/denylists (with automatic Gravity updates), view the **10 most recently blocked sites**, restart DNS, or reboot the Pi safely—always synced directly with Pi-hole's native engine.
- **Native Pi-hole Admin Link:** Jump straight into Pi-hole's full official admin interface in a new tab directly from BRAW's main navigation bar.
- **Live Metrics & Pi Health:** Real-time Pi-hole blocking percentage and time-series graphs alongside Raspberry Pi CPU, RAM, storage, CPU temperature, link speed, and live network traffic.
- **Modular Router Discovery & Honest Fallbacks:** Automatically identifies your gateway and router vendor, tracks DHCP reservation and router DNS distribution separately, and provides tailored step-by-step instructions whenever a consumer router cannot be automated safely.
- **3-Layer Secured Web Terminal:** Browser-based **`xterm.js`** terminal running **Oh My Zsh** with a 10-minute idle timeout, protected by BRAW login, terminal credential re-verification, and password-enforced `sudo`.
- **Action Locking & Persistent Diagnostics:** Blocking progress overlays and server-side task locks prevent accidental clicks mid-operation, while rotating logs, an in-app FAQ library, and one-click sanitized diagnostic reports make troubleshooting painless.

---

## 🚀 Quick Start (Linux)

> **Platform Status:** The MVP SD-card preparation workflow targets **Linux**. macOS and Windows prep scripts are planned for post-MVP releases.

### 1. Clone the Repository

```bash
git clone https://github.com/Raccoonatic/BRAW.git
cd BRAW
```

### 2. Run the SD Card Preparation Script

Insert your microSD card into your Linux computer and run:

```bash
chmod +x ./scripts/prepare-sd.sh
./scripts/prepare-sd.sh
```

The script will guide you through:
1. Downloading and launching **Raspberry Pi Imager** (or checking whether you have already flashed, unplugged, and re-inserted the microSD card).
2. Setting your **username**, **email** *(stored for future notification alerts)*, and **password** *(used across your Pi account, `sudo`, web dashboard, and SSH—never stored in plain text on the boot partition)*.
3. Choosing **Ethernet** *(recommended)* or **Wi-Fi** *(with credential format checks and local SSID scan where available)*.
4. Copying the tailored `braw-setup` first-boot payload directly onto the microSD card's `bootfs` partition.

### 3. Boot the Raspberry Pi & Open BRAW

1. Safely eject the microSD card and insert it into the Raspberry Pi.
2. Connect **Ethernet** *(recommended)* and plug in the **15 W USB-C power supply**.
3. Wait **3–5 minutes** for the initial setup page to come online, and allow up to **15 minutes** for full background provisioning to finish.
4. From any computer or phone on the same local network, open:

```text
http://braw.local:8085
```

> **What to Expect:** At first the address will be unreachable while the Pi boots. Within a few minutes, a live **"Setting Things Up"** screen will display installation progress before transitioning to your **`Hi, <USERNAME>`** login screen to finish configuring Pi-hole.
>
> **Fallback if Unreachable After 15 Minutes:** Some networks or VPNs block `.local` addresses. Find the Raspberry Pi's numeric IP address in your router's connected-devices list—or plug the included Micro HDMI cable into a monitor/TV to read the IP printed on screen—then visit `http://<PI_IP_ADDRESS>:8085`.

For complete setup walkthroughs and everyday controls, read **[`docs/USER_DOC.md`](./docs/USER_DOC.md)**.

---

## 🧩 Verified Hardware Baseline

BRAW automatically inspects hardware and OS compatibility before modifying anything. The reference configuration below is the official verified target for v1.0:

| Component | Reference Specification | Design Note |
| :--- | :--- | :--- |
| **Board** | Raspberry Pi 4 Model B (`aarch64` / BCM2711) | Full 64-bit ARM support; compatible with other supported 64-bit Pis. |
| **Memory (RAM)** | 4 GB | Comfortable headroom for Pi-hole, BRAW, SQLite, metrics, and future Unbound. |
| **Storage** | 64 GB microSD Card | Atomic config writes and capped log rotation minimize SD card wear. |
| **Power Supply** | 15 W USB-C (5V / 3A) | Meets official Pi 4 power requirements for continuous 24/7 operation. |
| **Enclosure & Cooling** | Black case + passive heatsink set | Silent operation; live CPU temperature monitoring is built into BRAW Metrics. |
| **Video Output** | 4K Micro HDMI cable | Optional first-boot screen fallback for checking the local IP address. |
| **Networking** | Gigabit Ethernet / Dual-Band Wi-Fi | Ethernet strongly recommended for lowest DNS latency and stability. |

---

## 📦 Installed Software & Version Pinning Policy

To guarantee a stable out-of-the-box experience, BRAW **strictly pins** its own Python dependencies and bundles all frontend libraries locally (so the dashboard stays functional even if internet DNS is temporarily down). Upstream system tools that only support latest-stable installation are documented by their last verified version, and BRAW displays non-intrusive **update notifications** rather than silently forcing upgrades.

| Component | Purpose | Pinning Strategy | Tested Version *(v1.0)* |
| :--- | :--- | :--- | :--- |
| **Raspberry Pi OS Lite (64-bit)** | Minimal headless Debian-based OS | Documented target release | *TBD — recorded in Milestone 1* |
| **Python 3** | Core engine & backend runtime | OS-provided 3.11+ + isolated `venv` | *TBD — recorded in Milestone 1* |
| **Flask + Waitress** | Lightweight web framework & WSGI server | **Strictly pinned** (`pyproject.toml`) | *TBD — recorded in Milestone 2* |
| **Jinja2 + HTMX + Pico.css** | Server-rendered UI & reactive updates | **Bundled locally** in repo | *TBD — recorded in Milestone 6* |
| **Chart.js** | Metrics & ad-blocking time-series graphs | **Bundled locally** in repo | *TBD — recorded in Milestone 6* |
| **xterm.js** | Browser-based SSH terminal emulator | **Bundled locally** in repo | *TBD — recorded in Milestone 6* |
| **Pi-hole (Core / FTL / Web)** | Network-level DNS filtering engine | Official installer (latest stable) | *TBD — recorded in Milestone 5* |
| **Zsh + Oh My Zsh** | Enhanced interactive shell for terminal | Latest stable *(graceful `bash` fallback)* | *Latest stable* |

---

## 🧠 Technical Overview

- **Core-First Python Architecture:** All inspection, networking, installation, and diagnostics live inside a shared Python Core Engine consumed by both the CLI (`--dry-run`, `--diagnose`) and the local web dashboard.
- **Zero-Dependency First-Boot Bootstrap:** Uses Linux `cloud-init` and an isolated Python virtual environment (PEP 668 compliant) to bring up a live setup progress server early in the boot cycle.
- **Persistent State & SD-Safe Storage:** Structured JSON snapshots, SQLite event/notification history, atomic file writes, pre-change configuration backups, and capped rotating logs under `/etc/pihole-deployer`, `/var/lib/pihole-deployer`, and `/var/log/pihole-deployer`.
- **Single Source of Truth with Pi-hole:** Controls read and write directly through Pi-hole's official local API and CLI—never duplicating state—so toggling a setting in BRAW reflects immediately in Pi-hole's native UI.
- **Modular Router Adapter Pattern:** Standardized interface separating router discovery, DHCP reservations, and DNS distribution, with guaranteed graceful fallback to tailored manual guidance (Level 3) and future support for OpenWrt / FRITZ!Box (Levels 1 & 2).
- **Defense-in-Depth Security:** Low-privilege `systemd` web service with scoped `sudoers` helpers, hashed credential provisioning, removal of passwordless `sudo` (`NOPASSWD`), and 3-layer authentication for the embedded SSH terminal.
- **Bioluminescent UI System:** Frosted-glass dark obsidian panels layered over a client-side HTML5 `<canvas>` dinoflagellate oil-slick trail (with a one-click Ambient FX toggle). See **[`docs/VIBE.md`](./docs/VIBE.md)**.

---

## 🗂️ Documentation Map

| Document | Audience | What's Inside |
| :--- | :--- | :--- |
| **[`README.md`](./README.md)** | Everyone | Project overview, quick start, hardware baseline, and software policy. |
| **[`LICENSE.md`](./LICENSE.md)** | Everyone | Proprietary copyright terms, usage restrictions, and third-party license notes. |
| **[`docs/USER_DOC.md`](./docs/USER_DOC.md)** | End Users & Admins | Stack overview, starting/stopping services, credentials, terminal usage, and health checks. |
| **[`docs/DEV_DOC.md`](./docs/DEV_DOC.md)** | Developers | From-scratch Linux dev setup, running tests, service/log commands, and data persistence map. |
| **[`docs/VIBE.md`](./docs/VIBE.md)** | Designers & Devs | Color palette, frosted-glass styling, logo usage rules, and bioluminescent canvas behavior. |

---

## 📚 Resources

- **Pi-hole & DNS:**
  - 👉 [Pi-hole Official Documentation](https://docs.pi-hole.net/)
  - 👉 [Pi-hole Unbound Recursive DNS Guide](https://docs.pi-hole.net/guides/dns/unbound/) *(Post-MVP)*
  - 👉 [NLnet Labs — About Unbound](https://nlnetlabs.nl/projects/unbound/about/)
- **Raspberry Pi & Provisioning:**
  - 👉 [Raspberry Pi Official Documentation](https://www.raspberrypi.com/documentation/)
  - 👉 [Raspberry Pi Imager](https://www.raspberrypi.com/software/)
- **Router Automation Research (Phase 2):**
  - 👉 [OpenWrt UCI System Documentation](https://openwrt.org/docs/guide-user/base-system/uci)
- **Web Stack & Shell:**
  - 👉 [Flask Documentation](https://flask.palletsprojects.com/)
  - 👉 [HTMX Documentation](https://htmx.org/docs/)
  - 👉 [Oh My Zsh](https://ohmyz.sh/)
- **Coffee:**
	- 👉 ☕.

- **Focus Boost:**<br>
	- [Background Noise](https://www.youtube.com/watch?v=kN-iEJ3Sbsc&list=PLcL9r1K3TSwpOVyQKP1MruSuY-NS99iQY)
	- [Foreground Noise](https://open.spotify.com/playlist/5O5q1xG6hNt7NDA8tmT2KJ?si=14d27a3440ee461b&pt=2d7cc61b518abad19be28b2c99cf7bd6)

- **Certified [42](https://www.42network.org/) methodology:**
	- 👉 Trial and Error.
	> 🦝 *Break it. Fix it. Make it better.* <br>✨ *Repeat until enlightenment (or burnout). 💥*


---

## 🤖 AI Usage

AI was used as an **architectural partner** throughout this project, primarily for:

- 🏗️ Architecture reviews, feasibility checks, and catching hidden Linux/networking traps early
- 📘 Translating dense networking, DNS, and system-administration concepts into plain language
- 🛡️ Security auditing *(a.k.a. "no, please do not put plain-text passwords on a FAT32 boot partition")*
- ✍️ Drafting structured documentation, test scaffolding, and beginner-friendly troubleshooting guides

---

## ⚖️ License

Copyright © 2026 **Luis "Mapache" Torcate**. All Rights Reserved.

This repository is **source-visible and proprietary**. While the code may be viewed publicly on GitHub, no part of this software, its documentation, or its original brand assets may be copied, modified, distributed, sublicensed, or used—commercially or non-commercially—without explicit written permission from the copyright holder.

Third-party open-source tools installed or referenced by BRAW (including Pi-hole, Raspberry Pi OS, Flask, HTMX, Chart.js, xterm.js, and Oh My Zsh) remain the property of their respective authors under their own licenses. See **[`LICENSE.md`](./LICENSE.md)** for full terms.

---

## 🎄 Final Notes 🦝✨

If you made it this far…

**Merry Christmas.**
May your Wi-Fi stay fast, your Pi stay cool, and your screens stay blissfully ad-free.

Take a break. Drink water. Enjoy the holidays.

<p align="center">
  <img src=".assets/main.png" alt="Mapache Brand Logo" width="220">
</p>
