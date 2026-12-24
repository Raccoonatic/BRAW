/* ************************************************************************** */
/*                                                                            */
/*                                                   ▒▓              ▓▒       */
/*   bioluminescence.js                             ▒▒ ▓▓▓        ▓▓▓ ▒▒      */
/*                                                  ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒      */
/*   By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█       */
/*                                                   ███████░░░░███████       */
/*   Created: 2026/12/23 21:44:44 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░      */
/*   Updated: 2026/12/24 01:36:16 by Mapache            ▒ ░██  ██░ ▒          */
/*                                                         ██████             */
/*                                                                            */
/* ************************************************************************** */

/* BRAW — Transparent liquid wake & kinetic-reactive dinoflagellate plankton */
(() => {
  const canvas = document.getElementById("braw-oil-canvas");
  if (!canvas || typeof window.BrawFluidSim !== "function") return;

  const ctx = canvas.getContext("2d");
  const PLANKTON_COUNT = 340;
  const GRID_COLS = 96;

  const prefersReduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const serverSetting = document.body.dataset.fxEnabled;
  let enabled = serverSetting === "false" ? false : !prefersReduced;

  let width = 0;
  let height = 0;
  let rafId = null;
  let lastTime = 0;
  let lastPointer = null;

  const sim = new window.BrawFluidSim(GRID_COLS, 54);
  const wakeCanvas = document.createElement("canvas");
  const wakeCtx = wakeCanvas.getContext("2d");
  let wakeImage = null;

  // Dormant marine dinoflagellates suspended evenly across the ocean.
  const plankton = Array.from({ length: PLANKTON_COUNT }, () => ({
    x: Math.random(),
    y: Math.random(),
    size: 0.9 + Math.random() * 1.5,
    sensitivity: 0.75 + Math.random() * 0.65,
    glow: 0,
    driftX: (Math.random() - 0.5) * 0.00008,
    driftY: (Math.random() - 0.5) * 0.00008,
    isMint: Math.random() < 0.22,
  }));

  function resize() {
    width = canvas.width = window.innerWidth;
    height = canvas.height = window.innerHeight;
    const rows = Math.max(36, Math.min(72, Math.round((GRID_COLS * height) / Math.max(1, width))));
    sim.resize(GRID_COLS, rows);
    wakeCanvas.width = sim.cols;
    wakeCanvas.height = sim.rows;
    wakeImage = wakeCtx.createImageData(sim.cols, sim.rows);
  }

  function applyFxState() {
    document.body.classList.toggle("fx-off", !enabled);

    if (enabled && !document.hidden) {
      lastTime = performance.now();
      startLoop();
    } else {
      stopLoop();
      sim.clear();
      for (const p of plankton) p.glow = 0;
      ctx.clearRect(0, 0, width, height);
      lastPointer = null;
    }
  }

  function handlePointerMove(clientX, clientY) {
    if (!enabled || document.hidden || width <= 0 || height <= 0) return;

    const nx = clientX / width;
    const ny = clientY / height;
    if (!lastPointer) {
      lastPointer = { nx, ny };
      return;
    }

    const dx = nx - lastPointer.nx;
    const dy = ny - lastPointer.ny;
    const dist = Math.hypot(dx, dy);
    if (dist < 0.0005) return;

    // Interpolate along fast mouse sweeps so the water wake stays silky and continuous.
    const steps = Math.max(1, Math.min(10, Math.ceil(dist * 70)));
    const vx = dx * 260;
    const vy = dy * 260;
    const wakeAmount = Math.min(0.75, 0.22 + dist * 6.5);

    for (let s = 1; s <= steps; s++) {
      const t = s / steps;
      sim.addImpulse(
        lastPointer.nx + dx * t,
        lastPointer.ny + dy * t,
        vx / steps,
        vy / steps,
        wakeAmount / steps,
        2.3,
      );
    }

    lastPointer = { nx, ny };
  }

  /* Render subtle translucent water distortion & swirl shimmer (never harsh solid flashes) */
  function drawLiquidWake() {
    if (!wakeImage || sim.activeEnergy <= 0.002) return;

    const { cols, rows, stride, dye, curl } = sim;
    const pixels = wakeImage.data;

    for (let y = 0; y < rows; y++) {
      const simRow = (y + 1) * stride;
      for (let x = 0; x < cols; x++) {
        const i = simRow + x + 1;
        const energy = dye[i];
        const px = (y * cols + x) * 4;

        if (energy <= 0.003) {
          pixels[px + 3] = 0;
          continue;
        }

        const swirl = Math.min(1, Math.abs(curl[i]) * 0.45);
        const clamped = Math.min(1, energy);

        // Cohesive abyssal palette: deep electric blue -> cyan -> faint mint ridge in tight swirls.
        const r = Math.round(18 + 26 * clamped * (1 - swirl * 0.4));
        const g = Math.round(92 + 108 * clamped + 24 * swirl);
        const b = Math.round(220 + 35 * clamped - 55 * swirl);
        const alpha = Math.min(92, Math.round(clamped * 72 + swirl * 28));

        pixels[px] = r;
        pixels[px + 1] = g;
        pixels[px + 2] = b;
        pixels[px + 3] = alpha;
      }
    }

    wakeCtx.putImageData(wakeImage, 0, 0);

    ctx.save();
    ctx.imageSmoothingEnabled = true;
    ctx.imageSmoothingQuality = "high";
    ctx.filter = "blur(10px)";
    ctx.globalCompositeOperation = "screen";
    ctx.drawImage(wakeCanvas, 0, 0, width, height);
    ctx.restore();
  }

  /* Move dormant microorganisms with the fluid current and glow only from kinetic energy */
  function updateAndDrawPlankton(dt) {
    const flowScale = dt * 0.015;

    ctx.save();
    ctx.globalCompositeOperation = "lighter";

    for (let i = 0; i < plankton.length; i++) {
      const p = plankton[i];
      const field = sim.sample(p.x, p.y);

      // Carry the organism smoothly along the swirling water velocity.
      p.x += field.u * flowScale + p.driftX;
      p.y += field.v * flowScale + p.driftY;

      // Wrap seamlessly across ocean edges so organisms stay distributed everywhere.
      if (p.x < 0) p.x += 1;
      else if (p.x > 1) p.x -= 1;
      if (p.y < 0) p.y += 1;
      else if (p.y > 1) p.y -= 1;

      // Kinetic excitation: local flow speed + swirling shear wakes up the bioluminescence.
      const speed = Math.hypot(field.u, field.v);
      const shear = Math.abs(field.curl);
      const kinetic = speed * 0.24 + shear * 0.55 + field.dye * 0.12;

      if (kinetic > 0.07) {
        p.glow = Math.min(1, p.glow + (kinetic - 0.07) * 0.55 * p.sensitivity);
      }

      // Smooth bioluminescent decay back to complete darkness when the water calms.
      p.glow *= 0.935;
      if (p.glow < 0.012) {
        p.glow = 0;
        continue;
      }

      const px = p.x * width;
      const py = p.y * height;
      const alpha = Math.min(0.95, p.glow * p.glow * 1.15);
      const radius = p.size * (0.85 + p.glow * 0.9);
      const rgb = p.isMint ? "9, 224, 163" : (p.glow > 0.55 ? "56, 182, 255" : "29, 107, 255");

      // Soft outer bioluminescent halo
      const halo = ctx.createRadialGradient(px, py, 0, px, py, radius * 4.2);
      halo.addColorStop(0, `rgba(${rgb}, ${alpha})`);
      halo.addColorStop(0.45, `rgba(${rgb}, ${alpha * 0.32})`);
      halo.addColorStop(1, `rgba(${rgb}, 0)`);

      ctx.fillStyle = halo;
      ctx.beginPath();
      ctx.arc(px, py, radius * 4.2, 0, Math.PI * 2);
      ctx.fill();

      // Crisp bright organism core
      ctx.fillStyle = `rgba(225, 248, 255, ${alpha * 0.85})`;
      ctx.beginPath();
      ctx.arc(px, py, radius * 0.75, 0, Math.PI * 2);
      ctx.fill();
    }

    ctx.restore();
  }

  function frame(now) {
    const dt = Math.min(0.033, Math.max(0.008, (now - lastTime) / 1000));
    lastTime = now;

    // Always clear to 100% transparent so no trail mark can ever stain the background.
    ctx.clearRect(0, 0, width, height);

    sim.step(dt);
    drawLiquidWake();
    updateAndDrawPlankton(dt);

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
  window.addEventListener("pointermove", (e) => handlePointerMove(e.clientX, e.clientY), { passive: true });
  window.addEventListener("pointerleave", () => { lastPointer = null; });
  document.addEventListener("visibilitychange", () => {
    if (document.hidden) stopLoop();
    else if (enabled) {
      lastTime = performance.now();
      startLoop();
    }
  });

  resize();
  applyFxState();
})();
