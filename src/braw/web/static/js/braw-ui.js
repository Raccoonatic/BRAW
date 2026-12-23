/* ************************************************************************** */
/*                                                                            */
/*                                                   ▒▓              ▓▒       */
/*   braw-ui.js                                     ▒▒ ▓▓▓        ▓▓▓ ▒▒      */
/*                                                  ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒      */
/*   By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█       */
/*                                                   ███████░░░░███████       */
/*   Created: 2026/12/23 21:46:18 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░      */
/*   Updated: 2026/12/23 21:46:28 by Mapache            ▒ ░██  ██░ ▒          */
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

  function showToast(message, level = "info") {
    if (!toastRoot) return;
    const item = document.createElement("div");
    item.className = `toast toast-${level}`;
    item.textContent = message;
    item.addEventListener("click", () => item.remove());
    toastRoot.appendChild(item);
    window.setTimeout(() => item.remove(), 5500);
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
      if (!window.confirm("Safely reboot the Raspberry Pi now? Local DNS will pause for ~1 minute.")) {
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
