<!-- ********************************************************************** -->
<!--                                                                        -->
<!--                                                 ▒▓              ▓▒     -->
<!-- 17-what-is-unbound.md                          ▒▒ ▓▓▓        ▓▓▓ ▒▒    -->
<!--                                                ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒    -->
<!-- By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█     -->
<!--                                                 ███████░░░░███████     -->
<!-- Created: 2026/12/25 16:39:39 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░    -->
<!-- Updated: 2026/12/25 16:39:42 by Mapache            ▒ ░██  ██░ ▒        -->
<!--                                                       ██████           -->
<!--                                                                        -->
<!-- ********************************************************************** -->

# What Is Unbound?

<!-- tags: unbound, dns, recursive, privacy, dnssec, 5335 -->

**Unbound** is a lightweight, private **recursive DNS resolver** that runs directly on your Raspberry Pi alongside Pi-hole. BRAW installs and configures it automatically by default.

## Why Use Unbound Instead of Google or Cloudflare?

When you visit a website that is **not** blocked by Pi-hole, Pi-hole still needs to look up that website's IP address:

- **With a public upstream DNS (like Google `8.8.8.8` or Cloudflare `1.1.1.1`):** Every website name your home visits is forwarded to one company's servers.
- **With Unbound (BRAW's default):** Pi-hole hands allowed queries locally to Unbound at `127.0.0.1#5335`. Unbound talks directly to the internet's authoritative root DNS servers itself, verifies cryptographic **DNSSEC** signatures to protect against spoofed answers, and caches the result locally on your Pi.

No third-party DNS provider receives a single combined log of your household's browsing history, and repeated lookups become nearly instantaneous from local cache.

## How to Verify Unbound From the Terminal

Open **Menu (`☰`) → Terminal** and test Unbound directly on port `5335`:

```bash
# 1. Confirm Unbound resolves a normal domain
dig @127.0.0.1 -p 5335 pi-hole.net +short

# 2. Verify DNSSEC rejects a deliberately broken signature (expect status: SERVFAIL)
dig fail01.dnssec.works @127.0.0.1 -p 5335 | grep status:

# 3. Verify DNSSEC validates a signed domain (expect status: NOERROR and the 'ad' flag)
dig +ad dnssec.works @127.0.0.1 -p 5335 | grep -E "status:|flags:"
```

*(Note: The very first lookup for a brand-new website can take a fraction of a second longer while Unbound walks the root DNS servers; subsequent visits are served straight from cache.)*
