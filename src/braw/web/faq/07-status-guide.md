<!-- ********************************************************************** -->
<!--                                                                        -->
<!--                                                 ▒▓              ▓▒     -->
<!-- 07-status-guide.md                             ▒▒ ▓▓▓        ▓▓▓ ▒▒    -->
<!--                                                ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒    -->
<!-- By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█     -->
<!--                                                 ███████░░░░███████     -->
<!-- Created: 2026/12/24 01:28:56 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░    -->
<!-- Updated: 2026/12/24 01:29:17 by Mapache            ▒ ░██  ██░ ▒        -->
<!--                                                       ██████           -->
<!--                                                                        -->
<!-- ********************************************************************** -->

# Understanding BRAW Status Labels

<!-- tags: status, working, paused, warning, failed, unsupported, badges -->

BRAW uses consistent color-coded status pills across the menu, **Next Steps**, **Control Panel**, and **Diagnostics**. What each label means depends on where you see it.

## 🟢 Working

- **Ad-Blocking (Menu / Control Panel):** Pi-hole is installed, running, and actively filtering ads and trackers.
- **Hardware & OS Check:** Your Raspberry Pi, RAM, storage, ports, and CPU temperature are all within healthy limits.
- **Router DNS / Diagnostics:** Devices are resolving websites normally and ad domains are being blocked cleanly.

## 🟠 Paused / Needs Attention

- **Paused (Menu / Control Panel):** Pi-hole is installed, but ad-blocking is temporarily paused (for example, after clicking **Pause 5m**) or manually disabled.
- **Needs Attention (Hardware / Network):** BRAW can still run, but spotted something worth checking—such as an IPv6 DNS server that might bypass Pi-hole, Wi-Fi instead of Ethernet, or elevated CPU temperature (65–75 °C).
- **Needs Attention (Router DHCP):** Your Raspberry Pi does not have a confirmed DHCP IP reservation on your router yet.

## ⚪ Not Configured

- **Ad-Blocking / Pi-hole:** Pi-hole has not been installed yet—visit **Next Steps** to run the guided setup.
- **Router DNS Distribution:** Pi-hole is working on the Raspberry Pi itself, but your home router hasn't been pointed to the Pi's IP address yet.

## 🟣 Unsupported

- **Router Integration:** Your home router does not expose an automated API that BRAW can safely configure for you. This is normal for most ISP routers—follow the tailored manual steps in **Next Steps** instead.
- **Hardware / OS:** The device does not meet minimum requirements (such as less than 512 MB RAM or a non-APT Linux distribution).

## 🌸 Failed

- **Diagnostics / Background Tasks:** A required check or system action returned an error (for example, Pi-hole DNS stopped answering, or the gateway router is unreachable). Check the **Notice** tab for the likely cause and suggested next step, or download the sanitized diagnostics report.
