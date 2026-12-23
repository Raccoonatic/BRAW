<!-- ********************************************************************** -->
<!--                                                                        -->
<!--                                                 ▒▓              ▓▒     -->
<!-- VIBE.md                                        ▒▒ ▓▓▓        ▓▓▓ ▒▒    -->
<!--                                                ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒    -->
<!-- By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█     -->
<!--                                                 ███████░░░░███████     -->
<!-- Created: 2026/12/23 18:41:48 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░    -->
<!-- Updated: 2026/12/23 18:42:48 by Mapache            ▒ ░██  ██░ ▒        -->
<!--                                                       ██████           -->
<!--                                                                        -->
<!-- ********************************************************************** -->

# 🌌 BRAW — Visual & Aesthetic Design System (`VIBE.md`)

**Project:** BRAW — Beginner-friendly Raspberry Pi Ad-blocking Workbench
**Theme Name:** **Abyssal Bioluminescence**
**Purpose:** Single source of truth for BRAW's visual direction, color tokens, frosted-glass styling, interactive background effects, responsive feedback patterns, and brand asset usage.

---

## 1. Core Aesthetic Philosophy

BRAW should feel **slick, calm, mystic, and space-oceanic**—like looking down into calm midnight water lit softly from beneath by bioluminescent plankton, or glancing at a quiet orbital instrument panel.

Four guiding principles shape every visual decision:

1. **Calm Over Clutter:** Generous spacing, dark translucent cards, and a clean top navigation bar keep the interface welcoming for a first-time Raspberry Pi user rather than intimidating like a dense server console.
2. **Dark-Mode First & High Contrast:** Every surface is anchored in deep midnight blue—never harsh pure `#000000` flat slabs or blinding neon walls of text—so logs, IP addresses, and troubleshooting instructions stay effortlessly readable.
3. **Personal Signature Palette:** The visual identity blends two personal accents—**Mapache Mint-Teal (`#09e0a3`)** and **Electric Deep Blue (`#1d6bff` / `#38b6ff`)**—harmonized with cosmic neon semantic alerts for status feedback.
4. **Offline-First & Pi-Friendly:** All fonts, icons, CSS, and scripts are bundled locally inside the repository (no external CDN dependencies that fail when DNS is mid-setup). Every visual animation runs strictly on the viewer's browser so the Raspberry Pi's CPU stays cool.

---

## 2. Calibrated Color Palette & CSS Tokens

Raw neon colors placed directly beside each other can cause eye strain—and `#09e0a3` (mint-teal) sits very close to raw `#00ff6a` (neon green) on the color wheel. The calibrated palette below keeps the exact saturated energy you chose while keeping **Brand Accents** unmistakably distinct from **System Status Alerts** and maintaining WCAG readability on dark glass.

### 2.1 Color Reference Table

| Role | Token | Value | Where It Is Used |
| :--- | :--- | :--- | :--- |
| **Deep Space Backdrop (Top)** | `--bg-abyss-top` | `#050814` | Upper base gradient of the viewport behind all panels. |
| **Deep Space Backdrop (Bottom)** | `--bg-abyss-bottom` | `#081124` | Lower base gradient, adding subtle oceanic depth. |
| **Frosted Glass Card** | `--surface-glass` | `rgba(11, 19, 38, 0.68)` | Standard dashboard cards, metric widgets, and FAQ panels. |
| **Elevated Glass / Modal** | `--surface-modal` | `rgba(8, 15, 32, 0.84)` | Pop-ups, confirmation dialogs, and blocking action overlays. |
| **Subtle Glass Border** | `--border-glass` | `rgba(142, 162, 198, 0.16)` | Default `1px` crisp edge separating glass cards from the backdrop. |
| **Primary Brand Accent** | `--accent-mint` | `#09e0a3` | Primary action buttons, active highlights, orbital progress rings, and Pi vital indicators. |
| **Secondary Brand Accent** | `--accent-blue` | `#1d6bff` | Brother's electric deep blue—active nav states, focus rings, total-query graphs, and mouse trail core. |
| **Bioluminescent Glow** | `--accent-cyan` | `#38b6ff` | Dinoflagellate spark bloom, hover borders, and electric-blue highlights. |
| **Success / Working** | `--status-success` | `#00e676` | *(Calibrated from `#00ff6a`)* Healthy services, passed diagnostics, active blocking pill. |
| **Warning / Needs Attention** | `--status-warning` | `#ff8c1a` | *(Calibrated from `#ff8000`)* Update available alerts, IPv6 notices, elevated CPU temperature, manual router steps. |
| **Error / Blocked / Danger** | `--status-danger` | `#ff1a8c` | *(Calibrated from `#ff008c`)* Cosmic neon magenta for errors, failed checks, destructive confirmations, and "Ads Blocked" chart series. |
| **Unsupported / Info** | `--status-muted-violet` | `#9d7dff` | Graceful "Unsupported router / manual mode" badges without looking like a crash. |
| **Primary Text** | `--text-primary` | `#eaf2ff` | Headings, body copy, metric numbers (softer than harsh `#ffffff`). |
| **Secondary / Muted Text** | `--text-muted` | `#8ea2c6` | Timestamps, helper captions, table headers, and inactive nav labels. |

### 2.2 Golden Rule for Neon Accents

> **Never set full paragraphs or large card backgrounds in saturated neon.**
> Use neon strictly for **1px borders, glowing status dots, icons, chart lines, interactive focus states, and soft tinted pill badges** (e.g., a `1px solid #ff1a8c` border over `rgba(255, 26, 140, 0.12)`).

### 2.3 Ready-to-Use CSS Variables (`src/braw/web/static/css/tokens.css`)

```css
:root {
  /* Space-Ocean Base */
  --bg-abyss-top: #050814;
  --bg-abyss-bottom: #081124;

  /* Frosted Glass Surfaces */
  --surface-glass: rgba(11, 19, 38, 0.68);
  --surface-glass-hover: rgba(16, 28, 54, 0.78);
  --surface-modal: rgba(8, 15, 32, 0.84);
  --border-glass: rgba(142, 162, 198, 0.16);
  --border-glow-blue: rgba(56, 182, 255, 0.42);
  --border-glow-mint: rgba(9, 224, 163, 0.45);

  /* Personal Brand Accents */
  --accent-mint: #09e0a3;
  --accent-blue: #1d6bff;
  --accent-cyan: #38b6ff;

  /* Semantic Statuses */
  --status-success: #00e676;
  --status-warning: #ff8c1a;
  --status-danger: #ff1a8c;
  --status-unsupported: #9d7dff;

  /* Tinted Badge Fills */
  --tint-success: rgba(0, 230, 118, 0.12);
  --tint-warning: rgba(255, 140, 26, 0.14);
  --tint-danger: rgba(255, 26, 140, 0.14);
  --tint-unsupported: rgba(157, 125, 255, 0.14);

  /* Typography */
  --text-primary: #eaf2ff;
  --text-muted: #8ea2c6;

  /* Blur & Radius */
  --blur-card: 14px;
  --blur-nav: 16px;
  --blur-overlay: 22px;
  --radius-card: 16px;
  --radius-pill: 999px;
}
```

---

## 3. Brand Assets & Logo Usage Rules

All original brand artwork lives in `.assets/` at the repository root. For security, Flask **never** serves files directly from `.assets/`; BRAW's provisioning script copies only the three web-safe assets (`main.png`, `silhouette.png`, `bw.png`) into `src/braw/web/static/img/`.

> **Format Requirement:** All three web logo files must be **transparent-background `.png`** files with exact lowercase filenames (Linux filesystems are case-sensitive). Solid-black `.jpg` files will display visible black boxes over the gradient backdrop and frosted glass.

| Asset File | Visual Character | Approved Use Cases | Styling Notes |
| :--- | :--- | :--- | :--- |
| **`main.png`** | Full-color geometric raccoon/fox emblem in deep teal, electric cyan-blue, crisp white, and silver crest. | • Top-left navigation bar brand mark (`32–36px`)<br>• `"Hi, <USERNAME>"` login card header (`72–88px`)<br>• Initial Welcome / Setup header | Add a soft ambient drop-shadow (`drop-shadow(0 0 12px rgba(9, 224, 163, 0.25))`) on hero placements so it floats gently off the dark glass. |
| **`silhouette.png`** | Minimal solid mint-teal (`#09e0a3`) emblem outline. | • Browser tab **favicon** (`16×16` / `32×32`)<br>• Centerpiece inside **blocking loading/progress animations** | Inside loading overlays, gently pulse opacity (`0.75 ↔ 1.0`) centered inside a smooth rotating `#1d6bff → #09e0a3` orbital ring. |
| **`bw.png`** | High-contrast monochrome emblem. | • Background watermark behind login & empty states (`3%–5%` opacity)<br>• Error pages, failed diagnostic cards & offline/rebooting overlays (`15%–20%` opacity) | Never compete with readable text. On error states, pair the muted `bw.png` emblem with a sharp `2px` neon magenta (`#ff1a8c`) accent bar. |
| **`banner.jpeg`** | Wide project header graphic. | • Repository `README.md` header only | Not deployed to `src/braw/web/static/img/`. |

---

## 4. Frosted Glass, Depth & Elevation Layers

To achieve the mystic, space-y frosted glass aesthetic without muddying legibility, the interface uses a strict five-layer vertical stack:

| Z-Layer | Element | Visual Treatment |
| :--- | :--- | :--- |
| **Layer 0 (Base)** | Viewport Backdrop | Smooth vertical-radial midnight gradient (`#050814` → `#081124`) with subtle distant nebula glow (`rgba(29, 107, 255, 0.08)` top-left, `rgba(9, 224, 163, 0.05)` bottom-right). |
| **Layer 1 (Ambient FX)** | Bioluminescent `<canvas>` | Full-screen fixed canvas (`pointer-events: none`) rendering the dark oil-slick trail and neon-blue sparkles behind all UI cards. |
| **Layer 2 (Watermark)** | `bw.png` Ambient Mark | Centered low-opacity (`3%–5%`) static watermark on sparse pages (Login, Empty Logs, First-Boot Wait). |
| **Layer 3 (Content)** | Glass Cards & Navbar | `background: var(--surface-glass)`, `backdrop-filter: blur(14px)` (cards) / `blur(16px)` (sticky top nav), `1px solid var(--border-glass)`, `border-radius: 16px`, subtle hover glow (`--border-glow-blue`). |
| **Layer 4 (Overlays)** | Modals, Toasts & Action Locks | Full-viewport dimming scrim (`rgba(5, 8, 20, 0.58)`) + deep `backdrop-filter: blur(22px)` so background controls are visibly frozen and focus locks completely onto the active message or progress tracker. |

---

## 5. Interactive Background: Bioluminescent Oil-Slick Canvas

The signature tactile detail of BRAW is an interactive browser-side HTML5 `<canvas>` simulating movement through dark, viscous oil filled with glowing marine **dinoflagellates**:

- **Motion Physics ("Oil Viscosity"):** Mouse movement leaves a smooth, slightly dragging ribbon trail with gentle inertia—not jittery rigid dots. Stopping the mouse lets the disturbance settle slowly back into calm dark water.
- **Bioluminescence Color Behavior:**
  - Primary disturbance bloom: deep electric blue (`#1d6bff`) transitioning outward into luminous cyan (`#38b6ff`).
  - Micro-sparks (dinoflagellates): tiny glowing particles spawned along cursor velocity vectors—mostly `#38b6ff` with ~15% rare `#09e0a3` mint-teal glints—drifting lazily before fading smoothly to zero alpha.
  - Faster cursor movement produces brighter, denser sparks; slow movement creates a soft, hypnotic shimmer.
- **Performance & Accessibility Guardrails:**
  - Rendered strictly in the viewer's browser via `requestAnimationFrame` with a hard particle cap (e.g., max 90 active sparks) so laptops stay quiet and the Raspberry Pi does zero graphics work.
  - Automatically pauses when the browser tab is hidden (`document.visibilityState === 'hidden'`).
  - Automatically defaults to **Off** if the user's OS signals `prefers-reduced-motion: reduce`.
  - Controlled anytime via the persistent **Ambient FX: On / Off** switch in the top navigation bar (also reduces heavy `backdrop-filter` blurs when toggled off for older devices).

---

## 6. Layout Architecture & Key Screen Blueprints

### 6.1 Top Navigation Bar (Frosted Glass Strip)

A horizontal top bar keeps the workspace open and airy without sacrificing screen width to a permanent sidebar:

- **Left:** `main.png` (`34px`) + **BRAW** wordmark (clean bold geometric sans-serif).
- **Center (Primary Links):**
  - **Next Steps** *(during initial setup)* → automatically transforms into **Control Panel** *(once Pi-hole setup completes)*.
  - **Metrics**
  - **Notifications** *(displays a small neon badge dot when unread warnings/updates exist)*
  - **FAQ**
  - **Terminal 🔒** *(subtle lock glyph indicating 3-layer credential check)*
  - **Open Pi-hole Admin ↗** *(distinct subtle outline button opening Pi-hole's native UI in a new tab)*
- **Right (Quick Utilities):**
  - **Live Status Pill:** Compact glowing dot (`#00e676` Active / `#ff8c1a` Paused / `#ff1a8c` Offline).
  - **Ambient FX Toggle:** Minimal icon button toggling the bioluminescent canvas.
  - **User Menu:** Compact username chip + Logout button.

### 6.2 Core Screen Visual Notes

- **First-Boot "Setting Things Up" View:** Centered frosted card over subtle `bw.png` watermark; pulsing `silhouette.png` inside an orbital mint-to-blue ring, clean step checklist, and live auto-refreshing status line before seamlessly redirecting to login.
- **Login Screen:** Clean centered glass card featuring `main.png`, a friendly **`Hi, <USERNAME>`** heading, single password input with electric-blue focus glow, and a `#09e0a3` primary submit button.
- **Main Action / Control Panel:**
  - *Hero Row:* Large tactile **Ad-Blocking Status Toggle** (`Active` / `Disabled`) paired with quick **Timed Pause** pills (`5m`, `15m`, `30m`, `1h`) and quick **Restart DNS** / **Reboot Pi** buttons.
  - *Action Grid:* Clean glass cards for **Quick List Management** (Blocklists, Allowlist, Denylist with inline add/remove) and the **10 Most Recently Blocked Sites** feed (with one-click "Allow" action).
- **Metrics Dashboard (`Chart.js` Palette):**
  - *Total DNS Queries:* Electric Blue (`#1d6bff`) line with soft translucent cyan gradient fill.
  - *Ads Blocked Over Time / Block %:* Cosmic Neon Magenta (`#ff1a8c`) line/arc so blocked traffic pops immediately against total traffic.
  - *Raspberry Pi Vitals (CPU, RAM, Storage, Link Speed & Live Traffic):* Mint-Teal (`#09e0a3`) and Electric Cyan (`#38b6ff`) gauges.
  - *CPU Temperature Gauge:* Transitions dynamically from `#09e0a3` (<65°C) → `#ff8c1a` (65–75°C) → `#ff1a8c` (>75°C).
- **Embedded Terminal (`xterm.js` + Oh My Zsh):**
  - Before unlock: Frosted glass re-authentication gate displaying the Layer 2 credential prompt and the 10-minute idle timeout notice.
  - Active session: Deep obsidian terminal viewport (`#040712`, `92%` opacity) framed by a crisp `1px` electric-blue border and a visible countdown badge for idle auto-disconnect.

---

## 7. Responsive Feedback, Status Labels & Action Locking

Every user action must produce **immediate, unmistakable visual feedback**, and any operation that mutates the system must physically prevent conflicting clicks until complete.

### 7.1 Standard Status Pill System

| Label | Accent Color | Fill & Border |
| :--- | :--- | :--- |
| **Working** | `#00e676` | Soft emerald tint + glowing dot |
| **Needs attention** | `#ff8c1a` | Soft amber tint + pulsing dot |
| **Not configured** | `#8ea2c6` | Neutral slate glass pill |
| **Unsupported** | `#9d7dff` | Soft cosmic violet tint *(paired with manual-guide link)* |
| **Failed** | `#ff1a8c` | Soft neon magenta tint + quick link to Notifications |

### 7.2 Blocking Progress Overlays (Two-Layer Action Lock)

Triggered automatically during **Pi-hole installation**, **Gravity blocklist updates**, **DNS restarts**, **router configuration**, and **Pi reboots**:

1. **Visual Layer (Browser):** Deep `22px` blurred backdrop scrim disables all underlying clicks, displaying a centered modal with:
   - Spinning electric-blue → `#09e0a3` orbital ring around the pulsing `silhouette.png` emblem.
   - Plain-language headline (e.g., *"Updating Gravity Blocklists…"* or *"Rebooting Raspberry Pi — reconnecting automatically…"*).
   - Real-time progress bar or live step indicator streamed via HTMX polling.
2. **Enforced Layer (Server):** Python's server-side task lock ensures that even if a user opens a second tab or refreshes the browser mid-operation, the new page immediately detects the active lock and displays the same blocking progress overlay until the job clears.

### 7.3 Toast Notifications

Non-blocking floating glass pills anchored in the **bottom-right** corner for quick confirmations, update alerts, and non-fatal warnings—featuring a `3px` left accent bar in the matching semantic color (`#00e676`, `#ff8c1a`, or `#ff1a8c`) and a quick dismiss button.

---

## 8. Typography & Iconography

- **UI Sans-Serif Stack:** Clean geometric sans-serif (bundled local `Inter` or modern OS `system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif` fallback) for calm readability across cards, headings, and FAQ articles.
- **Technical Monospace Stack:** `JetBrains Mono` / `ui-monospace, SFMono-Regular, Menlo, Consolas, monospace` reserved exclusively for IP addresses, MAC addresses, domain names, timestamps, numeric metrics, log lines, and the `xterm.js` terminal—always using **`font-variant-numeric: tabular-nums`** so live counters and traffic speeds never jitter horizontally as digits change.
- **Iconography:** Minimal thin-stroke (`1.5px`–`1.75px`) inline SVGs (such as Lucide-style icons) bundled directly in templates so icons scale sharply and inherit neon accent colors effortlessly without external icon fonts.
