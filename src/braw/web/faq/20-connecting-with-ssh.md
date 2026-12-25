<!-- ********************************************************************** -->
<!--                                                                        -->
<!--                                                 ▒▓              ▓▒     -->
<!-- 20-connecting-with-ssh.md                      ▒▒ ▓▓▓        ▓▓▓ ▒▒    -->
<!--                                                ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒    -->
<!-- By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█     -->
<!--                                                 ███████░░░░███████     -->
<!-- Created: 2026/12/25 16:41:35 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░    -->
<!-- Updated: 2026/12/25 16:41:47 by Mapache            ▒ ░██  ██░ ▒        -->
<!--                                                       ██████           -->
<!--                                                                        -->
<!-- ********************************************************************** -->

# How to Connect to Your Pi via SSH

<!-- tags: ssh, connect, terminal, login, windows, macos, linux -->

You have two easy ways to open a command-line session on your Raspberry Pi: directly inside your browser via BRAW, or from your computer's own terminal app.

## Option 1: Right Inside BRAW (Easiest)

1. Open the top **Navigation Disc → Menu (`☰`) → Terminal**.
2. Enter your Linux username (`{{USERNAME}}`) and password to unlock the session.
3. You will drop straight into your **Oh My Zsh** shell with full copy (`Ctrl+C` when text is highlighted), paste (`Ctrl+V`), and drag-to-resize support.

## Option 2: From Linux, macOS, or Windows Terminal

Open your computer's **Terminal** (Linux/macOS) or **PowerShell / Windows Terminal** (Windows 10/11) and run:

```bash
ssh {{USERNAME}}@braw.local
```
If `.local` discovery does not resolve on your device, connect using the Raspberry Pi's IP address directly:

```bash
ssh {{USERNAME}}@{{PI_IP}}
```

## What to Expect the First Time

1. Host Authenticity Prompt: The very first time you connect, SSH asks "Are you sure you want to continue connecting (yes/no/[fingerprint])?" — type yes and press Enter.

2. Invisible Password Typing: When prompted for your password, nothing appears on screen (not even dots or stars). That is normal Linux security—type your password and press Enter.

3. Disconnecting: Type exit and press Enter when you are done.

*See also: [What Is SSH?](/faq/19-what-is-ssh) • [Raspberry Pi Static IP Setup](/faq/10-raspberry-pi-static-ip)*
