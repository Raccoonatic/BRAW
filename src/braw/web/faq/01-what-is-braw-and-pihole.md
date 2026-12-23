<!-- ********************************************************************** -->
<!--                                                                        -->
<!--                                                 ▒▓              ▓▒     -->
<!-- 01-what-is-braw-and-pihole.md                  ▒▒ ▓▓▓        ▓▓▓ ▒▒    -->
<!--                                                ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒    -->
<!-- By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█     -->
<!--                                                 ███████░░░░███████     -->
<!-- Created: 2026/12/23 22:46:34 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░    -->
<!-- Updated: 2026/12/23 22:46:39 by Mapache            ▒ ░██  ██░ ▒        -->
<!--                                                       ██████           -->
<!--                                                                        -->
<!-- ********************************************************************** -->

# What Are BRAW and Pi-hole?

<!-- tags: basics, dns, gravity, overview -->

**Pi-hole** is a network-wide ad and tracker blocker that runs on your Raspberry Pi. **BRAW** is the beginner-friendly control panel layered on top of Pi-hole so you can manage it cleanly without memorizing Linux commands.

## How DNS Ad-Blocking Works

Every time a phone, laptop, or smart TV opens a website, it asks a **DNS server** (the internet's phonebook) to turn a name like `example.com` into a numeric IP address.

- **Normal websites:** Pi-hole forwards the lookup to your chosen upstream DNS provider (like Cloudflare `1.1.1.1`) and loads the page normally.
- **Known ad & tracker domains:** Pi-hole replies with `0.0.0.0` (a dead end), stopping the ad from ever downloading.

## What Is Gravity?

**Gravity** is Pi-hole's master database of blocked domains, built by combining all your subscribed blocklists. Whenever you add or remove a blocklist in BRAW, Gravity runs automatically so your changes take effect right away.
