/* ************************************************************************** */
/*                                                                            */
/*                                                   ▒▓              ▓▒       */
/*   metrics.js                                     ▒▒ ▓▓▓        ▓▓▓ ▒▒      */
/*                                                  ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒      */
/*   By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█       */
/*                                                   ███████░░░░███████       */
/*   Created: 2026/12/23 22:24:19 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░      */
/*   Updated: 2026/12/23 22:24:24 by Mapache            ▒ ░██  ██░ ▒          */
/*                                                         ██████             */
/*                                                                            */
/* ************************************************************************** */

/* BRAW — Live Chart.js graphs & Raspberry Pi health poller */
(() => {
  const bootstrapEl = document.getElementById("metrics-initial-data");
  if (!bootstrapEl) return;

  const initial = JSON.parse(bootstrapEl.textContent || "{}");
  const MAX_TRAFFIC_POINTS = 20;
  const trafficLabels = [];
  const trafficDown = [];
  const trafficUp = [];

  let dnsChart = null;
  let trafficChart = null;

  function setText(id, value) {
    const el = document.getElementById(id);
    if (el) el.textContent = value;
  }

  function setBar(id, pct) {
    const el = document.getElementById(id);
    if (el) el.style.width = `${Math.max(0, Math.min(100, pct))}%`;
  }

  function updateDom(data) {
    const ph = data.pihole || {};
    const host = data.host || {};

    setText("m-percent-blocked", `${ph.percent_blocked_24h ?? 0}%`);
    setText("m-blocked-queries", String(ph.blocked_queries_24h ?? 0));
    setText("m-total-queries", String(ph.total_queries_24h ?? 0));
    setText("m-active-clients", String(ph.active_clients_24h ?? 0));
    setText("m-domains-listed", String(ph.domains_on_blocklists ?? 0));

    setText("m-cpu-pct", `${host.cpu_percent ?? 0}%`);
    setBar("m-cpu-bar", host.cpu_percent ?? 0);

    setText("m-ram-text", `${host.ram_used_mb ?? 0} / ${host.ram_total_mb ?? 0} MB (${host.ram_percent ?? 0}%)`);
    setBar("m-ram-bar", host.ram_percent ?? 0);

    setText("m-disk-text", `${host.disk_used_gb ?? 0} / ${host.disk_total_gb ?? 0} GB (${host.disk_percent ?? 0}%)`);
    setBar("m-disk-bar", host.disk_percent ?? 0);

    const tempEl = document.getElementById("m-cpu-temp");
    if (tempEl) {
      tempEl.textContent = host.cpu_temp_c !== null && host.cpu_temp_c !== undefined
        ? `${host.cpu_temp_c.toFixed(1)} °C`
        : "Not exposed";
      tempEl.className = `mono stat-value temp-${host.cpu_temp_state || "unknown"}`;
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
      x: { ticks: { color: "#8ea2c6" }, grid: { color: "rgba(142, 162, 198, 0.08)" } },
      y: { beginAtZero: true, ticks: { color: "#8ea2c6" }, grid: { color: "rgba(142, 162, 198, 0.1)" } },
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
      trafficChart = new window.Chart(trafficCanvas, {
        type: "line",
        data: {
          labels: trafficLabels,
          datasets: [
            {
              label: "Download (KB/s)",
              data: trafficDown,
              borderColor: "#09e0a3",
              backgroundColor: "rgba(9, 224, 163, 0.14)",
              fill: true,
              tension: 0.3,
            },
            {
              label: "Upload (KB/s)",
              data: trafficUp,
              borderColor: "#38b6ff",
              backgroundColor: "rgba(56, 182, 255, 0.12)",
              fill: true,
              tension: 0.3,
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

  function pushTrafficPoint(host) {
    const nowLabel = new Date().toLocaleTimeString([], { hour12: false });
    trafficLabels.push(nowLabel);
    trafficDown.push(host.download_kbps ?? 0);
    trafficUp.push(host.upload_kbps ?? 0);

    if (trafficLabels.length > MAX_TRAFFIC_POINTS) {
      trafficLabels.shift();
      trafficDown.shift();
      trafficUp.shift();
    }
    if (trafficChart) trafficChart.update();
  }

  function updateDnsChart(history) {
    if (!dnsChart) return;
    dnsChart.data.labels = history.map((b) => b.label);
    dnsChart.data.datasets[0].data = history.map((b) => b.total);
    dnsChart.data.datasets[1].data = history.map((b) => b.blocked);
    dnsChart.update();
  }

  async function refresh() {
    if (document.hidden) return;
    try {
      const res = await fetch("/api/metrics", { cache: "no-store" });
      if (!res.ok) return;
      const fresh = await res.json();
      updateDom(fresh);
      pushTrafficPoint(fresh.host || {});
      updateDnsChart(fresh.history || []);
    } catch (_err) {
      // Ignore transient network hiccups; next tick will retry.
    }
  }

  updateDom(initial);
  initCharts(initial);
  pushTrafficPoint(initial.host || {});
  window.setInterval(refresh, 3000);
})();
