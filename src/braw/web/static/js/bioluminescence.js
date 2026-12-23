/* ************************************************************************** */
/*                                                                            */
/*                                                   ▒▓              ▓▒       */
/*   bioluminescence.js                             ▒▒ ▓▓▓        ▓▓▓ ▒▒      */
/*                                                  ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒      */
/*   By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█       */
/*                                                   ███████░░░░███████       */
/*   Created: 2026/12/23 21:44:44 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░      */
/*   Updated: 2026/12/23 21:46:14 by Mapache            ▒ ░██  ██░ ▒          */
/*                                                         ██████             */
/*                                                                            */
/* ************************************************************************** */

/* BRAW — Bioluminescent oil-slick mouse trail & dinoflagellate sparks */
(() => {
  const canvas = document.getElementById("braw-oil-canvas");
  if (!canvas) return;
  const ctx = canvas.getContext("2d");
  const toggleBtn = document.getElementById("fx-toggle-btn");

  const STORAGE_KEY = "braw_fx_enabled";
  const MAX_SPARKS = 90;
  const MAX_TRAIL = 22;

  const prefersReduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const saved = window.localStorage.getItem(STORAGE_KEY);
  let enabled = saved === null ? !prefersReduced : saved === "true";

  let width = 0;
  let height = 0;
  let rafId = null;
  let lastMouse = null;
  const trail = [];
  const sparks = [];

  function resize() {
    width = canvas.width = window.innerWidth;
    height = canvas.height = window.innerHeight;
  }

  function applyFxState() {
    document.body.classList.toggle("fx-off", !enabled);
    if (toggleBtn) toggleBtn.textContent = enabled ? "FX: On" : "FX: Off";

    if (enabled && !document.hidden) {
      startLoop();
    } else {
      stopLoop();
      ctx.clearRect(0, 0, width, height);
      trail.length = 0;
      sparks.length = 0;
    }
  }

  function spawnDisturbance(x, y) {
    if (!enabled || document.hidden) return;
    const dx = lastMouse ? x - lastMouse.x : 0;
    const dy = lastMouse ? y - lastMouse.y : 0;
    const speed = Math.min(40, Math.hypot(dx, dy));
    lastMouse = { x, y };

    trail.push({ x, y, vx: dx * 0.08, vy: dy * 0.08, life: 1.0, radius: 18 + speed * 0.7 });
    if (trail.length > MAX_TRAIL) trail.shift();

    // Faster movement excites more bioluminescent dinoflagellate sparks.
    const count = speed > 10 ? 3 : 1;
    for (let i = 0; i < count; i++) {
      if (sparks.length >= MAX_SPARKS) sparks.shift();
      const isMint = Math.random() < 0.15;
      sparks.push({
        x: x + (Math.random() - 0.5) * 18,
        y: y + (Math.random() - 0.5) * 18,
        vx: dx * 0.04 + (Math.random() - 0.5) * 0.65,
        vy: dy * 0.04 + (Math.random() - 0.5) * 0.65,
        size: 1.2 + Math.random() * 2.2,
        life: 0.75 + Math.random() * 0.45,
        color: isMint ? "9, 224, 163" : (Math.random() < 0.45 ? "29, 107, 255" : "56, 182, 255"),
      });
    }
  }

  function frame() {
    // Translucent dark veil creates the slow, viscous "oil" fade-out.
    ctx.fillStyle = "rgba(5, 8, 20, 0.16)";
    ctx.fillRect(0, 0, width, height);

    ctx.globalCompositeOperation = "lighter";

    for (let i = trail.length - 1; i >= 0; i--) {
      const node = trail[i];
      node.x += node.vx;
      node.y += node.vy;
      node.vx *= 0.92;
      node.vy *= 0.92;
      node.life -= 0.022;
      if (node.life <= 0) {
        trail.splice(i, 1);
        continue;
      }

      const grad = ctx.createRadialGradient(node.x, node.y, 0, node.x, node.y, node.radius);
      grad.addColorStop(0, `rgba(56, 182, 255, ${node.life * 0.14})`);
      grad.addColorStop(0.55, `rgba(29, 107, 255, ${node.life * 0.08})`);
      grad.addColorStop(1, "rgba(5, 8, 20, 0)");
      ctx.fillStyle = grad;
      ctx.beginPath();
      ctx.arc(node.x, node.y, node.radius, 0, Math.PI * 2);
      ctx.fill();
    }

    for (let i = sparks.length - 1; i >= 0; i--) {
      const p = sparks[i];
      p.x += p.vx;
      p.y += p.vy;
      p.vx *= 0.96;
      p.vy *= 0.96;
      p.life -= 0.015;
      if (p.life <= 0) {
        sparks.splice(i, 1);
        continue;
      }

      ctx.fillStyle = `rgba(${p.color}, ${Math.min(1, p.life)})`;
      ctx.shadowColor = `rgba(${p.color}, 0.85)`;
      ctx.shadowBlur = 10;
      ctx.beginPath();
      ctx.arc(p.x, p.y, p.size, 0, Math.PI * 2);
      ctx.fill();
    }

    ctx.shadowBlur = 0;
    ctx.globalCompositeOperation = "source-over";
    rafId = window.requestAnimationFrame(frame);
  }

  function startLoop() {
    if (rafId === null) rafId = window.requestAnimationFrame(frame);
  }

  function stopLoop() {
    if (rafId !== null) {
      window.cancelAnimationFrame(rafId);
      rafId = null;
    }
  }

  window.addEventListener("resize", resize);
  window.addEventListener("pointermove", (e) => spawnDisturbance(e.clientX, e.clientY), { passive: true });
  document.addEventListener("visibilitychange", () => (document.hidden ? stopLoop() : enabled && startLoop()));

  if (toggleBtn) {
    toggleBtn.addEventListener("click", () => {
      enabled = !enabled;
      window.localStorage.setItem(STORAGE_KEY, String(enabled));
      applyFxState();
    });
  }

  resize();
  applyFxState();
})();
