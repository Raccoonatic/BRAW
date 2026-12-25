<!-- ********************************************************************** -->
<!--                                                                        -->
<!--                                                 ▒▓              ▓▒     -->
<!-- 16-control-reboot-pi.md                        ▒▒ ▓▓▓        ▓▓▓ ▒▒    -->
<!--                                                ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒    -->
<!-- By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█     -->
<!--                                                 ███████░░░░███████     -->
<!-- Created: 2026/12/25 16:39:17 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░    -->
<!-- Updated: 2026/12/25 16:39:21 by Mapache            ▒ ░██  ██░ ▒        -->
<!--                                                       ██████           -->
<!--                                                                        -->
<!-- ********************************************************************** -->

# Control Panel: Reboot Pi

<!-- tags: control panel, reboot, restart, raspberry pi, power -->

**Reboot Pi** performs a clean, safe Linux restart (`systemctl reboot`) of your entire Raspberry Pi.

## When to Use It

- After installing major Raspberry Pi OS kernel or security updates in the Terminal.
- If the Raspberry Pi feels sluggish or a network interface needs a clean reset.
- *(Note: If you only need to refresh Pi-hole's DNS resolver, use [Restart DNS](/faq/15-control-restart-dns) instead—it finishes in 2 seconds without taking your network offline.)*

## What Happens When You Click It

1. BRAW opens a blurred confirmation popup so you cannot reboot accidentally.
2. Once confirmed, BRAW schedules a clean shutdown/restart and shows the **Rebooting Raspberry Pi** overlay.
3. Local DNS and the dashboard pause for roughly **45–60 seconds** while the Pi restarts, then your browser automatically reconnects once `/api/health` responds again.

> **Tip:** Always reboot or shut down cleanly instead of unplugging the USB-C power cable directly—sudden power loss can corrupt microSD cards over time.

*See also: [Control Panel Overview](/faq/11-control-panel-overview) • [Restart DNS](/faq/15-control-restart-dns)*
