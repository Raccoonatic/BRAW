/* ************************************************************************** */
/*                                                                            */
/*                                                   ▒▓              ▓▒       */
/*   nav-disc.js                                    ▒▒ ▓▓▓        ▓▓▓ ▒▒      */
/*                                                  ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒      */
/*   By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█       */
/*                                                   ███████░░░░███████       */
/*   Created: 2026/12/24 01:33:10 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░      */
/*   Updated: 2026/12/25 16:06:40 by Mapache            ▒ ░██  ██░ ▒          */
/*                                                         ██████             */
/*                                                                            */
/* ************************************************************************** */

/* BRAW — Persistent-shell cross-fade navigation, circular nav disc & menu drawer */
(() => {
  // 1. Track persistent shell assets & per-page cleanup callbacks.
  const cleanupCallbacks = [];
  const loadedStyles = new Set(
    Array.from(document.querySelectorAll('head link[rel="stylesheet"]'))
      .map((el) => el.getAttribute("href"))
      .filter(Boolean),
  );
  const loadedVendorScripts = new Set(
    Array.from(document.querySelectorAll("script[src]"))
      .map((el) => el.getAttribute("src"))
      .filter((src) => src && src.includes("/static/vendor/")),
  );
  const SHELL_SCRIPTS = new Set([
    "/static/js/fluid-sim.js",
    "/static/js/bioluminescence.js",
    "/static/js/nav-disc.js",
    "/static/js/braw-ui.js",
  ]);

  let activeNavId = 0;

  function onCleanup(fn) {
    if (typeof fn === "function") cleanupCallbacks.push(fn);
  }

  function runCleanups() {
    while (cleanupCallbacks.length > 0) {
      const fn = cleanupCallbacks.pop();
      try {
        fn();
      } catch (_) {
        // Ignore cleanup errors from detached views.
      }
    }
  }

  function sleep(ms) {
    return new Promise((resolve) => window.setTimeout(resolve, ms));
  }

  function loadStylesheet(href) {
    if (!href || loadedStyles.has(href)) return Promise.resolve();
    loadedStyles.add(href);
    return new Promise((resolve) => {
      const link = document.createElement("link");
      link.rel = "stylesheet";
      link.href = href;
      link.onload = () => resolve();
      link.onerror = () => resolve();
      document.head.appendChild(link);
    });
  }

  function loadScript(src, { isVendor = false } = {}) {
    if (!src) return Promise.resolve();
    if (isVendor && loadedVendorScripts.has(src)) return Promise.resolve();
    if (isVendor) loadedVendorScripts.add(src);

    return new Promise((resolve) => {
      const script = document.createElement("script");
      script.src = src;
      script.async = false;
      script.dataset.pjaxDynamic = "true";
      script.onload = () => resolve();
      script.onerror = () => resolve();
      document.body.appendChild(script);
    });
  }

  // Reveal initial page smoothly.
  window.requestAnimationFrame(() => document.body.classList.add("page-ready"));
  window.addEventListener("pageshow", () => {
    document.body.classList.remove("page-leaving");
    document.body.classList.add("page-ready");
  });

  // 2. Endless Circular Navigation Disc
  const mount = document.getElementById("braw-disc-mount");
  const menuOverlay = document.getElementById("braw-menu-overlay");
  const items = mount ? Array.from(mount.querySelectorAll(".disc-item")) : [];
  const total = items.length;
  let currentIndex = mount ? Number(mount.dataset.initialIndex || "0") : 0;
  let wheelLock = false;
  let touchStartX = null;

  function renderSlots() {
    items.forEach((el, idx) => {
      let diff = ((idx - currentIndex) % total + total) % total;
      if (diff > total / 2) diff -= total;
      const slot = Math.abs(diff) >= 2 ? 2 : diff;
      el.dataset.slot = String(slot);
      el.setAttribute("aria-current", slot === 0 ? "page" : "false");
    });
  }

  function spin(delta) {
    if (!total) return;
    currentIndex = ((currentIndex + delta) % total + total) % total;
    renderSlots();
  }

  function openMenu() {
    if (!menuOverlay) return;
    menuOverlay.classList.add("open");
    menuOverlay.setAttribute("aria-hidden", "false");
  }

  function closeMenu() {
    if (!menuOverlay) return;
    menuOverlay.classList.remove("open");
    menuOverlay.setAttribute("aria-hidden", "true");
  }

  function syncShellChrome(doc) {
    // Sync primary tab label ("Panel" vs "Next Steps"), Notice unread dot, and active slot.
    const nextMount = doc.getElementById("braw-disc-mount");
    if (nextMount && mount) {
      const nextPrimary = doc.getElementById("nav-primary-tab");
      const currPrimary = document.getElementById("nav-primary-tab");
      if (nextPrimary && currPrimary) {
        currPrimary.textContent = nextPrimary.textContent.trim();
        currPrimary.classList.remove("tab-promoted");
      }

      const nextNotice = nextMount.querySelector('a[href="/notifications"]');
      const currNotice = mount.querySelector('a[href="/notifications"]');
      if (nextNotice && currNotice) {
        currNotice.innerHTML = nextNotice.innerHTML;
      }

      const nextIndex = Number(nextMount.dataset.initialIndex);
      if (!Number.isNaN(nextIndex) && nextIndex !== currentIndex) {
        currentIndex = nextIndex;
        renderSlots();
      }
    }

    // Sync Pi-hole Status pill inside the persistent menu drawer.
    const nextStatusRow = doc.querySelector("#braw-menu-overlay .menu-status-row");
    const currStatusRow = document.querySelector("#braw-menu-overlay .menu-status-row");
    if (nextStatusRow && currStatusRow) {
      currStatusRow.innerHTML = nextStatusRow.innerHTML;
    }

    // Forward any newly flashed toasts from the server response.
    const nextToasts = doc.querySelectorAll("#braw-toasts .toast");
    if (nextToasts.length > 0 && window.BrawUI && typeof window.BrawUI.showToast === "function") {
      nextToasts.forEach((toastEl) => {
        const levelMatch = Array.from(toastEl.classList).find((c) => c.startsWith("toast-"));
        const level = levelMatch ? levelMatch.replace("toast-", "") : "info";
        window.BrawUI.showToast(toastEl.textContent || "", level, 2000);
      });
    }
  }

  async function navigate(url, { pushState = true, force = false } = {}) {
    if (!url) return;
    const target = new URL(url, window.location.origin);
    if (target.origin !== window.location.origin) {
      window.location.href = url;
      return;
    }

    const targetKey = target.pathname + target.search;
    const currentKey = window.location.pathname + window.location.search;
    if (!force && targetKey === currentKey) return;

    // Fallback to full load on pages outside the persistent shell (e.g., Login).
    if (!mount || target.pathname === "/login") {
      window.location.href = targetKey;
      return;
    }

    const navId = ++activeNavId;
    closeMenu();
    document.body.classList.remove("page-ready");
    document.body.classList.add("page-leaving");

    try {
      // Fade current content out while fetching the next page in parallel.
      const [response] = await Promise.all([
        fetch(targetKey, {
          credentials: "same-origin",
          headers: { "X-Requested-With": "braw-pjax" },
        }),
        sleep(170),
      ]);

      if (navId !== activeNavId) return;

      const contentType = response.headers.get("Content-Type") || "";
      if (!response.ok || !contentType.includes("text/html")) {
        window.location.href = targetKey;
        return;
      }

      const finalUrl = new URL(response.url, window.location.origin);
      const html = await response.text();
      if (navId !== activeNavId) return;

      const parsed = new DOMParser().parseFromString(html, "text/html");
      const nextMain = parsed.querySelector("main.braw-main");
      const currMain = document.querySelector("main.braw-main");

      // If server redirected us to login or a non-shell page, perform a clean full navigation.
      if (!nextMain || !currMain || !parsed.getElementById("braw-disc-mount")) {
        window.location.href = finalUrl.pathname + finalUrl.search;
        return;
      }

      // Ensure any page-specific stylesheets load BEFORE revealing new content (no FOUC).
      const nextStyleHrefs = Array.from(parsed.querySelectorAll('head link[rel="stylesheet"]'))
        .map((el) => el.getAttribute("href"))
        .filter(Boolean);
      await Promise.all(nextStyleHrefs.map((href) => loadStylesheet(href)));
      if (navId !== activeNavId) return;

      // Clean up timers/WebSockets/listeners from the page we are leaving.
      runCleanups();
      document.querySelectorAll('script[data-pjax-dynamic="true"]').forEach((s) => s.remove());

      // Swap main content, page modals, title, and shell indicators while invisible.
      currMain.innerHTML = nextMain.innerHTML;

      const nextModals = parsed.getElementById("braw-modals-root");
      const currModals = document.getElementById("braw-modals-root");
      if (nextModals && currModals) {
        currModals.innerHTML = nextModals.innerHTML;
      }

      document.title = parsed.title || document.title;
      syncShellChrome(parsed);

      if (pushState) {
        window.history.pushState({}, "", finalUrl.pathname + finalUrl.search);
      }

      window.scrollTo({ top: 0, behavior: "instant" });

      // Load vendor scripts once, then run page-specific scripts in exact DOM order.
      const nextScripts = Array.from(parsed.querySelectorAll("body script[src]"))
        .map((el) => el.getAttribute("src"))
        .filter((src) => src && !SHELL_SCRIPTS.has(src));

      for (const src of nextScripts) {
        if (navId !== activeNavId) return;
        await loadScript(src, { isVendor: src.includes("/static/vendor/") });
      }
      if (navId !== activeNavId) return;

      // Wait one paint frame so charts/cards settle before smoothly fading in.
      window.requestAnimationFrame(() => {
        window.requestAnimationFrame(() => {
          document.body.classList.remove("page-leaving");
          document.body.classList.add("page-ready");
        });
      });
    } catch (_) {
      window.location.href = targetKey;
    }
  }

  // Intercept ordinary internal links for smooth persistent-shell navigation.
  document.addEventListener("click", (event) => {
    const link = event.target.closest("a[href]");
    if (!link) return;
    if (link.closest("#braw-disc-mount")) return;
    if (link.target === "_blank" || link.hasAttribute("download")) return;
    if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;

    const href = link.getAttribute("href") || "";
    if (!href.startsWith("/") || href.includes("diagnostic-report.txt")) return;

    event.preventDefault();
    navigate(href);
  });

  // Support browser Back & Forward buttons smoothly.
  window.addEventListener("popstate", () => {
    navigate(window.location.pathname + window.location.search, { pushState: false, force: true });
  });

  if (mount) {
    items.forEach((el, idx) => {
      el.addEventListener("click", (event) => {
        const isMenu = el.dataset.kind === "menu";
        const href = el.getAttribute("href");

        if (isMenu) {
          event.preventDefault();
          currentIndex = idx;
          renderSlots();
          if (menuOverlay && menuOverlay.classList.contains("open")) {
            closeMenu();
          } else {
            openMenu();
          }
          return;
        }

        if (href) {
          event.preventDefault();
          closeMenu();
          if (idx !== currentIndex) {
            currentIndex = idx;
            renderSlots();
          }
          navigate(href);
        }
      });
    });

    const prevBtn = document.getElementById("disc-prev");
    const nextBtn = document.getElementById("disc-next");
    if (prevBtn) prevBtn.addEventListener("click", () => spin(-1));
    if (nextBtn) nextBtn.addEventListener("click", () => spin(1));

    mount.addEventListener(
      "wheel",
      (event) => {
        event.preventDefault();
        if (wheelLock) return;
        wheelLock = true;
        const delta = (Math.abs(event.deltaX) > Math.abs(event.deltaY) ? event.deltaX : event.deltaY) > 0 ? 1 : -1;
        spin(delta);
        window.setTimeout(() => { wheelLock = false; }, 170);
      },
      { passive: false },
    );

    mount.addEventListener("touchstart", (e) => {
      if (e.touches.length === 1) touchStartX = e.touches[0].clientX;
    }, { passive: true });

    mount.addEventListener("touchend", (e) => {
      if (touchStartX === null || e.changedTouches.length === 0) return;
      const dx = e.changedTouches[0].clientX - touchStartX;
      touchStartX = null;
      if (Math.abs(dx) > 28) spin(dx < 0 ? 1 : -1);
    }, { passive: true });

    if (menuOverlay) {
      menuOverlay.addEventListener("click", (event) => {
        if (event.target === menuOverlay) closeMenu();
      });
      const closeBtn = document.getElementById("braw-menu-close");
      if (closeBtn) closeBtn.addEventListener("click", closeMenu);
    }

    document.addEventListener("keydown", (event) => {
      if (event.key === "Escape") closeMenu();
    });

    renderSlots();
  }

  window.BrawShell = { navigate, onCleanup };
})();
