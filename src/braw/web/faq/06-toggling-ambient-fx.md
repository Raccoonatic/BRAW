<!-- ********************************************************************** -->
<!--                                                                        -->
<!--                                                 ▒▓              ▓▒     -->
<!-- 06-toggling-ambient-fx.md                      ▒▒ ▓▓▓        ▓▓▓ ▒▒    -->
<!--                                                ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒    -->
<!-- By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█     -->
<!--                                                 ███████░░░░███████     -->
<!-- Created: 2026/12/24 01:23:39 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░    -->
<!-- Updated: 2026/12/24 01:24:48 by Mapache            ▒ ░██  ██░ ▒        -->
<!--                                                       ██████           -->
<!--                                                                        -->
<!-- ********************************************************************** -->

# How to Toggle the Ambient Liquid FX From the Terminal

<!-- tags: fx, performance, terminal, bioluminescence, animations, accessibility -->

BRAW's bioluminescent water wake runs strictly inside your web browser (not on the Raspberry Pi), so it never slows down DNS ad-blocking. However, if you prefer a completely still backdrop—or are browsing from an older laptop or phone—you can toggle it off anytime from the **Terminal**.

## Toggle FX via BRAW's Terminal Command

Open **Terminal** from the navigation menu (or connect via SSH) and run:

- **Turn ambient FX off:**
  ```bash
  /opt/pihole-deployer/.venv/bin/braw fx off
  ```

- **Turn ambient FX back on:**
  ```bash
  /opt/pihole-deployer/.venv/bin/braw fx on
  ```
- **Check the current setting:**
  ```bash
  /opt/pihole-deployer/.venv/bin/braw fx status
  ```

After running the command, simply refresh your browser tab. Turning FX off removes only the interactive liquid and dinoflagellate particles—your dark ocean background and frosted cards stay identical.

## Automatic Accessibility Support

If your computer or phone has "Reduce Motion" enabled in its operating system accessibility settings, BRAW automatically keeps the liquid FX disabled by default.
