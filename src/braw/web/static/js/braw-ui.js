/* ************************************************************************** */
/*                                                                            */
/*                                                   ▒▓              ▓▒       */
/*   braw-ui.js                                     ▒▒ ▓▓▓        ▓▓▓ ▒▒      */
/*                                                  ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒      */
/*   By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█       */
/*                                                   ███████░░░░███████       */
/*   Created: 2026/12/23 21:46:18 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░      */
/*   Updated: 2026/12/25 15:12:13 by Mapache            ▒ ░██  ██░ ▒          */
/*                                                         ██████             */
/*                                                                            */
/* ************************************************************************** */

/* BRAW — Blocking action-lock poller, toast notifications, and reboot reconnect */
(() => {
  const overlay = document.getElementById("braw-lock-overlay");
  const lockTitle = document.getElementById("lock-title");
  const lockStep = document.getElementById("lock-step");
  const lockFill = document.getElementById("lock-progress-fill");
  const toastRoot = document.getElementById("braw-toasts");

  let pollTimer = null;

  function wireToast(item, durationMs = 2000) {
    let hideTimer = null;
    let startX = null;
    let currentDx = 0;
    let dismissed = false;

    const removeWithClass = (cls) => {
      if (dismissed) return;
      dismissed = true;
      if (hideTimer !== null) window.clearTimeout(hideTimer);
      item.style.transition = "";
      item.style.transform = "";
      item.style.opacity = "";
      item.classList.add(cls);
      window.setTimeout(() => item.remove(), 230);
    };

    const startTimer = () => {
      if (dismissed) return;
      if (hideTimer !== null) window.clearTimeout(hideTimer);
      hideTimer = window.setTimeout(() => removeWithClass("toast-leaving"), durationMs);
    };

    const pauseTimer = () => {
      if (hideTimer !== null) {
        window.clearTimeout(hideTimer);
        hideTimer = null;
      }
    };

    item.addEventListener("pointerenter", pauseTimer);
    item.addEventListener("pointerleave", () => {
      if (startX === null) startTimer();
    });

    item.addEventListener("pointerdown", (e) => {
      if (e.button !== 0 && e.pointerType === "mouse") return;
      startX = e.clientX;
      currentDx = 0;
      pauseTimer();
      item.style.transition = "none";
      if (item.setPointerCapture) item.setPointerCapture(e.pointerId);
    });

    item.addEventListener("pointermove", (e) => {
      if (startX === null) return;
      currentDx = Math.max(0, e.clientX - startX);
      item.style.transform = `translateX(${currentDx}px)`;
      item.style.opacity = String(Math.max(0.15, 1 - currentDx / 180));
    });

    const finishSwipe = () => {
      if (startX === null) return;
      const dx = currentDx;
      startX = null;
      currentDx = 0;
      item.style.transition = "";

      if (dx >= 60) {
        removeWithClass("toast-swiped");
      } else if (dx < 6) {
        removeWithClass("toast-leaving");
      } else {
        item.style.transform = "";
        item.style.opacity = "";
        startTimer();
      }
    };

    item.addEventListener("pointerup", finishSwipe);
    item.addEventListener("pointercancel", finishSwipe);
    startTimer();
  }

  function showToast(message, level = "info", durationMs = 2000) {
    if (!toastRoot) return;
    const item = document.createElement("div");
    item.className = `toast toast-${level}`;
    item.setAttribute("role", "status");
    item.textContent = message;
    toastRoot.appendChild(item);
    wireToast(item, durationMs);
  }

  if (toastRoot) {
    toastRoot.querySelectorAll(".toast").forEach((el) => {
      const ms = Number(el.dataset.autohide || "2000");
      wireToast(el, ms);
    });
  }

  function showOverlay(title, step, progress = null) {
    if (!overlay) return;
    if (lockTitle) lockTitle.textContent = title;
    if (lockStep) lockStep.textContent = step;
    if (lockFill && progress !== null) {
      lockFill.style.width = `${Math.max(5, Math.min(100, progress))}%`;
    }
    overlay.classList.remove("hidden");
  }

  function hideOverlay() {
    if (overlay) overlay.classList.add("hidden");
  }

  async function pollJobStatus() {
    try {
      const res = await fetch("/api/job-status", { cache: "no-store" });
      if (!res.ok) return;
      const data = await res.json();

      if (data.locked && data.job) {
        showOverlay(data.job.name, data.job.current_step, data.job.progress ?? 15);
        pollTimer = window.setTimeout(pollJobStatus, 1200);
      } else {
        hideOverlay();
        window.location.reload();
      }
    } catch (_err) {
      // Transient hiccup while DNS or service reloads; keep retrying briefly.
      pollTimer = window.setTimeout(pollJobStatus, 2000);
    }
  }

  function waitForRebootReconnect() {
    showOverlay(
      "Rebooting Raspberry Pi",
      "Reconnecting automatically... (usually 45-60 seconds)",
      35,
    );

    // Give the Pi a few seconds to start shutting down before probing /api/health.
    window.setTimeout(async function checkHealth() {
      try {
        const res = await fetch("/api/health", { cache: "no-store" });
        if (res.ok) {
          showOverlay("Raspberry Pi is Back Online!", "Reloading dashboard...", 100);
          window.setTimeout(() => window.location.reload(), 900);
          return;
        }
      } catch (_offline) {
        // Expected while the Pi is rebooting.
      }
      window.setTimeout(checkHealth, 3000);
    }, 6000);
  }

  // Intercept forms marked with data-braw-lock so users cannot click twice mid-action.
  document.addEventListener("submit", (event) => {
    const form = event.target;
    if (!(form instanceof HTMLFormElement)) return;

    if (form.dataset.brawReboot === "true") {
      event.preventDefault();
      if (
        form.dataset.skipNativeConfirm !== "true" &&
        !window.confirm("Safely reboot the Raspberry Pi now? Local DNS will pause for ~1 minute.")
      ) {
        return;
      }
      const body = new FormData(form);
      fetch(form.action, { method: "POST", body })
        .then(() => waitForRebootReconnect())
        .catch(() => showToast("Could not reach BRAW to schedule reboot.", "danger"));
      return;
    }

    if (form.dataset.brawLock === "true") {
      const title = form.dataset.lockTitle || "Working...";
      const step = form.dataset.lockStep || "Applying changes safely...";
      showOverlay(title, step, 15);
    }
  });

  // If the page loaded while a server-side job was already running, start polling immediately.
  if (overlay && !overlay.classList.contains("hidden")) {
    pollTimer = window.setTimeout(pollJobStatus, 1000);
  }

  window.BrawUI = { showToast, showOverlay, hideOverlay, pollJobStatus, waitForRebootReconnect };
})();
