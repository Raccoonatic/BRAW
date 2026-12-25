<!-- ********************************************************************** -->
<!--                                                                        -->
<!--                                                 ▒▓              ▓▒     -->
<!-- 22-updating-raspberry-pi.md                    ▒▒ ▓▓▓        ▓▓▓ ▒▒    -->
<!--                                                ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒    -->
<!-- By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█     -->
<!--                                                 ███████░░░░███████     -->
<!-- Created: 2026/12/25 16:50:06 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░    -->
<!-- Updated: 2026/12/25 16:50:16 by Mapache            ▒ ░██  ██░ ▒        -->
<!--                                                       ██████           -->
<!--                                                                        -->
<!-- ********************************************************************** -->

# Updating Your Raspberry Pi OS

<!-- tags: update, upgrade, apt, linux, raspberry pi, security, maintenance -->

Every month or two, it is good practice to install Linux security patches and package updates (including updates for **Unbound**, **OpenSSH**, and **Debian / Raspberry Pi OS**).

## Step 1: Download Package Lists & Install Updates

Open **Menu (`☰`) → Terminal** (or [connect via SSH](/faq/20-connecting-with-ssh)) and run:

```bash
sudo apt update && sudo apt full-upgrade -y
```

- `apt update` refreshes the list of available software patches.
- `apt full-upgrade` -y safely downloads and installs all pending updates and dependency changes.

## Step 2: Clean Up Unused Old Packages (Optional)

Free up microSD space left behind by replaced libraries:

```bash
sudo apt autoremove -y
```

## Step 3: Reboot If a Kernel Update Was Installed

Check whether Linux recommends a reboot after the upgrade:

```bash
test -f /var/run/reboot-required && echo "Reboot recommended" || echo "No reboot needed"
```

If it says **Reboot recommended**, use [**Reboot Pi**](/faq/16-control-reboot-pi) on BRAW's Control Panel (or run `sudo reboot`), wait ~60 seconds, and verify health with:

```bash
braw inspect
braw diagnose
```

*See also: [Updating Pi-hole (via Terminal)](/faq/21-updating-pihole) • [Control Panel: Reboot Pi](https://www.google.com/search?q=/faq/16-control-reboot-pi)*
