<!-- ********************************************************************** -->
<!--                                                                        -->
<!--                                                 ▒▓              ▓▒     -->
<!-- 03-ipv6-ads-still-showing.md                   ▒▒ ▓▓▓        ▓▓▓ ▒▒    -->
<!--                                                ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒    -->
<!-- By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█     -->
<!--                                                 ███████░░░░███████     -->
<!-- Created: 2026/12/23 22:47:56 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░    -->
<!-- Updated: 2026/12/23 22:47:59 by Mapache            ▒ ░██  ██░ ▒        -->
<!--                                                       ██████           -->
<!--                                                                        -->
<!-- ********************************************************************** -->

# Why Are Ads Still Showing? (IPv6 DNS Bypass)

<!-- tags: ipv6, bypass, ads, troubleshooting, mobile -->

If Pi-hole is working on your Raspberry Pi (passing the **Diagnostics** test) but phones or laptops on your Wi-Fi still show ads, the most common culprit is **IPv6 DNS**.

## Why This Happens

Many modern internet routers hand out *two* DNS settings to your devices:
- An **IPv4 DNS server** (pointing to your Raspberry Pi), and
- An **IPv6 DNS server** (still pointing to your Internet Service Provider).

Phones and modern computers often prefer IPv6, meaning they quietly skip Pi-hole unless IPv6 DNS is handled too.

## How to Fix It

- **Option A (Simplest):** In your router's **IPv6** settings, disable **IPv6 DNS / RDNSS** advertisement (or temporarily disable IPv6 on the LAN) if your home network does not require it.
- **Option B (Keep IPv6):** Set your router's **IPv6 Primary DNS** to your Raspberry Pi's local IPv6 address (listed in `braw network`).
- **Also check browser settings:** Turn off **"Secure DNS / DNS-over-HTTPS (DoH)"** or **"Private DNS"** on devices if they are bypassing your local network DNS.
