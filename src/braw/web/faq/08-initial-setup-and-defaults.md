<!-- ********************************************************************** -->
<!--                                                                        -->
<!--                                                 ▒▓              ▓▒     -->
<!-- 08-initial-setup-and-defaults.md               ▒▒ ▓▓▓        ▓▓▓ ▒▒    -->
<!--                                                ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒    -->
<!-- By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█     -->
<!--                                                 ███████░░░░███████     -->
<!-- Created: 2026/12/25 16:15:50 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░    -->
<!-- Updated: 2026/12/25 16:15:52 by Mapache            ▒ ░██  ██░ ▒        -->
<!--                                                       ██████           -->
<!--                                                                        -->
<!-- ********************************************************************** -->

# BRAW Initial Setup & Default Configuration

<!-- tags: setup, tutorial, next steps, defaults, installation, onboarding -->

When you first boot your Raspberry Pi with BRAW, the **Next Steps** guided tutorial walks you through four focused goals—verifying your Pi, installing the ad-blocking stack, keeping your Pi's IP address stable, and pointing your home network to Pi-hole.

<p><a class="btn btn-primary" href="{{SETUP_URL}}">Revisit the Guided Setup Tutorial →</a></p>

## What BRAW Configures Automatically by Default

You do not need to tune dozens of technical menus to get a strong, private setup. Out of the box, BRAW configures:

- **Pi-hole v6:** Your local DNS ad-blocking engine on port `53`, with its native web interface automatically set to the **High-Contrast Dark** theme.
- **Unbound Local Recursive DNS:** Installed locally on `127.0.0.1#5335` with cryptographic **DNSSEC** validation enabled, so your DNS lookups go directly to root servers instead of Google or Cloudflare.
- **Firebog Verified Green Blocklists:** Automatically imports Firebog's curated low-false-positive ("ticked / green") ad and tracker lists and builds Pi-hole's Gravity database.
- **Automatic Static LAN IP:** Locks the Raspberry Pi to its detected LAN IP address during first boot so it always stays reachable at the same address.
- **Hardened Security:** Runs BRAW as a restricted Linux service user, removes passwordless `sudo`, and protects the web terminal with 3-layer login and a 10-minute idle lock.

## What Happens in the 4 Tutorial Goals

1. **Goal 1 — Check Your Raspberry Pi:** Confirms your Pi's hardware, storage space, and internet connection are healthy.
2. **Goal 2 — Install Pi-hole + Unbound:** One click installs Pi-hole v6, configures Unbound, imports Firebog's green lists, and verifies local DNS answers.
3. **Goal 3 — Keep Your Pi's IP Permanent:** Gives you your Pi's IP and MAC address so you can add a router reservation (or narrow your ISP router's DHCP range).
4. **Goal 4 — Point Your Network to Pi-hole:** Guides you through setting your router's Primary DNS to your Pi (with built-in workarounds for locked ISP hubs like NOS) and celebrates once finished.

Need to re-run a check or view your Pi's IP and MAC instructions again? Use the button at the top of this article anytime to revisit the tutorial.
