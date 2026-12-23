<!-- ********************************************************************** -->
<!--                                                                        -->
<!--                                                 ▒▓              ▓▒     -->
<!-- 05-site-broken-or-pausing-blocking.md          ▒▒ ▓▓▓        ▓▓▓ ▒▒    -->
<!--                                                ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒    -->
<!-- By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█     -->
<!--                                                 ███████░░░░███████     -->
<!-- Created: 2026/12/23 22:49:04 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░    -->
<!-- Updated: 2026/12/23 22:49:12 by Mapache            ▒ ░██  ██░ ▒        -->
<!--                                                       ██████           -->
<!--                                                                        -->
<!-- ********************************************************************** -->

# A Website Isn't Loading — How Do I Fix It?

<!-- tags: allowlist, whitelist, pause, broken site, blocking -->

Occasionally a strict blocklist blocks a shopping link, streaming video player, or game login that you actually want to use. BRAW makes fixing this painless.

## Quick Test: Pause Blocking for 5 Minutes

1. Open BRAW's **Control Panel**.
2. Click **Pause 5m** and reload the website.
3. If the site suddenly works, Pi-hole blocked one of its domains. (Blocking automatically resumes after 5 minutes.)

## Permanently Allow a Domain

1. Scroll down to **10 Most Recently Blocked Sites** on the Control Panel right after loading the broken page.
2. Spot the domain tied to that site and click **Allow** next to it—or type the domain manually into the **Allowlist** box.
3. Wait a few seconds and refresh the webpage.

## Still Broken?

Run a **Diagnostic Check** from the **Notifications** tab and click **Download diagnostic-report.txt**—it strips out all passwords automatically so it's safe to share when asking for help.
