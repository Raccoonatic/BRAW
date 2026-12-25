<!-- ********************************************************************** -->
<!--                                                                        -->
<!--                                                 ▒▓              ▓▒     -->
<!-- 18-what-is-firebog.md                          ▒▒ ▓▓▓        ▓▓▓ ▒▒    -->
<!--                                                ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒    -->
<!-- By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█     -->
<!--                                                 ███████░░░░███████     -->
<!-- Created: 2026/12/25 16:40:17 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░    -->
<!-- Updated: 2026/12/25 16:40:24 by Mapache            ▒ ░██  ██░ ▒        -->
<!--                                                       ██████           -->
<!--                                                                        -->
<!-- ********************************************************************** -->

# What Is Firebog?

<!-- tags: firebog, blocklists, adlists, green, ticked, gravity -->

**The Firebog** (`firebog.net`) is a widely trusted, community-maintained directory of DNS blocklists curated specifically for Pi-hole. Instead of forcing you to hunt down blocklists manually, BRAW automatically subscribes to Firebog's **Verified Green ("Ticked")** lists during setup.

## What Does "Green / Ticked" Mean?

Firebog categorizes blocklists by how aggressive they are:

- **Green (Ticked) Lists — BRAW's Default:** Actively maintained lists carefully vetted to block ads, telemetry, phishing, and trackers with **minimal breakage** on everyday websites and apps.
- **Blue / Crossed-Out Lists (Not Added by Default):** More aggressive lists that block extra domains but can break shopping carts, banking logins, or streaming apps if you do not tune them manually.

## Managing Your Blocklists Later

- Pi-hole refreshes all subscribed Firebog lists automatically every week, or anytime you click **[Update Gravity](/faq/14-control-update-gravity)** on the Control Panel.
- You can inspect, add, or remove lists under **Subscribed Blocklists → Show** on your main **Panel**.
- If a Firebog list ever blocks a legitimate site you need, check **Recently Blocked Sites** on your main Panel and click **Allow**—your personal Allowlist always overrides blocklists.
