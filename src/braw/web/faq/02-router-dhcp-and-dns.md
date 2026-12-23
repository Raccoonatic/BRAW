<!-- ********************************************************************** -->
<!--                                                                        -->
<!--                                                 ▒▓              ▓▒     -->
<!-- 02-router-dhcp-and-dns.md                      ▒▒ ▓▓▓        ▓▓▓ ▒▒    -->
<!--                                                ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒    -->
<!-- By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█     -->
<!--                                                 ███████░░░░███████     -->
<!-- Created: 2026/12/23 22:47:14 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░    -->
<!-- Updated: 2026/12/23 22:47:17 by Mapache            ▒ ░██  ██░ ▒        -->
<!--                                                       ██████           -->
<!--                                                                        -->
<!-- ********************************************************************** -->

# How to Point Your Home Router to Pi-hole

<!-- tags: router, dhcp, dns, static ip, network -->

Installing Pi-hole gets ad-blocking running on the Raspberry Pi itself. To protect **every device** on your Wi-Fi and Ethernet automatically, your home router needs two settings.

## Step 1: DHCP Reservation (Keep the Pi's IP Permanent)

Routers normally hand out temporary IP addresses that can change after a power outage. If the Pi's IP changes, your network won't know where to find Pi-hole.

1. Open your router's admin page (shown on BRAW's **Next Steps** page, usually `http://192.168.1.1`).
2. Look under **LAN**, **DHCP**, or **Local Network** for **DHCP Reservation**, **Address Reservation**, or **Static Lease**.
3. Pair your Raspberry Pi's **MAC Address** with its current **IPv4 Address** (both are listed in BRAW) and save.

## Step 2: Set Router DNS to Your Raspberry Pi

1. Inside your router's **LAN / DHCP Server** settings, find **Primary DNS Server** and enter your Raspberry Pi's IPv4 address.
2. **Important:** Leave **Secondary DNS** blank (or enter the Raspberry Pi's IP again). If you put `8.8.8.8` or `1.1.1.1` as Secondary DNS, devices will randomly bypass Pi-hole and show ads.
3. Save changes, then toggle Wi-Fi off and on on your phone to test.
