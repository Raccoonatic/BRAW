/* ************************************************************************** */
/*                                                                            */
/*                                                   ▒▓              ▓▒       */
/*   next-steps.js                                  ▒▒ ▓▓▓        ▓▓▓ ▒▒      */
/*                                                  ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒      */
/*   By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█       */
/*                                                   ███████░░░░███████       */
/*   Created: 2026/12/24 22:18:24 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░      */
/*   Updated: 2026/12/25 16:08:00 by Mapache            ▒ ░██  ██░ ▒          */
/*                                                         ██████             */
/*                                                                            */
/* ************************************************************************** */

/* BRAW — Guided Next Steps step-by-step verifier & fireworks celebration */
(() => {
  const shell = document.getElementById("tutorial-shell");
  if (!shell) return;

  const csrfToken = shell.dataset.csrf || "";
  const activeCard = document.getElementById("tutorial-active-card");
  const feedbackBox = document.getElementById("tutorial-feedback");
  const doneStack = document.getElementById("tutorial-done-stack");
  const upcomingStack = document.getElementById("tutorial-upcoming-stack");
  const celebrationCard = document.getElementById("tutorial-celebration-card");

  function showFeedback(message, level) {
    if (!feedbackBox) return;
    feedbackBox.className = `alert-banner alert-${level} step-feedback visible`;
    feedbackBox.textContent = message;
  }

  function copyText(text, buttonEl) {
    if (!text) return;
    const flashCopied = () => {
      const original = buttonEl.textContent;
      buttonEl.textContent = "Copied!";
      window.setTimeout(() => { buttonEl.textContent = original; }, 1200);
    };

    if (navigator.clipboard && window.isSecureContext) {
      navigator.clipboard.writeText(text).then(flashCopied).catch(() => {});
      return;
    }
    const helper = document.createElement("textarea");
    helper.value = text;
    helper.setAttribute("readonly", "");
    helper.style.position = "fixed";
    helper.style.opacity = "0";
    document.body.appendChild(helper);
    helper.select();
    try {
      document.execCommand("copy");
      flashCopied();
    } catch (_) {
      // Ignore clipboard failure on restricted browsers.
    }
    document.body.removeChild(helper);
  }

  shell.querySelectorAll("[data-copy-text]").forEach((btn) => {
    btn.addEventListener("click", () => copyText(btn.dataset.copyText || "", btn));
  });

  function launchFireworks() {
    if (window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      return;
    }

    const canvas = document.createElement("canvas");
    canvas.id = "braw-fireworks-canvas";
    document.body.appendChild(canvas);
    const ctx = canvas.getContext("2d");
    if (!ctx) {
      canvas.remove();
      return;
    }

    const resize = () => {
      canvas.width = window.innerWidth;
      canvas.height = window.innerHeight;
    };
    resize();
    window.addEventListener("resize", resize);

    const palette = ["#09e0a3", "#38b6ff", "#1d6bff", "#00e676", "#ff1a8c", "#eaf2ff"];
    const particles = [];

    function spawnBurst(cx, cy) {
      const count = 42;
      for (let i = 0; i < count; i += 1) {
        const angle = (Math.PI * 2 * i) / count + (Math.random() - 0.5) * 0.22;
        const speed = 2.0 + Math.random() * 4.8;
        particles.push({
          x: cx,
          y: cy,
          vx: Math.cos(angle) * speed,
          vy: Math.sin(angle) * speed,
          life: 1.0,
          decay: 0.014 + Math.random() * 0.012,
          radius: 1.8 + Math.random() * 2.4,
          color: palette[Math.floor(Math.random() * palette.length)],
        });
      }
    }

    const bursts = [
      { delay: 0,    x: 0.28, y: 0.30 },
      { delay: 240,  x: 0.72, y: 0.28 },
      { delay: 520,  x: 0.50, y: 0.22 },
      { delay: 840,  x: 0.34, y: 0.42 },
      { delay: 1120, x: 0.66, y: 0.38 },
      { delay: 1450, x: 0.50, y: 0.30 },
    ];
    bursts.forEach((b) => {
      window.setTimeout(() => {
        spawnBurst(canvas.width * b.x, canvas.height * b.y);
      }, b.delay);
    });

    const startedAt = performance.now();
    function tick(now) {
      ctx.clearRect(0, 0, canvas.width, canvas.height);

      for (let i = particles.length - 1; i >= 0; i -= 1) {
        const p = particles[i];
        p.x += p.vx;
        p.y += p.vy;
        p.vx *= 0.982;
        p.vy = p.vy * 0.982 + 0.055;
        p.life -= p.decay;

        if (p.life <= 0) {
          particles.splice(i, 1);
          continue;
        }
        ctx.save();
        ctx.globalAlpha = Math.max(0, p.life);
        ctx.fillStyle = p.color;
        ctx.shadowBlur = 12;
        ctx.shadowColor = p.color;
        ctx.beginPath();
        ctx.arc(p.x, p.y, p.radius, 0, Math.PI * 2);
        ctx.fill();
        ctx.restore();
      }

      if (particles.length > 0 || now - startedAt < 1700) {
        window.requestAnimationFrame(tick);
      } else {
        window.removeEventListener("resize", resize);
        canvas.remove();
      }
    }
    window.requestAnimationFrame(tick);
  }

  function promoteToControlPanel() {
    const primaryTab = document.getElementById("nav-primary-tab");
    if (primaryTab) {
      primaryTab.textContent = "Panel";
      primaryTab.classList.add("tab-promoted");
    }

    if (doneStack && activeCard) {
      const doneRow = document.createElement("div");
      doneRow.className = "step-done";
      doneRow.innerHTML = `
        <div class="step-done-left">
          <span class="step-check-badge">✓</span>
          <span class="step-done-title">4. Point Your Network to Pi-hole</span>
        </div>
        <span class="step-done-summary">Complete</span>
      `;
      doneStack.appendChild(doneRow);
    }

    if (activeCard) activeCard.remove();
    if (upcomingStack) upcomingStack.remove();
    if (celebrationCard) celebrationCard.classList.remove("hidden");
    launchFireworks();
  }

  shell.querySelectorAll("[data-verify-url]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const url = btn.dataset.verifyUrl;
      const skipDns = btn.dataset.skipDns === "1";
      const originalLabel = btn.textContent;
      btn.disabled = true;
      btn.textContent = "Checking…";

      try {
        const body = new URLSearchParams({ csrf_token: csrfToken });
        if (skipDns) body.set("skip_dns", "1");

        const response = await fetch(url, {
          method: "POST",
          headers: {
            "Accept": "application/json",
            "X-Requested-With": "fetch",
            "Content-Type": "application/x-www-form-urlencoded",
          },
          body,
        });
        const data = await response.json();

        if (!response.ok || !data.ok) {
          showFeedback(data.message || "Check did not pass yet. Please try again.", "warning");
          btn.disabled = false;
          btn.textContent = originalLabel;
          return;
        }

        showFeedback(data.message || "Step verified!", "success");
        if (activeCard) activeCard.classList.add("is-completing");

        window.setTimeout(() => {
          if (data.all_complete) {
            promoteToControlPanel();
          } else if (window.BrawShell && typeof window.BrawShell.navigate === "function") {
            window.BrawShell.navigate("/?view=setup", { pushState: false, force: true });
          } else {
            window.location.href = "/?view=setup";
          }
        }, 430);
      } catch (_) {
        showFeedback("Could not reach BRAW right now. Refresh the page and try again.", "danger");
        btn.disabled = false;
        btn.textContent = originalLabel;
      }
    });
  });
})();
