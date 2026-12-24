/* ************************************************************************** */
/*                                                                            */
/*                                                   ▒▓              ▓▒       */
/*   nav-disc.js                                    ▒▒ ▓▓▓        ▓▓▓ ▒▒      */
/*                                                  ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒      */
/*   By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█       */
/*                                                   ███████░░░░███████       */
/*   Created: 2026/12/24 01:33:10 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░      */
/*   Updated: 2026/12/24 01:33:54 by Mapache            ▒ ░██  ██░ ▒          */
/*                                                         ██████             */
/*                                                                            */
/* ************************************************************************** */

/* BRAW — Endless circular nav disc, centered hamburger drawer & page fade transitions */
(() => {
  // 1. Fade current page smoothly into view.
  window.requestAnimationFrame(() => document.body.classList.add("page-ready"));
  window.addEventListener("pageshow", () => {
    document.body.classList.remove("page-leaving");
    document.body.classList.add("page-ready");
  });

  function navigateWithFade(url) {
    if (!url || url === window.location.pathname) return;
    document.body.classList.add("page-leaving");
    window.setTimeout(() => {
      window.location.href = url;
    }, 200);
  }

  // Intercept ordinary internal links for smooth cross-page fading.
  document.addEventListener("click", (event) => {
    const link = event.target.closest("a[href]");
    if (!link) return;
    if (link.closest("#braw-disc-mount")) return; // handled by disc logic below
    if (link.target === "_blank" || link.hasAttribute("download")) return;
    if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;

    const href = link.getAttribute("href") || "";
    if (!href.startsWith("/") || href.includes("diagnostic-report.txt")) return;

    event.preventDefault();
    navigateWithFade(href);
  });

  // 2. Endless Circular Navigation Disc
  const mount = document.getElementById("braw-disc-mount");
  const menuOverlay = document.getElementById("braw-menu-overlay");
  if (!mount) return;

  const items = Array.from(mount.querySelectorAll(".disc-item"));
  const total = items.length;
  let currentIndex = Number(mount.dataset.initialIndex || "0");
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
          window.setTimeout(() => navigateWithFade(href), 140);
        } else {
          navigateWithFade(href);
        }
      }
    });
  });

  // Spin with left/right arrows
  const prevBtn = document.getElementById("disc-prev");
  const nextBtn = document.getElementById("disc-next");
  if (prevBtn) prevBtn.addEventListener("click", () => spin(-1));
  if (nextBtn) nextBtn.addEventListener("click", () => spin(1));

  // Spin endlessly with mouse wheel while hovering the nav mound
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

  // Spin endlessly with touch swipe on mobile devices
  mount.addEventListener("touchstart", (e) => {
    if (e.touches.length === 1) touchStartX = e.touches[0].clientX;
  }, { passive: true });

  mount.addEventListener("touchend", (e) => {
    if (touchStartX === null || e.changedTouches.length === 0) return;
    const dx = e.changedTouches[0].clientX - touchStartX;
    touchStartX = null;
    if (Math.abs(dx) > 28) spin(dx < 0 ? 1 : -1);
  }, { passive: true });

  // Close centered hamburger menu on backdrop click or Escape key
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
})();
