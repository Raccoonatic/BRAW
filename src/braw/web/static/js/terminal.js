/* ************************************************************************** */
/*                                                                            */
/*                                                   ▒▓              ▓▒       */
/*   terminal.js                                    ▒▒ ▓▓▓        ▓▓▓ ▒▒      */
/*                                                  ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒      */
/*   By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█       */
/*                                                   ███████░░░░███████       */
/*   Created: 2026/12/23 23:18:02 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░      */
/*   Updated: 2026/12/25 16:07:18 by Mapache            ▒ ░██  ██░ ▒          */
/*                                                         ██████             */
/*                                                                            */
/* ************************************************************************** */

/* BRAW — xterm.js WebSocket client with FitAddon & 10-minute idle countdown */
(() => {
  const viewport = document.getElementById("braw-terminal-viewport");
  if (!viewport) return;

  const statusPill = document.getElementById("term-status-pill");
  const idleBadge = document.getElementById("term-idle-badge");
  const ticket = viewport.dataset.ticket || "";
  const idleLimit = Number(viewport.dataset.idleSeconds || "600");

  if (!ticket || typeof window.Terminal === "undefined") {
    viewport.textContent = "Terminal assets failed to load. Check static/vendor/xterm.js.";
    return;
  }

  const term = new window.Terminal({
    cursorBlink: true,
    fontFamily: 'ui-monospace, SFMono-Regular, Menlo, Consolas, monospace',
    fontSize: 14,
    theme: {
      background: "#040712",
      foreground: "#eaf2ff",
      cursor: "#09e0a3",
      selectionBackground: "rgba(56, 182, 255, 0.28)",
      black: "#081124",
      red: "#ff1a8c",
      green: "#00e676",
      yellow: "#ff8c1a",
      blue: "#1d6bff",
      magenta: "#9d7dff",
      cyan: "#38b6ff",
      white: "#eaf2ff",
    },
  });

  // xterm-addon-fit UMD exposes window.FitAddon.FitAddon in the browser.
  let fitAddon = null;
  const FitCtor = window.FitAddon && (window.FitAddon.FitAddon || window.FitAddon);
  if (typeof FitCtor === "function") {
    fitAddon = new FitCtor();
    term.loadAddon(fitAddon);
  }

  term.open(viewport);
  if (fitAddon) fitAddon.fit();
  term.focus();

  function copyToClipboard(text) {
    if (!text) return;
    if (navigator.clipboard && window.isSecureContext) {
      navigator.clipboard.writeText(text).catch(() => {});
      return;
    }
    // Plain-HTTP fallback (e.g., http://braw.local:8085) inside a user keydown event.
    const helper = document.createElement("textarea");
    helper.value = text;
    helper.setAttribute("readonly", "");
    helper.style.position = "fixed";
    helper.style.opacity = "0";
    document.body.appendChild(helper);
    helper.select();
    try {
      document.execCommand("copy");
    } catch (_) {
      // Ignore if browser blocks legacy copy.
    }
    document.body.removeChild(helper);
    term.focus();
  }

  term.attachCustomKeyEventHandler((ev) => {
    if (ev.type !== "keydown" || !(ev.ctrlKey || ev.metaKey) || ev.altKey) {
      return true;
    }
    const key = ev.key.toLowerCase();

    // Smart Ctrl+C: copy when text is selected; otherwise send normal ^C interrupt.
    if (key === "c" && term.hasSelection()) {
      copyToClipboard(term.getSelection());
      term.clearSelection();
      return false;
    }

    // Native Ctrl+V: let the browser trigger xterm's built-in paste handler over plain HTTP.
    if (key === "v" && !ev.shiftKey) {
      return false;
    }

    // Ctrl+Shift+V fallback when Clipboard API is available (HTTPS / localhost).
    if (key === "v" && ev.shiftKey) {
      if (navigator.clipboard && navigator.clipboard.readText) {
        navigator.clipboard.readText().then((clip) => {
          if (clip) term.paste(clip);
        }).catch(() => {});
      }
      return false;
    }

    return true;
  });

  const wsProto = window.location.protocol === "https:" ? "wss" : "ws";
  const socket = new WebSocket(`${wsProto}://${window.location.host}/ws/terminal/${encodeURIComponent(ticket)}`);

  let remainingSec = idleLimit;
  let idleTimer = null;

  function formatCountdown(sec) {
    const clamped = Math.max(0, sec);
    const mins = Math.floor(clamped / 60);
    const secs = clamped % 60;
    return `${String(mins).padStart(2, "0")}:${String(secs).padStart(2, "0")}`;
  }

  function updateIdleBadge() {
    if (!idleBadge) return;
    idleBadge.textContent = `Idle lock: ${formatCountdown(remainingSec)}`;
    idleBadge.classList.toggle("pill-warning", remainingSec <= 60 && remainingSec > 0);
  }

  function resetIdleClock() {
    remainingSec = idleLimit;
    updateIdleBadge();
  }

  function sendResize() {
    if (fitAddon) fitAddon.fit();
    if (socket.readyState === WebSocket.OPEN) {
      socket.send(JSON.stringify({ type: "resize", cols: term.cols, rows: term.rows }));
    }
  }

  function markDisconnected(label) {
    if (idleTimer !== null) {
      window.clearInterval(idleTimer);
      idleTimer = null;
    }
    if (statusPill) {
      statusPill.className = "pill pill-danger";
      statusPill.innerHTML = `<span class="pill-dot"></span>${label}`;
    }
  }

  socket.addEventListener("open", () => {
    sendResize();
    resetIdleClock();
    idleTimer = window.setInterval(() => {
      remainingSec -= 1;
      updateIdleBadge();
      if (remainingSec <= 0) {
        socket.close();
      }
    }, 1000);
  });

  socket.addEventListener("message", (event) => {
    term.write(typeof event.data === "string" ? event.data : "");
  });

  socket.addEventListener("close", () => {
    markDisconnected("Disconnected (Locked)");
  });

  socket.addEventListener("error", () => {
    markDisconnected("Connection Error");
  });

  term.onData((data) => {
    if (socket.readyState === WebSocket.OPEN) {
      resetIdleClock();
      socket.send(JSON.stringify({ type: "input", data }));
    }
  });

  let resizeFrame = null;
  function scheduleResize() {
    if (resizeFrame !== null) return;
    resizeFrame = window.requestAnimationFrame(() => {
      resizeFrame = null;
      sendResize();
    });
  }

  let observer = null;
  if (typeof window.ResizeObserver === "function") {
    observer = new window.ResizeObserver(scheduleResize);
    observer.observe(viewport);
  }

  const handleBeforeUnload = () => {
    if (socket.readyState === WebSocket.OPEN) socket.close();
  };

  window.addEventListener("resize", scheduleResize);
  window.addEventListener("beforeunload", handleBeforeUnload);

  if (window.BrawShell && typeof window.BrawShell.onCleanup === "function") {
    window.BrawShell.onCleanup(() => {
      if (idleTimer !== null) {
        window.clearInterval(idleTimer);
        idleTimer = null;
      }
      if (observer) observer.disconnect();
      window.removeEventListener("resize", scheduleResize);
      window.removeEventListener("beforeunload", handleBeforeUnload);
      if (socket.readyState === WebSocket.OPEN || socket.readyState === WebSocket.CONNECTING) {
        socket.close();
      }
      term.dispose();
    });
  }
})();
