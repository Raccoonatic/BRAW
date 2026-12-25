<!-- ********************************************************************** -->
<!--                                                                        -->
<!--                                                 ▒▓              ▓▒     -->
<!-- 23-updating-braw.md                            ▒▒ ▓▓▓        ▓▓▓ ▒▒    -->
<!--                                                ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒    -->
<!-- By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█     -->
<!--                                                 ███████░░░░███████     -->
<!-- Created: 2026/12/25 17:15:33 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░    -->
<!-- Updated: 2026/12/25 17:15:37 by Mapache            ▒ ░██  ██░ ▒        -->
<!--                                                       ██████           -->
<!--                                                                        -->
<!-- ********************************************************************** -->

# Updating BRAW (Web Dashboard & Core Scripts)

<!-- tags: update, upgrade, braw, github, terminal, version, maintenance -->

Whenever new improvements, UI polish, or bug fixes are published to BRAW's GitHub repository, you can update your Raspberry Pi directly from the Terminal—**without** re-flashing your microSD card or losing any settings.

> **What stays completely untouched:** Your BRAW login password, setup progress, Pi-hole blocklists, Allowlist/Denylist, Unbound DNS configuration, static IP, and notification history are all preserved automatically.

## Step 1: Check If an Update Is Available (Optional, Read-Only)

Open **Menu (`☰`) → Terminal** (or [connect via SSH](/faq/20-connecting-with-ssh)) and run:

```bash
braw update --check
```

This checks GitHub for the latest version and displays the newest commit summary without changing anything on your Raspberry Pi.

## Step 2: Install the Latest BRAW Update

To download and apply the latest update, run:

```bash
braw update
```
Enter your Linux password when `sudo` prompts you. BRAW will automatically:
1. Download the newest code snapshot from GitHub and verify that core files are intact.
2. Swap the updated dashboard files into `/opt/pihole-deployer` (rolling back automatically if anything goes wrong).
3. Update Python dependencies only if needed and refresh brand assets.
4. Restart `braw.service` **2 seconds after finishing** so the update message appears cleanly first.

## Step 3: Verify the Update Worked

1. If you ran `braw update` inside BRAW's built-in web terminal, wait 5 seconds and hard-refresh your browser (`Ctrl+Shift+R` or pull-to-refresh on mobile).
2. Confirm the BRAW service is running cleanly from the Terminal:

```bash
sudo systemctl status braw.service --no-pager
braw update --check
```

You should see `active (running)` and `braw update --check` reporting that you are up to date with the latest GitHub commit.

*(Remember: `braw update` updates **BRAW itself**. To update Pi-hole or Raspberry Pi OS, see Updating [Pi-hole (via Terminal)](/faq/21-updating-pihole) and [Updating Your Raspberry Pi OS.](/faq/22-updating-raspberry-pi))*
