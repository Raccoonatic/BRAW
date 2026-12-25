<!-- ********************************************************************** -->
<!--                                                                        -->
<!--                                                 ▒▓              ▓▒     -->
<!-- 09-accessing-pihole-admin.md                   ▒▒ ▓▓▓        ▓▓▓ ▒▒    -->
<!--                                                ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒    -->
<!-- By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█     -->
<!--                                                 ███████░░░░███████     -->
<!-- Created: 2026/12/25 16:16:05 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░    -->
<!-- Updated: 2026/12/25 16:16:09 by Mapache            ▒ ░██  ██░ ▒        -->
<!--                                                       ██████           -->
<!--                                                                        -->
<!-- ********************************************************************** -->

# How to Open Pi-hole's Native Admin Interface

<!-- tags: pihole, admin, ui, menu, hamburger, dashboard, settings -->

BRAW handles your everyday ad-blocking controls in a clean mobile-friendly dashboard, while keeping **Pi-hole's full official Admin UI** one tap away whenever you want advanced settings (like Pi-hole's built-in DHCP server, regex rules, or detailed query logs).

<p><a class="btn btn-primary" href="{{PIHOLE_ADMIN_URL}}" target="_blank" rel="noopener noreferrer">Open Pi-hole Admin Now ↗</a></p>

## How to Reach It From Any Page in BRAW

1. Look at the compact circular **Navigation Disc** at the top center of the screen.
2. Tap or scroll to the **3-line Menu icon** (`☰`) to open the centered menu drawer.
3. Tap **Open Pi-hole Admin ↗** (just below the live Pi-hole Status pill).

Pi-hole's native admin panel always opens in a **new browser tab** (`{{PIHOLE_ADMIN_URL}}`) using Pi-hole's **High-Contrast Dark** theme.

## Everything Stays in Sync

BRAW never keeps a separate shadow copy of your lists or blocking switch. Whether you pause blocking, allow a site, or add a blocklist in BRAW or inside Pi-hole Admin, both interfaces read from the exact same Pi-hole engine and update immediately.
