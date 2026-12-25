<!-- ********************************************************************** -->
<!--                                                                        -->
<!--                                                 ▒▓              ▓▒     -->
<!-- 14-control-update-gravity.md                   ▒▒ ▓▓▓        ▓▓▓ ▒▒    -->
<!--                                                ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒    -->
<!-- By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█     -->
<!--                                                 ███████░░░░███████     -->
<!-- Created: 2026/12/25 16:32:24 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░    -->
<!-- Updated: 2026/12/25 16:32:31 by Mapache            ▒ ░██  ██░ ▒        -->
<!--                                                       ██████           -->
<!--                                                                        -->
<!-- ********************************************************************** -->

# Control Panel: Update Gravity

<!-- tags: control panel, gravity, blocklists, firebog, adlists, update -->

**Gravity** is Pi-hole's master database of blocked ad and tracking domains. It downloads every subscribed blocklist (including your **Firebog** green lists), removes duplicates, applies your custom Allowlist and Denylist, and compiles them into a fast lookup table.

## When to Click Update Gravity

- Pi-hole automatically updates Gravity once a week in the background, so you rarely need to click this manually.
- Click **Update Gravity** anytime you want to pull the latest domain updates right away, or after editing blocklists in Pi-hole's native Admin UI.
- *(Note: Adding or removing a blocklist directly in BRAW already runs Gravity automatically for you.)*

## What Happens While It Runs

BRAW displays the blurred **blocking progress overlay** across all open tabs while `pihole -g` downloads and rebuilds `gravity.db` (usually 15–60 seconds). Normal DNS resolution keeps working while Gravity refreshes.

*See also: [Control Panel Overview](/faq/11-control-panel-overview) • [What Is Firebog?](/faq/18-what-is-firebog)*
