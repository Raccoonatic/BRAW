<!-- ********************************************************************** -->
<!--                                                                        -->
<!--                                                 ▒▓              ▓▒     -->
<!-- 10-raspberry-pi-static-ip.md                   ▒▒ ▓▓▓        ▓▓▓ ▒▒    -->
<!--                                                ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒    -->
<!-- By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█     -->
<!--                                                 ███████░░░░███████     -->
<!-- Created: 2026/12/25 16:16:13 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░    -->
<!-- Updated: 2026/12/25 16:16:31 by Mapache            ▒ ░██  ██░ ▒        -->
<!--                                                       ██████           -->
<!--                                                                        -->
<!-- ********************************************************************** -->

# Raspberry Pi Static IP Setup & Troubleshooting

<!-- tags: static ip, ip address, nmcli, netplan, network, dhcp, nos, router -->

> **Current Configured Pi IP:** `{{PI_IP}}`
> **Status:** {{PI_STATIC_STATUS}}

Because every phone, laptop, and TV on your network sends its DNS requests to your Raspberry Pi, the Pi needs to keep the **same local IP address** even after a reboot or power outage.

## What BRAW Does Automatically on First Boot

During first-boot setup, BRAW detects your Pi's active network interface (`{{PI_INTERFACE}}`), current LAN IP (`{{PI_CIDR}}`), and router gateway (`{{PI_GATEWAY}}`), disables `cloud-init` network resets, and locks that IP statically using Linux's network manager (`netplan` or `nmcli`).

> **Important Tip for ISP Routers (like NOS):** Even when the Pi requests a static IP, your router should still know not to hand `{{PI_IP}}` to another device. Either add a **DHCP Reservation** for the Pi on your router, or narrow your router's automatic DHCP pool (for example, `192.168.1.20` – `192.168.1.254`) so your Pi's IP sits safely outside the automatic pool.

## How to Verify Your Static IP From the Terminal

Open **Menu (`☰`) → Terminal** and run:

```bash
braw network
```

Confirm that **IPv4 Address** shows `{{PI_IP}} (Static / Manual)` and **Default Gateway** is reachable. You can also inspect the raw address directly with:

```bash
ip -4 addr show {{PI_INTERFACE}}
```

## How to Set or Change the Static IP Manually (`nmcli`)

If you ever move your Raspberry Pi to a different router or want to assign a new static IP (for example, `192.168.1.5`):

1. Find the exact NetworkManager connection profile name for your active interface:
	```bash
	nmcli -t -f NAME,DEVICE con show --active
	```
2. Replace `PROFILE_NAME` with the name shown before `:{{PI_INTERFACE}}` and apply your desired IP, subnet (`/24`), and gateway:
	```bash
	sudo nmcli con mod "PROFILE_NAME" \
	  ipv4.addresses {{PI_CIDR}} \
	  ipv4.gateway {{PI_GATEWAY}} \
	  ipv4.dns "1.1.1.1 1.0.0.1" \
	  ipv4.method manual
	sudo nmcli con up "PROFILE_NAME"
	```
3. Verify the change took effect:
	```bash
	Verify the change took effect:
	```

*(Note: If `nmcli` lists a `netplan-*` Ethernet profile, check `/etc/netplan/99-braw-static-ip.yaml` and run `sudo netplan apply` after editing.)*
