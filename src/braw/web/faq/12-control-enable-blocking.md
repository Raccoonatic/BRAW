<!-- ********************************************************************** -->
<!--                                                                        -->
<!--                                                 ▒▓              ▓▒     -->
<!-- 12-control-enable-blocking.md                  ▒▒ ▓▓▓        ▓▓▓ ▒▒    -->
<!--                                                ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒    -->
<!-- By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█     -->
<!--                                                 ███████░░░░███████     -->
<!-- Created: 2026/12/25 16:30:06 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░    -->
<!-- Updated: 2026/12/25 16:30:20 by Mapache            ▒ ░██  ██░ ▒        -->
<!--                                                       ██████           -->
<!--                                                                        -->
<!-- ********************************************************************** -->

# Control Panel: Enable Blocking

<!-- tags: control panel, enable, resume, blocking, ads -->

**Enable Blocking** activates Pi-hole's DNS ad and tracker filtering across every device pointed at your Raspberry Pi.

## When to Use It

- **After disabling blocking indefinitely:** Turns filtering back on immediately.
- **During a timed pause (`5m`, `15m`, `30m`, `1h`):** You do not need to wait for the countdown to finish—tapping **Enable Blocking** resumes protection right away.

## What Happens When You Click It

1. Whenever Pi-hole is currently **Paused** or **Disabled**, BRAW opens a blurred confirmation popup asking you to confirm resuming protection.
2. Once confirmed, BRAW runs `pihole enable` directly against Pi-hole's engine.
3. The live **Pi-hole Status** pill inside the menu switches to **Working** (green), and Pi-hole's native Admin UI updates instantly to match.

*See also: [Control Panel Overview](/faq/11-control-panel-overview) • [Disable Blocking](/faq/13-control-disable-blocking)*
