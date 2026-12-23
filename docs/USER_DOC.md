<!-- ********************************************************************** -->
<!--                                                                        -->
<!--                                                 ▒▓              ▓▒     -->
<!-- USER_DOC.md                                    ▒▒ ▓▓▓        ▓▓▓ ▒▒    -->
<!--                                                ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒    -->
<!-- By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█     -->
<!--                                                 ███████░░░░███████     -->
<!-- Created: 2026/12/23 18:40:02 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░    -->
<!-- Updated: 2026/12/23 18:40:12 by Mapache            ▒ ░██  ██░ ▒        -->
<!--                                                       ██████           -->
<!--                                                                        -->
<!-- ********************************************************************** -->

# 📖 BRAW — User & Administrator Guide

**Project:** BRAW — Beginner-friendly Raspberry Pi Ad-blocking Workbench
**Audience:** Everyday home users and local administrators managing a Raspberry Pi running BRAW and Pi-hole.

Welcome to **BRAW**! This guide explains—in plain language—what is running on your Raspberry Pi, how to access and control everything from your web browser, how your login credentials work, how to start or stop the system safely, and how to confirm everything is healthy.

---

## 1. What Services Are Running on Your Raspberry Pi?

Your Raspberry Pi runs as a **headless** device (it sits quietly near your router with no monitor, keyboard, or mouse needed). Behind the scenes, a small stack of coordinated services works together to keep your home network ad-filtered and easy to manage:

| Service | Plain-Language Role | Where You See It |
| :--- | :--- | :--- |
| **BRAW Web Dashboard** (`braw.service`) | Your central control panel for setup, everyday ad-blocking controls, Raspberry Pi health metrics, router guidance, notifications, and diagnostics. Runs automatically every time the Pi turns on. | `http://braw.local:8085` |
| **Pi-hole DNS Engine** (`pihole-FTL`) | Acts as your home network's "phonebook filter." Whenever a phone, laptop, or TV looks up a website address (**DNS** — *Domain Name System*), Pi-hole checks its blocklists and quietly blocks known ad and tracking domains before they load. | Port `53` *(automatic in background)* |
| **Pi-hole Native Admin UI** | Pi-hole's official, advanced administration dashboard for deep query logs, fine-grained group rules, and advanced DNS settings. | **Open Pi-hole Admin ↗** in BRAW's top menu (`http://braw.local/admin`) |
| **Local Discovery (`avahi-daemon` / mDNS)** | Lets your computers and phones find the Raspberry Pi by name (`braw.local`) instead of having to memorize a numeric IP address like `192.168.1.45`. | Enables `http://braw.local:8085` |
| **Secure Shell (`ssh` + Oh My Zsh)** | Allows you to run advanced Linux commands on the Raspberry Pi from your browser—without plugging in a keyboard or screen—protected by three layers of password checks. | **Terminal** tab in BRAW's top menu |

> **What Pi-hole Can and Cannot Block:** Pi-hole blocks ads and trackers across every device on your Wi-Fi without installing browser extensions. However, it cannot block ads served from the exact same internet address as the video or website you are watching, and some apps or browsers use **DoH** (*DNS over HTTPS* — encrypted DNS that bypasses your router). Pi-hole is also not a firewall or antivirus.

---

## 2. First-Time Access & Navigating the Web App

### Opening BRAW After Plugging In the Pi

1. Insert the prepared microSD card into the Raspberry Pi, plug in **Ethernet** *(recommended)*, and connect the **15 W USB-C power supply**.
2. Wait **3 to 5 minutes**, then open a web browser on any computer or phone connected to the same home Wi-Fi and visit:

   ```text
   http://braw.local:8085
   ```

3. **During initial provisioning (up to 15 minutes total):** You will see a live **"Setting Things Up"** screen showing background installation progress. Once finished, the page automatically transitions to your **`Hi, <USERNAME>`** login screen.
4. **If `http://braw.local:8085` is still unreachable after 15 minutes:**
   - Make sure your computer is not connected to a VPN or Guest Wi-Fi network (both block `.local` addresses).
   - **Option A (Router List):** Open your home router's app or admin page, look for the device named `braw` in the connected devices list, note its IP address (for example, `192.168.1.45`), and visit `http://192.168.1.45:8085`.
   - **Option B (HDMI Screen):** Plug the included **4K Micro HDMI cable** into any TV or monitor to read the Pi's exact IP address printed on screen.

### Understanding the Top Navigation Bar

BRAW's main landing page adapts automatically to where you are in the journey:

- **Next Steps → Main Action / Control Panel:**
  - *During setup:* Opens on **Next Steps**, guiding you through reviewing your Pi's compatibility, choosing an upstream DNS provider (Cloudflare `1.1.1.1`, Google `8.8.8.8`, or Quad9 `9.9.9.9`), installing Pi-hole, and following tailored steps for your home router.
  - *After setup completes:* Automatically becomes your **Control Panel**, giving you one-click access to:
    - **Enable / Disable Blocking** and **Timed Pause** *(handy if a website temporarily breaks and you want to pause blocking for 5 minutes)*.
    - **Blocklists, Allowlists & Denylists** *(any change automatically runs **Gravity**—Pi-hole's list updater—so changes take effect right away)*.
    - **10 Most Recently Blocked Sites** *(quickly spot and allow a site if something was blocked by mistake)*.
    - **Restart DNS** and **Reboot Raspberry Pi**.
- **Metrics:** Real-time graphs of ads blocked over time, total block percentage, Raspberry Pi CPU/RAM/storage/temperature, and network link speed plus live traffic.
- **Notifications:** Persistent timeline of setup progress, warnings, errors (with plain-English likely causes and next steps), and optional notices when newer software versions are available.
- **FAQ:** Searchable beginner guides explaining common Pi-hole tweaks, router terms, IPv6/DoH quirks, and troubleshooting steps.
- **Terminal 🔒:** Opens the password-protected browser terminal (see Section 3).
- **Open Pi-hole Admin ↗:** Opens Pi-hole's official admin page in a **new browser tab**. Everything you toggle in BRAW's Control Panel stays 100% in sync with Pi-hole's native UI.
- **Ambient FX Toggle (top right):** Turns the glowing bioluminescent background effect and frosted blurs on or off at any time (useful on older laptops, phones, or if you prefer a still background).

> **Blocking Progress Overlays:** Whenever BRAW is installing Pi-hole, updating Gravity blocklists, restarting DNS, or rebooting the Pi, a frosted blur overlay appears over the screen. This keeps you informed *and* locks other buttons so accidental clicks cannot interrupt an important system change.

---

## 3. Accessing the Administration Terminal

If you ever need to run Linux commands directly on the Raspberry Pi—for troubleshooting, inspecting files, or installing extra software—you do **not** need to plug in a monitor or keyboard.

1. Log into BRAW at `http://braw.local:8085` **(Security Layer 1)**.
2. Click **Terminal 🔒** in the top navigation bar.
3. Re-enter your Raspberry Pi **username and password** when prompted to unlock the terminal session **(Security Layer 2)**.
4. Once connected, you will land inside a full interactive **Oh My Zsh** shell running right in your browser.
5. Any administrative command starting with `sudo` will ask for your password again before making system changes **(Security Layer 3)**.

**Safety & Timeout Rules:**
- For your protection, the web terminal **automatically disconnects after 10 minutes of inactivity**.
- Never type commands from untrusted websites into `sudo`. If you just want to restart DNS, pause ad-blocking, or check system health, use the safe buttons in the Control Panel and Diagnostics pages instead.

---

## 4. Locating and Managing Credentials

BRAW is designed around **one unified set of credentials** created when you run `./scripts/prepare-sd.sh` on your Linux computer before inserting the microSD card.

### What Your Single Account Covers

| System Area | Username | Password | Notes |
| :--- | :--- | :--- | :--- |
| **BRAW Web Dashboard** | Your chosen username | Your chosen password | Greets you with `Hi, <USERNAME>` on the login card. |
| **Pi-hole Native Admin (`/admin`)** | *(Password only)* | Automatically synced to your BRAW password | Pi-hole's native login does not use a username. |
| **Raspberry Pi Linux Account & SSH** | Your chosen username | Your chosen password | Used for the browser Terminal (Layer 2) and standard SSH. |
| **Administrator (`sudo`) Commands** | *(Current user)* | Your chosen password | Passwordless `sudo` is intentionally disabled so every `sudo` command requires confirmation (Layer 3). |
| **Email Address** | Your chosen email | — | Stored in your BRAW profile for future post-MVP alert notifications. |

### Where Credentials Live & How They Are Protected

- **Never stored in plain text on the SD card:** During preparation, your password is **hashed** (scrambled into a one-way cryptographic fingerprint) before anything is written to the microSD card's boot partition, and temporary setup files are cleaned up after first boot.
- **On the Raspberry Pi:**
  - BRAW profile settings (username & email): `/etc/pihole-deployer/config.json`
  - BRAW login hash (restricted permissions): `/etc/pihole-deployer/auth.json`
  - Pi-hole admin hash: `/etc/pihole/pihole.toml`
  - Linux account password hash: `/etc/shadow` *(standard Linux security file)*
- **Logs & Diagnostic Exports:** BRAW automatically scrubs passwords and authentication tokens before writing to logs or generating downloadable diagnostic reports, so reports are safe to share when asking for help.

### Changing Your Password

If you ever need to update your password via the **Terminal**:
- **Change Linux / SSH / `sudo` password:** Run `passwd` and follow the prompts.
- **Change Pi-hole native admin password:** Run `sudo pihole setpassword`.
- **Change BRAW dashboard password:** Use the Account/Settings section in BRAW *(or update via the BRAW CLI once implemented)* to keep everything aligned.

---

## 5. Starting, Stopping, and Rebooting Safely

> **Important microSD Safety Rule:** Never unplug the Raspberry Pi's USB-C power cable just to turn it off or restart it! Pulling power abruptly while files are being written can corrupt the microSD card. Always reboot or shut down cleanly first.

### Using the BRAW Web Dashboard *(Recommended)*

- **Restart DNS Only:** Click **Restart DNS** on the Control Panel if websites temporarily fail to load after a settings change. Takes only a few seconds and does not turn off the Pi.
- **Reboot the Raspberry Pi:** Click **Reboot Pi** on the Control Panel. A frosted overlay (*"Rebooting Raspberry Pi — reconnecting automatically…"*) will appear and automatically reload the dashboard once the Pi comes back online (usually 45–60 seconds).
- **Pause Ad-Blocking (Without Stopping Services):** Use **Disable Blocking** or **Timed Pause** on the Control Panel rather than shutting down the Pi—otherwise your home internet will lose its DNS server until the Pi turns back on.

### Using the Terminal (Administrator Commands)

| Action | Command |
| :--- | :--- |
| **Start the BRAW dashboard** | `sudo systemctl start braw.service` |
| **Stop the BRAW dashboard** *(Pi-hole keeps blocking ads)* | `sudo systemctl stop braw.service` |
| **Restart the BRAW dashboard** | `sudo systemctl restart braw.service` |
| **Restart Pi-hole's DNS engine** | `sudo systemctl restart pihole-FTL.service` |
| **Safely reboot the Raspberry Pi** | `sudo reboot` |
| **Safely power off before unplugging** | `sudo shutdown -h now` *(wait 20 seconds until the green activity LED stops blinking before unplugging USB-C)* |

---

## 6. Checking That Everything Is Running Correctly

BRAW separates **"Pi-hole is installed on the Pi"** from **"your whole home network is actually using Pi-hole."** Both matter!

### Method 1: Quick Check in the BRAW Web Dashboard

1. **Check Status Labels (Control Panel / Overview):** Every core component displays one of five clear states:
   - 🟢 **Working** — Running normally and verified.
   - 🟠 **Needs attention** — Working partially, or an update / manual router step is pending.
   - ⚪ **Not configured** — Setup step has not been run yet.
   - 🟣 **Unsupported** — Hardware or router model does not support automatic management (manual steps provided instead).
   - 🔴 **Failed** — Service stopped or verification failed; click **Notifications** for the exact cause and fix.
2. **Check the Router Section:** Confirm both independent router checks are complete:
   - **DHCP Reservation:** Your router always gives the Raspberry Pi the same local IP address.
   - **Router DNS Distribution:** Your router tells phones, laptops, and TVs on your Wi-Fi to send DNS lookups to the Pi's IP address. *(If your router also hands out an **IPv6** DNS server from your ISP, devices may silently bypass Pi-hole—BRAW's diagnostics will warn you if this is detected.)*
3. **Check Live Metrics:**
   - Confirm **Queries Blocked** and the **10 Most Recently Blocked Sites** list are actively updating as you browse the web on another device.
   - Glance at **CPU Temperature** (normal passive-heatsink operation on a Pi 4 is roughly **45°C–70°C**; if it approaches **80°C**, make sure the Pi's black enclosure has airflow and isn't sitting on top of a hot router).
4. **Run One-Click Diagnostics:** Click **Run Diagnostic Check** in BRAW to test internet connectivity, gateway reachability, port `53`, Pi-hole DNS resolution, blocking behavior, and IPv6 status. If anything is wrong, click **Download / Copy Report** to get a clean, password-free troubleshooting summary you can share for support.

### Method 2: Quick Check From the Terminal

If the web dashboard itself won't load, you can verify core services directly via SSH or a plugged-in keyboard/monitor:

```bash
# 1. Confirm BRAW dashboard is active (look for "active (running)")
sudo systemctl status braw.service

# 2. Confirm Pi-hole DNS filtering is enabled and listening
pihole status

# 3. Verify normal websites resolve cleanly through Pi-hole
dig @127.0.0.1 example.com +short

# 4. Verify a known ad domain is blocked (returns 0.0.0.0 when blocked)
dig @127.0.0.1 doubleclick.net +short

# 5. Check Raspberry Pi CPU temperature
vcgencmd measure_temp
```

---

## 7. Quick Troubleshooting Cheat Sheet

| Symptom | Most Likely Cause | What to Do |
| :--- | :--- | :--- |
| **`http://braw.local:8085` won't open** | Pi is still finishing first boot, or device/VPN blocks `.local` names. | Wait up to 15 minutes on first boot; disable VPN; try `http://<PI_IP_ADDRESS>:8085` using the IP from your router or HDMI screen. |
| **Pi-hole is "Working," but I still see ads everywhere** | Router DNS isn't pointing to the Pi yet, router is handing out ISP IPv6 DNS, or browser uses DoH. | Open BRAW's **Router** tab and **Diagnostics** to verify router DNS & IPv6; check the in-app **FAQ** for disabling browser Private DNS / DoH if desired. |
| **A legitimate website or app stopped loading** | One of its required domains was caught by a blocklist. | Open BRAW's **Control Panel**, check **10 Most Recently Blocked Sites**, click to allow the domain (or use **Timed Pause** for 5 minutes to confirm). |
| **Web terminal closed on its own** | 10-minute security idle timeout triggered. | Simply click **Terminal 🔒** again and re-enter your credentials to start a fresh session. |
| **Pi feels sluggish or Dashboard shows an error** | High temperature, full logs, or paused service. | Run **Diagnostics**, inspect the **Notifications** log for suggested next steps, or use **Restart DNS** / **Reboot Pi**. |
