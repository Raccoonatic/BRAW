<!-- ********************************************************************** -->
<!--                                                                        -->
<!--                                                 ▒▓              ▓▒     -->
<!-- 19-what-is-ssh.md                              ▒▒ ▓▓▓        ▓▓▓ ▒▒    -->
<!--                                                ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒    -->
<!-- By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█     -->
<!--                                                 ███████░░░░███████     -->
<!-- Created: 2026/12/25 16:41:02 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░    -->
<!-- Updated: 2026/12/25 16:41:06 by Mapache            ▒ ░██  ██░ ▒        -->
<!--                                                       ██████           -->
<!--                                                                        -->
<!-- ********************************************************************** -->

# What Is SSH?

<!-- tags: ssh, terminal, remote, security, shell, port 22 -->

**SSH** (short for **Secure Shell**) is an encrypted remote-control channel that lets you open a command-line terminal on your Raspberry Pi from another computer on your home network—without ever plugging a keyboard or monitor into the Pi.

## Why SSH Is Safe and Useful

- **Encrypted End-to-End:** Everything you type (including passwords) and everything the Raspberry Pi prints back is scrambled over the network so nobody else on Wi-Fi can read it.
- **Headless Administration:** Because your Raspberry Pi sits quietly near your router, SSH lets you run updates, inspect logs, or run `braw` commands right from your laptop.

## How BRAW Uses SSH Safely

BRAW's built-in **Menu (`☰`) → Terminal** connects strictly to `127.0.0.1:22` (the Pi's own local SSH server) using **3 layers of protection**:

1. **Layer 1:** Sign in to the BRAW web dashboard.
2. **Layer 2:** Re-enter your Linux username and password to unlock the terminal session (logins as `root` or the `braw` service user are blocked).
3. **Layer 3:** Running administrative commands with `sudo` prompts for your password again, and idle terminal sessions automatically disconnect after **10 minutes**.

*Ready to connect from your own computer? See [How to Connect to Your Pi via SSH](/faq/20-connecting-with-ssh).*
