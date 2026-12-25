/* ************************************************************************** */
/*                                                                            */
/*                                                   ▒▓              ▓▒       */
/*   metrics.js                                     ▒▒ ▓▓▓        ▓▓▓ ▒▒      */
/*                                                  ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒      */
/*   By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█       */
/*                                                   ███████░░░░███████       */
/*   Created: 2026/12/23 22:24:19 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░      */
/*   Updated: 2026/12/25 16:07:00 by Mapache            ▒ ░██  ██░ ▒          */
/*                                                         ██████             */
/*                                                                            */
/* ************************************************************************** */

/* BRAW — Bioluminescent ring charts & persistent 3-minute traffic poller */
(() => {
  const bootstrapEl = document.getElementById("metrics-initial-data");
  if (!bootstrapEl) return;

  const initial = JSON.parse(bootstrapEl.textContent || "{}");
  const RING_CIRCUMFERENCE = 2 * Math.PI * 46; // matches r=46 in metrics.html

  let dnsChart = null;
  let trafficChart = null;

  function setText(id, value) {
    const el = document.getElementById(id);
    if (el) el.textContent = value;
  }

  function setRing(id, percent) {
    const circle = document.getElementById(id);
    if (!circle) return;
    const clamped = Math.max(0, Math.min(100, Number(percent) || 0));
    circle.style.strokeDashoffset = (RING_CIRCUMFERENCE * (1 - clamped / 100)).toFixed(2);
  }

  function updateDom(data) {
    const ph = data.pihole || {};
    const host = data.host || {};

    const blockedPct = ph.percent_blocked_24h ?? 0;
    setText("m-percent-blocked", `${blockedPct}%`);
    setRing("ring-blocked", blockedPct);
    setText("m-blocked-queries", String(ph.blocked_queries_24h ?? 0));
    setText("m-total-queries", String(ph.total_queries_24h ?? 0));
    setText("m-active-clients", String(ph.active_clients_24h ?? 0));
    setText("m-domains-listed", String(ph.domains_on_blocklists ?? 0));

    setText("m-cpu-pct", `${host.cpu_percent ?? 0}%`);
    setRing("ring-cpu", host.cpu_percent ?? 0);

    setText("m-ram-pct", `${host.ram_percent ?? 0}%`);
    setText("m-ram-text", `${host.ram_used_mb ?? 0} / ${host.ram_total_mb ?? 0} MB`);
    setRing("ring-ram", host.ram_percent ?? 0);

    setText("m-disk-pct", `${host.disk_percent ?? 0}%`);
    setText("m-disk-text", `${host.disk_used_gb ?? 0} / ${host.disk_total_gb ?? 0} GB`);
    setRing("ring-disk", host.disk_percent ?? 0);

    const tempEl = document.getElementById("m-cpu-temp");
    const tempRing = document.getElementById("ring-temp");
    const tempState = host.cpu_temp_state || "unknown";
    if (tempEl) {
      tempEl.textContent = host.cpu_temp_c !== null && host.cpu_temp_c !== undefined
        ? `${host.cpu_temp_c.toFixed(1)}°`
        : "N/A";
      tempEl.className = `mono ring-value temp-${tempState}`;
    }
    if (tempRing) {
      tempRing.setAttribute("class", `ring-progress ring-temp-${tempState}`);
      const tempPct = host.cpu_temp_c !== null && host.cpu_temp_c !== undefined
        ? (host.cpu_temp_c / 90.0) * 100
        : 0;
      setRing("ring-temp", tempPct);
    }

    setText("m-uptime", host.uptime_human || "0m");
    setText("m-iface", host.active_interface || "None");
    setText("m-link-speed", host.link_speed_mbps ? `${host.link_speed_mbps} Mbps` : "Wi-Fi / N/A");
    setText("m-down-kbps", `${(host.download_kbps ?? 0).toFixed(1)} KB/s`);
    setText("m-up-kbps", `${(host.upload_kbps ?? 0).toFixed(1)} KB/s`);
  }

  function initCharts(data) {
    if (typeof window.Chart === "undefined") {
      setText("dns-chart-note", "Chart.js bundle not found in static/vendor/chart.umd.min.js.");
      return;
    }

    const commonScales = {
      x: { ticks: { color: "#8ea2c6", maxTicksLimit: 8 }, grid: { color: "rgba(142, 162, 198, 0.07)" } },
      y: { beginAtZero: true, ticks: { color: "#8ea2c6" }, grid: { color: "rgba(142, 162, 198, 0.09)" } },
    };

    const dnsCanvas = document.getElementById("dns-history-chart");
    if (dnsCanvas) {
      const history = data.history || [];
      dnsChart = new window.Chart(dnsCanvas, {
        type: "line",
        data: {
          labels: history.map((b) => b.label),
          datasets: [
            {
              label: "Total Queries",
              data: history.map((b) => b.total),
              borderColor: "#1d6bff",
              backgroundColor: "rgba(29, 107, 255, 0.16)",
              fill: true,
              tension: 0.35,
            },
            {
              label: "Ads Blocked",
              data: history.map((b) => b.blocked),
              borderColor: "#ff1a8c",
              backgroundColor: "rgba(255, 26, 140, 0.18)",
              fill: true,
              tension: 0.35,
            },
          ],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          plugins: { legend: { labels: { color: "#eaf2ff" } } },
          scales: commonScales,
        },
      });
    }

    const trafficCanvas = document.getElementById("traffic-live-chart");
    if (trafficCanvas) {
      const points = data.traffic_history || [];
      trafficChart = new window.Chart(trafficCanvas, {
        type: "line",
        data: {
          labels: points.map((p) => p.label),
          datasets: [
            {
              label: "Download (KB/s)",
              data: points.map((p) => p.down),
              borderColor: "#09e0a3",
              backgroundColor: "rgba(9, 224, 163, 0.14)",
              pointRadius: 0,
              fill: true,
              tension: 0.35,
            },
            {
              label: "Upload (KB/s)",
              data: points.map((p) => p.up),
              borderColor: "#38b6ff",
              backgroundColor: "rgba(56, 182, 255, 0.12)",
              pointRadius: 0,
              fill: true,
              tension: 0.35,
            },
          ],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          animation: false,
          plugins: { legend: { labels: { color: "#eaf2ff" } } },
          scales: commonScales,
        },
      });
    }
  }

  function updateCharts(data) {
    if (dnsChart) {
      const history = data.history || [];
      dnsChart.data.labels = history.map((b) => b.label);
      dnsChart.data.datasets[0].data = history.map((b) => b.total);
      dnsChart.data.datasets[1].data = history.map((b) => b.blocked);
      dnsChart.update();
    }
    if (trafficChart) {
      const points = data.traffic_history || [];
      trafficChart.data.labels = points.map((p) => p.label);
      trafficChart.data.datasets[0].data = points.map((p) => p.down);
      trafficChart.data.datasets[1].data = points.map((p) => p.up);
      trafficChart.update();
    }
  }

  async function refresh() {
    if (document.hidden) return;
    try {
      const res = await fetch("/api/metrics", { cache: "no-store" });
      if (!res.ok) return;
      const fresh = await res.json();
      updateDom(fresh);
      updateCharts(fresh);
    } catch (_err) {
      // Ignore transient hiccups; next tick retries.
    }
  }

  updateDom(initial);
  initCharts(initial);
  const pollId = window.setInterval(refresh, 3000);

  if (window.BrawShell && typeof window.BrawShell.onCleanup === "function") {
    window.BrawShell.onCleanup(() => {
      window.clearInterval(pollId);
      if (dnsChart) {
        dnsChart.destroy();
        dnsChart = null;
      }
      if (trafficChart) {
        trafficChart.destroy();
        trafficChart = null;
      }
    });
  }
})();
