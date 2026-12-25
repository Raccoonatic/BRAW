/* ************************************************************************** */
/*                                                                            */
/*                                                   ▒▓              ▓▒       */
/*   fluid-sim.js                                   ▒▒ ▓▓▓        ▓▓▓ ▒▒      */
/*                                                  ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒      */
/*   By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█       */
/*                                                   ███████░░░░███████       */
/*   Created: 2026/12/24 00:45:32 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░      */
/*   Updated: 2026/12/25 12:54:27 by Mapache            ▒ ░██  ██░ ▒          */
/*                                                         ██████             */
/*                                                                            */
/* ************************************************************************** */

/* BRAW — Lightweight 2D Navier-Stokes fluid solver (swirl, advection & wake decay) */
(() => {
  class FluidSim {
    constructor(cols = 96, rows = 54) {
      this.resize(cols, rows);
    }

    resize(cols, rows) {
      this.cols = Math.max(32, cols);
      this.rows = Math.max(24, rows);
      this.stride = this.cols + 2;
      const size = (this.cols + 2) * (this.rows + 2);

      this.u = new Float32Array(size);
      this.v = new Float32Array(size);
      this.u0 = new Float32Array(size);
      this.v0 = new Float32Array(size);
      this.p = new Float32Array(size);
      this.div = new Float32Array(size);
      this.curl = new Float32Array(size);
      this.dye = new Float32Array(size);
      this.dye0 = new Float32Array(size);
      this.activeEnergy = 0;
    }

    clear() {
      this.u.fill(0);
      this.v.fill(0);
      this.u0.fill(0);
      this.v0.fill(0);
      this.p.fill(0);
      this.div.fill(0);
      this.curl.fill(0);
      this.dye.fill(0);
      this.dye0.fill(0);
      this.activeEnergy = 0;
    }

    idx(x, y) {
      return x + y * this.stride;
    }

    /* Inject smooth water velocity + subtle wake energy along a cursor stroke */
    addImpulse(nx, ny, vx, vy, wakeAmount = 0.55, radius = 2.4) {
      const gx = 1 + nx * (this.cols - 1);
      const gy = 1 + ny * (this.rows - 1);
      const rCeil = Math.ceil(radius * 2.2);
      const twoR2 = 2 * radius * radius;

      // Clamp extreme mouse flicks so the liquid stays silky and stable.
      const clampedVx = Math.max(-28, Math.min(28, vx));
      const clampedVy = Math.max(-28, Math.min(28, vy));

      const xMin = Math.max(1, Math.floor(gx - rCeil));
      const xMax = Math.min(this.cols, Math.ceil(gx + rCeil));
      const yMin = Math.max(1, Math.floor(gy - rCeil));
      const yMax = Math.min(this.rows, Math.ceil(gy + rCeil));

      for (let y = yMin; y <= yMax; y++) {
        const dy = y - gy;
        for (let x = xMin; x <= xMax; x++) {
          const dx = x - gx;
          const weight = Math.exp(-(dx * dx + dy * dy) / twoR2);
          if (weight < 0.01) continue;

          const i = this.idx(x, y);
          this.u[i] += clampedVx * weight;
          this.v[i] += clampedVy * weight;
          this.dye[i] = Math.min(1.4, this.dye[i] + wakeAmount * weight);
        }
      }
      this.activeEnergy = 1;
    }

    step(dt = 0.016) {
      if (this.activeEnergy <= 0.001) return;

      const stepDt = Math.min(0.033, Math.max(0.008, dt));
      this._applyVorticity(stepDt, 24.0);
      this._project(6);

      this.u0.set(this.u);
      this.v0.set(this.v);
      const peakU = this._advect(1, this.u, this.u0, this.u0, this.v0, stepDt, 0.968, 0.0015);
      const peakV = this._advect(2, this.v, this.v0, this.u0, this.v0, stepDt, 0.968, 0.0015);
      this._project(6);

      this.dye0.set(this.dye);
      const peakDye = this._advect(0, this.dye, this.dye0, this.u, this.v, stepDt, 0.95, 0.003);
      this.activeEnergy = Math.max(peakDye, Math.max(peakU, peakV) * 0.06);

      if (this.activeEnergy <= 0.001) {
        this.clear();
      }
    }

    /* Sample water velocity, swirl (curl), and wake density at normalized [0..1] coords */
    sample(nx, ny) {
      const gx = Math.max(1, Math.min(this.cols, 1 + nx * (this.cols - 1)));
      const gy = Math.max(1, Math.min(this.rows, 1 + ny * (this.rows - 1)));
      const x0 = Math.floor(gx);
      const y0 = Math.floor(gy);
      const x1 = Math.min(this.cols, x0 + 1);
      const y1 = Math.min(this.rows, y0 + 1);
      const tx = gx - x0;
      const ty = gy - y0;

      const i00 = this.idx(x0, y0);
      const i10 = this.idx(x1, y0);
      const i01 = this.idx(x0, y1);
      const i11 = this.idx(x1, y1);

      const lerp = (arr) =>
        (arr[i00] * (1 - tx) + arr[i10] * tx) * (1 - ty) +
        (arr[i01] * (1 - tx) + arr[i11] * tx) * ty;

      return {
        u: lerp(this.u),
        v: lerp(this.v),
        curl: lerp(this.curl),
        dye: lerp(this.dye),
      };
    }

    /* Vorticity confinement creates realistic swirling eddies behind the cursor */
    _applyVorticity(dt, strength) {
      const { cols, rows, stride, u, v, curl } = this;

      for (let y = 1; y <= rows; y++) {
        const row = y * stride;
        for (let x = 1; x <= cols; x++) {
          const i = row + x;
          curl[i] = 0.5 * ((v[i + 1] - v[i - 1]) - (u[i + stride] - u[i - stride]));
        }
      }

      for (let y = 2; y < rows; y++) {
        const row = y * stride;
        for (let x = 2; x < cols; x++) {
          const i = row + x;
          const dwDx = 0.5 * (Math.abs(curl[i + 1]) - Math.abs(curl[i - 1]));
          const dwDy = 0.5 * (Math.abs(curl[i + stride]) - Math.abs(curl[i - stride]));
          const len = Math.hypot(dwDx, dwDy) + 1e-5;
          const nx = dwDx / len;
          const ny = dwDy / len;
          const c = curl[i];

          u[i] += ny * c * strength * dt;
          v[i] -= nx * c * strength * dt;
        }
      }
    }

    /* Pressure projection keeps water incompressible so currents push & swirl around */
    _project(iterations) {
      const { cols, rows, stride, u, v, p, div } = this;

      for (let y = 1; y <= rows; y++) {
        const row = y * stride;
        for (let x = 1; x <= cols; x++) {
          const i = row + x;
          div[i] = -0.5 * ((u[i + 1] - u[i - 1]) + (v[i + stride] - v[i - stride]));
          p[i] = 0;
        }
      }
      this._setBounds(0, div);
      this._setBounds(0, p);

      for (let k = 0; k < iterations; k++) {
        for (let y = 1; y <= rows; y++) {
          const row = y * stride;
          for (let x = 1; x <= cols; x++) {
            const i = row + x;
            p[i] = (div[i] + p[i - 1] + p[i + 1] + p[i - stride] + p[i + stride]) * 0.25;
          }
        }
        this._setBounds(0, p);
      }

      for (let y = 1; y <= rows; y++) {
        const row = y * stride;
        for (let x = 1; x <= cols; x++) {
          const i = row + x;
          u[i] -= 0.5 * (p[i + 1] - p[i - 1]);
          v[i] -= 0.5 * (p[i + stride] - p[i - stride]);
        }
      }
      this._setBounds(1, u);
      this._setBounds(2, v);
    }

    /* Semi-Lagrangian advection carries momentum and wake smoothly along currents */
    _advect(boundType, dst, src, velU, velV, dt, dissipation, zeroCutoff) {
      const { cols, rows, stride } = this;
      const scale = dt * 24.0;
      let peak = 0;

      for (let y = 1; y <= rows; y++) {
        const row = y * stride;
        for (let x = 1; x <= cols; x++) {
          const i = row + x;
          let bx = x - scale * velU[i];
          let by = y - scale * velV[i];

          if (bx < 0.5) bx = 0.5;
          else if (bx > cols + 0.5) bx = cols + 0.5;
          if (by < 0.5) by = 0.5;
          else if (by > rows + 0.5) by = rows + 0.5;

          const x0 = Math.floor(bx);
          const y0 = Math.floor(by);
          const x1 = x0 + 1;
          const y1 = y0 + 1;
          const sx = bx - x0;
          const sy = by - y0;

          const i00 = x0 + y0 * stride;
          const i10 = x1 + y0 * stride;
          const i01 = x0 + y1 * stride;
          const i11 = x1 + y1 * stride;

          let val =
            ((src[i00] * (1 - sx) + src[i10] * sx) * (1 - sy) +
              (src[i01] * (1 - sx) + src[i11] * sx) * sy) *
            dissipation;

          // Snap negligible dust to exact zero so no stain ever lingers.
          if (Math.abs(val) < zeroCutoff) val = 0;
          dst[i] = val;
          if (Math.abs(val) > peak) peak = Math.abs(val);
        }
      }

      this._setBounds(boundType, dst);
      return peak;
    }

    _setBounds(b, arr) {
      const { cols, rows, stride } = this;
      for (let x = 1; x <= cols; x++) {
        arr[this.idx(x, 0)] = b === 2 ? -arr[this.idx(x, 1)] : arr[this.idx(x, 1)];
        arr[this.idx(x, rows + 1)] = b === 2 ? -arr[this.idx(x, rows)] : arr[this.idx(x, rows)];
      }
      for (let y = 1; y <= rows; y++) {
        arr[this.idx(0, y)] = b === 1 ? -arr[this.idx(1, y)] : arr[this.idx(1, y)];
        arr[this.idx(cols + 1, y)] = b === 1 ? -arr[this.idx(cols, y)] : arr[this.idx(cols, y)];
      }
      arr[this.idx(0, 0)] = 0.5 * (arr[this.idx(1, 0)] + arr[this.idx(0, 1)]);
      arr[this.idx(0, rows + 1)] = 0.5 * (arr[this.idx(1, rows + 1)] + arr[this.idx(0, rows)]);
      arr[this.idx(cols + 1, 0)] = 0.5 * (arr[this.idx(cols, 0)] + arr[this.idx(cols + 1, 1)]);
      arr[this.idx(cols + 1, rows + 1)] =
        0.5 * (arr[this.idx(cols, rows + 1)] + arr[this.idx(cols + 1, rows)]);
    }
  }

  window.BrawFluidSim = FluidSim;
})();
