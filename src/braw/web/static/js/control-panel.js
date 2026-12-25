/* ************************************************************************** */
/*                                                                            */
/*                                                   ▒▓              ▓▒       */
/*   control-panel.js                               ▒▒ ▓▓▓        ▓▓▓ ▒▒      */
/*                                                  ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒      */
/*   By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█       */
/*                                                   ███████░░░░███████       */
/*   Created: 2026/12/25 13:10:00 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░      */
/*   Updated: 2026/12/25 16:07:39 by Mapache            ▒ ░██  ██░ ▒          */
/*                                                         ██████             */
/*                                                                            */
/* ************************************************************************** */

/* BRAW — Control Panel modals (Enable, Disable/Pause, Reboot) & table Show More */
(() => {
  const enableModal = document.getElementById("modal-enable-blocking");
  const disableModal = document.getElementById("modal-disable-blocking");
  const rebootModal = document.getElementById("modal-reboot-pi");
  const modals = [enableModal, disableModal, rebootModal].filter(Boolean);

  function openModal(modal) {
    if (!modal) return;
    modal.classList.remove("hidden");
    modal.setAttribute("aria-hidden", "false");
    document.body.classList.add("modal-open");
  }

  function closeAllModals() {
    modals.forEach((m) => {
      m.classList.add("hidden");
      m.setAttribute("aria-hidden", "true");
    });
    document.body.classList.remove("modal-open");
  }

  modals.forEach((modal) => {
    modal.addEventListener("click", (event) => {
      if (event.target === modal) closeAllModals();
    });
  });

  document.querySelectorAll("[data-modal-close]").forEach((btn) => {
    btn.addEventListener("click", closeAllModals);
  });

  const handleEscape = (event) => {
    if (event.key === "Escape") closeAllModals();
  };
  document.addEventListener("keydown", handleEscape);

  if (window.BrawShell && typeof window.BrawShell.onCleanup === "function") {
    window.BrawShell.onCleanup(() => {
      document.removeEventListener("keydown", handleEscape);
      document.body.classList.remove("modal-open");
    });
  }

  // 1. Enable Blocking: show confirmation modal whenever transitioning from paused/disabled -> enabled.
  const enableBtn = document.getElementById("btn-enable-blocking");
  const enableForm = document.getElementById("form-enable-blocking");
  if (enableBtn && enableForm) {
    enableBtn.addEventListener("click", () => {
      const currentlyBlocking = enableBtn.dataset.currentlyBlocking === "true";
      if (!currentlyBlocking && enableModal) {
        openModal(enableModal);
      } else {
        enableForm.requestSubmit();
      }
    });
  }

  const confirmEnableBtn = document.getElementById("confirm-enable-blocking");
  if (confirmEnableBtn && enableForm) {
    confirmEnableBtn.addEventListener("click", () => {
      closeAllModals();
      enableForm.requestSubmit();
    });
  }

  // 2. Disable Blocking: open 5-option popup menu (Indefinitely + 5m, 15m, 30m, 1h).
  const disableBtn = document.getElementById("btn-disable-blocking");
  if (disableBtn && disableModal) {
    disableBtn.addEventListener("click", () => openModal(disableModal));
  }

  // Close the disable menu immediately once a choice is submitted so the lock overlay takes over cleanly.
  if (disableModal) {
    disableModal.querySelectorAll("form").forEach((form) => {
      form.addEventListener("submit", () => closeAllModals());
    });
  }

  // 3. Reboot Pi: open frosted confirmation modal before triggering reboot + reconnect overlay.
  const rebootBtn = document.getElementById("btn-reboot-pi");
  const rebootForm = document.getElementById("form-reboot-pi");
  if (rebootBtn && rebootModal) {
    rebootBtn.addEventListener("click", () => openModal(rebootModal));
  }

  const confirmRebootBtn = document.getElementById("confirm-reboot-pi");
  if (confirmRebootBtn && rebootForm) {
    confirmRebootBtn.addEventListener("click", () => {
      closeAllModals();
      rebootForm.requestSubmit();
    });
  }

  // 4. "Show more / Show less" toggles for Recently Blocked & Recently Allowed tables (5 -> 20 rows).
  document.querySelectorAll("[data-toggle-rows]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const targetId = btn.dataset.toggleRows;
      const tbody = targetId ? document.getElementById(targetId) : null;
      if (!tbody) return;

      const expanded = btn.dataset.expanded === "true";
      const extraRows = tbody.querySelectorAll("tr.extra-row");
      extraRows.forEach((row) => row.classList.toggle("hidden-row", expanded));

      btn.dataset.expanded = expanded ? "false" : "true";
      btn.textContent = expanded
        ? `Show more (${extraRows.length + 5} recent)`
        : "Show less";
    });
  });
})();
