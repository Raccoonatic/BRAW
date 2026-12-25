<!-- ********************************************************************** -->
<!--                                                                        -->
<!--                                                 ▒▓              ▓▒     -->
<!-- 15-control-restart-dns.md                      ▒▒ ▓▓▓        ▓▓▓ ▒▒    -->
<!--                                                ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒    -->
<!-- By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█     -->
<!--                                                 ███████░░░░███████     -->
<!-- Created: 2026/12/25 16:32:35 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░    -->
<!-- Updated: 2026/12/25 16:32:42 by Mapache            ▒ ░██  ██░ ▒        -->
<!--                                                       ██████           -->
<!--                                                                        -->
<!-- ********************************************************************** -->

# Control Panel: Restart DNS

<!-- tags: control panel, restart dns, reloaddns, ftl, troubleshooting -->

**Restart DNS** tells Pi-hole's DNS engine (`pihole-FTL`) to cleanly reload its configuration and cached DNS records—**without** rebooting the entire Raspberry Pi.

## When to Use It

- After changing advanced DNS settings in Pi-hole Admin or editing `/etc/hosts`.
- If a domain you just added to your Allowlist or Denylist still appears stuck in cache.
- As a quick first troubleshooting step if websites feel sluggish to resolve.

## How Long Does It Take?

Only **1–3 seconds**. Your Raspberry Pi stays powered on, SSH stays connected, and BRAW remains online.

*See also: [Control Panel Overview](/faq/11-control-panel-overview) • [Reboot Pi](/faq/16-control-reboot-pi)*
