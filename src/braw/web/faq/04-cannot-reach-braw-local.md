<!-- ********************************************************************** -->
<!--                                                                        -->
<!--                                                 ▒▓              ▓▒     -->
<!-- 04-cannot-reach-braw-local.md                  ▒▒ ▓▓▓        ▓▓▓ ▒▒    -->
<!--                                                ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒    -->
<!-- By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█     -->
<!--                                                 ███████░░░░███████     -->
<!-- Created: 2026/12/23 22:48:33 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░    -->
<!-- Updated: 2026/12/23 22:48:36 by Mapache            ▒ ░██  ██░ ▒        -->
<!--                                                       ██████           -->
<!--                                                                        -->
<!-- ********************************************************************** -->

# Can't Open braw.local:8085?

<!-- tags: braw.local, mdns, connection, ip address, first boot -->

During the very first boot after flashing your microSD card, the Raspberry Pi needs **up to 15 minutes** to expand storage, install packages, and start BRAW.

## Quick Checklist

1. **Wait 3–5 minutes after plugging in power:** At first the page won't load; soon it switches to the live *"Setting Things Up"* progress bar, and finally to your login screen.
2. **Turn off VPNs & Guest Wi-Fi:** If your laptop or phone is connected to a VPN or a "Guest" Wi-Fi network, it cannot see local home devices like `braw.local`.
3. **Use the numeric IP address instead:** Some Windows PCs and Android phones do not resolve `.local` names reliably.
   - Check your router's **Connected Devices** list for a device named `braw`, **or**
   - Plug the included Micro HDMI cable into a TV/monitor to read the Pi's IP address on screen.
   - Open `http://<PI_IP_ADDRESS>:8085` (for example, `http://192.168.1.120:8085`).
