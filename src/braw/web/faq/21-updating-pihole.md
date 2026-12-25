<!-- ********************************************************************** -->
<!--                                                                        -->
<!--                                                 ▒▓              ▓▒     -->
<!-- 21-updating-pihole.md                          ▒▒ ▓▓▓        ▓▓▓ ▒▒    -->
<!--                                                ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒    -->
<!-- By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█     -->
<!--                                                 ███████░░░░███████     -->
<!-- Created: 2026/12/25 16:46:03 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░    -->
<!-- Updated: 2026/12/25 16:46:09 by Mapache            ▒ ░██  ██░ ▒        -->
<!--                                                       ██████           -->
<!--                                                                        -->
<!-- ********************************************************************** -->

# Updating Pi-hole (via Terminal)

<!-- tags: update, upgrade, pihole, pihole -up, terminal, maintenance -->

BRAW intentionally keeps **Pi-hole core software updates** inside the Terminal instead of a one-click dashboard button. Major Pi-hole upgrades can occasionally change settings or require reading release notes first, and running them in the Terminal lets you see every step clearly.

> *(Remember: Updating your **blocklists** is separate and automatic—use **[Update Gravity](/faq/14-control-update-gravity)** on the Control Panel for blocklist refreshes.)*

## Step 1: Check Your Current & Available Versions

Open **Menu (`☰`) → Terminal** (or [connect via SSH](/faq/20-connecting-with-ssh)) and run:

```bash
pihole -v
```

This shows the installed version and the latest available version for **Core**, **Web**, and **FTL**.

## Step 2: Run the Official Pi-hole Updater

If a newer version is available, run:

```bash
sudo pihole -up
```

Enter your password when prompted and wait until the updater reports completion. Your blocklists, Unbound configuration, Allowlist, Denylist, and BRAW dashboard settings are preserved automatically.

## Step 3: Verify Everything Works Afterward

Never assume an upgrade succeeded just because it finished—confirm live DNS filtering and BRAW health right away:

```bash
pihole status
dig @127.0.0.1 example.com +short
braw diagnose
```

Confirm that `pihole status` reports blocking is enabled and `dig` returns an IP address cleanly.

*See also: [Updating Your Raspberry Pi OS](/faq/22-updating-raspberry-pi)*
