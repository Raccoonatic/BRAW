/* ************************************************************************** */
/*                                                                            */
/*                                                   ▒▓              ▓▒       */
/*   bioluminescence.js                             ▒▒ ▓▓▓        ▓▓▓ ▒▒      */
/*                                                  ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒      */
/*   By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█       */
/*                                                   ███████░░░░███████       */
/*   Created: 2026/12/23 21:44:44 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░      */
/*   Updated: 2026/12/25 15:52:11 by Mapache            ▒ ░██  ██░ ▒          */
/*                                                         ██████             */
/*                                                                            */
/* ************************************************************************** */

/* BRAW — Idle-sleeping liquid wake & pre-rendered dinoflagellate sprites */
(() => {
  const canvas = document.getElementById("braw-oil-canvas");
  if (!canvas || typeof window.BrawFluidSim !== "function") return;

  const ctx = canvas.getContext("2d", { alpha: true });
  const isCompact = window.innerWidth < 768;
  const PLANKTON_COUNT = isCompact ? 150 : 260;
  const GRID_COLS = isCompact ? 52 : 72;

  const prefersReduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const serverSetting = document.body.dataset.fxEnabled;
  const enabled = serverSetting === "false" ? false : !prefersReduced;

  let width = 0;
  let height = 0;
  let rafId = null;
  let lastTime = 0;
  let lastPointer = null;
  let smoothedSpeed = 0;
  let canvasCleared = true;

  const sim = new window.BrawFluidSim(GRID_COLS, 42);
  const wakeCanvas = document.createElement("canvas");
  const wakeCtx = wakeCanvas.getContext("2d");
  let wakeImage = null;

  /* Pre-render 3 tiny glow sprites once so draw loops never build per-frame gradients */
  function makeGlowSprite(rgb) {
    const size = 32;
    const half = size / 2;
    const sprite = document.createElement("canvas");
    sprite.width = size;
    sprite.height = size;
    const sCtx = sprite.getContext("2d");

    const halo = sCtx.createRadialGradient(half, half, 0, half, half, half);
    halo.addColorStop(0, "rgba(230, 250, 255, 0.95)");
    halo.addColorStop(0.22, `rgba(${rgb}, 0.85)`);
    halo.addColorStop(0.55, `rgba(${rgb}, 0.28)`);
    halo.addColorStop(1, `rgba(${rgb}, 0)`);

    sCtx.fillStyle = halo;
    sCtx.fillRect(0, 0, size, size);
    return sprite;
  }

  const sprites = {
    mint: makeGlowSprite("9, 224, 163"),
    cyan: makeGlowSprite("56, 182, 255"),
    blue: makeGlowSprite("29, 107, 255"),
  };

  const plankton = Array.from({ length: PLANKTON_COUNT }, () => ({
    x: Math.random(),
    y: Math.random(),
    size: 0.9 + Math.random() * 1.4,
    sensitivity: 0.75 + Math.random() * 0.65,
    glow: 0,
    driftX: (Math.random() - 0.5) * 0.00008,
    driftY: (Math.random() - 0.5) * 0.00008,
    isMint: Math.random() < 0.24,
  }));

  function resize() {
    width = canvas.width = window.innerWidth;
    height = canvas.height = window.innerHeight;
    const cols = width < 768 ? 52 : 72;
    const rows = Math.max(30, Math.min(56, Math.round((cols * height) / Math.max(1, width))));
    sim.resize(cols, rows);
    wakeCanvas.width = sim.cols;
    wakeCanvas.height = sim.rows;
    wakeImage = wakeCtx.createImageData(sim.cols, sim.rows);
    ctx.clearRect(0, 0, width, height);
    canvasCleared = true;
  }

  function wakeLoop() {
    if (!enabled || document.hidden || rafId !== null) return;
    lastTime = performance.now();
    rafId = window.requestAnimationFrame(frame);
  }

  function stopLoop() {
    if (rafId !== null) {
      window.cancelAnimationFrame(rafId);
      rafId = null;
    }
  }

  function handlePointerMove(clientX, clientY) {
    if (!enabled || document.hidden || width <= 0 || height <= 0) return;

    const now = performance.now();
    const nx = clientX / width;
    const ny = clientY / height;
    if (!lastPointer) {
      lastPointer = { nx, ny, time: now };
      return;
    }

    const dx = nx - lastPointer.nx;
    const dy = ny - lastPointer.ny;
    const dist = Math.hypot(dx, dy);
    if (dist < 0.0006) return;

    // True cursor velocity in screen-widths per second (smoothed to avoid trackpad jitter).
    const dt = Math.max(0.008, Math.min(0.12, (now - lastPointer.time) / 1000));
    const instSpeed = dist / dt;
    smoothedSpeed = smoothedSpeed * 0.45 + instSpeed * 0.55;

    // Nonlinear curve: slow drift = whisper-soft trail; fast flick = energetic vortex.
    const velNorm = Math.max(0, Math.min(1, (smoothedSpeed - 0.03) / 1.6));
    const power = Math.pow(velNorm, 1.35);

    const steps = Math.max(1, Math.min(8, Math.ceil(dist * 60)));
    const stepDamp = Math.sqrt(steps);
    const velGain = 2.6 + power * 6.8;
    const vx = ((dx / dt) * velGain) / stepDamp;
    const vy = ((dy / dt) * velGain) / stepDamp;
    const wakeTotal = Math.min(0.75, (0.04 + power * 0.68) * Math.min(1.5, dist * 35));
    const radius = 1.45 + power * 1.15;

    for (let s = 1; s <= steps; s++) {
      const t = s / steps;
      sim.addImpulse(
        lastPointer.nx + dx * t,
        lastPointer.ny + dy * t,
        vx,
        vy,
        wakeTotal / steps,
        radius,
      );
    }

    lastPointer = { nx, ny, time: now };
    wakeLoop();
  }

  /* Smooth hardware-upscaled translucent wake (no expensive ctx.filter blur stalls) */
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

        if (energy <= 0.004) {
          pixels[px + 3] = 0;
          continue;
        }

        const swirl = Math.min(1, Math.abs(curl[i]) * 0.45);
        const clamped = Math.min(1, energy);

        pixels[px] = Math.round(18 + 26 * clamped * (1 - swirl * 0.4));
        pixels[px + 1] = Math.round(92 + 108 * clamped + 24 * swirl);
        pixels[px + 2] = Math.round(220 + 35 * clamped - 55 * swirl);
        pixels[px + 3] = Math.min(84, Math.round(clamped * 66 + swirl * 24));
      }
    }

    wakeCtx.putImageData(wakeImage, 0, 0);

    ctx.save();
    ctx.imageSmoothingEnabled = true;
    ctx.imageSmoothingQuality = "high";
    ctx.globalCompositeOperation = "screen";
    ctx.drawImage(wakeCanvas, 0, 0, width, height);
    ctx.restore();
  }

  /* Returns true if at least one organism is still visibly glowing */
  function updateAndDrawPlankton(dt) {
    const flowScale = dt * 0.015;
    let anyLit = false;

    ctx.save();
    ctx.globalCompositeOperation = "lighter";

    for (let i = 0; i < plankton.length; i++) {
      const p = plankton[i];
      const field = sim.sample(p.x, p.y);

      p.x += field.u * flowScale + p.driftX;
      p.y += field.v * flowScale + p.driftY;

      if (p.x < 0) p.x += 1;
      else if (p.x > 1) p.x -= 1;
      if (p.y < 0) p.y += 1;
      else if (p.y > 1) p.y -= 1;

      const speed = Math.hypot(field.u, field.v);
      const shear = Math.abs(field.curl);
      const kinetic = speed * 0.24 + shear * 0.55 + field.dye * 0.12;

      if (kinetic > 0.07) {
        p.glow = Math.min(1, p.glow + (kinetic - 0.07) * 0.55 * p.sensitivity);
      }

      p.glow *= 0.93;
      if (p.glow < 0.015) {
        p.glow = 0;
        continue;
      }

      anyLit = true;
      const px = p.x * width;
      const py = p.y * height;
      const alpha = Math.min(0.95, p.glow * p.glow * 1.15);
      const radius = p.size * (0.9 + p.glow * 0.95) * 4.0;
      const sprite = p.isMint ? sprites.mint : (p.glow > 0.55 ? sprites.cyan : sprites.blue);

      ctx.globalAlpha = alpha;
      ctx.drawImage(sprite, px - radius, py - radius, radius * 2, radius * 2);
    }

    ctx.restore();
    return anyLit;
  }

  function frame(now) {
    const dt = Math.min(0.033, Math.max(0.008, (now - lastTime) / 1000));
    lastTime = now;

    ctx.clearRect(0, 0, width, height);
    canvasCleared = false;

    sim.step(dt);
    drawLiquidWake();
    const anyLit = updateAndDrawPlankton(dt);

    // Enter zero-CPU idle sleep as soon as the water and plankton have fully settled.
    if (sim.activeEnergy <= 0.001 && !anyLit) {
      if (!canvasCleared) {
        ctx.clearRect(0, 0, width, height);
        canvasCleared = true;
      }
      rafId = null;
      return;
    }

    rafId = window.requestAnimationFrame(frame);
  }

  document.body.classList.toggle("fx-off", !enabled);

  if (enabled) {
    window.addEventListener("resize", resize);
    window.addEventListener("pointermove", (e) => handlePointerMove(e.clientX, e.clientY), { passive: true });
    window.addEventListener("pointerleave", () => {
      lastPointer = null;
      smoothedSpeed = 0;
    });
    document.addEventListener("visibilitychange", () => {
      if (document.hidden) {
        stopLoop();
        lastPointer = null;
        smoothedSpeed = 0;
      }
    });
    resize();
  }
})();
