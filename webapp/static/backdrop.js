/* Animated neon backdrop: a slow-drifting perspective grid + floating glow orbs.
 * Pure decoration, behind everything, pointer-events: none. Respects
 * prefers-reduced-motion (falls back to a static draw). */
(function () {
  "use strict";
  const canvas = document.getElementById("bg");
  if (!canvas) return;
  const g = canvas.getContext("2d");
  const reduce = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  let W = 0, H = 0, dpr = 1, t = 0, raf = 0;
  const orbs = [];

  function theme() {
    const cs = getComputedStyle(document.documentElement);
    return {
      grid: cs.getPropertyValue("--bg-grid").trim() || "rgba(0,255,210,0.07)",
      a: cs.getPropertyValue("--accent").trim() || "#19f5c8",
      b: cs.getPropertyValue("--accent-2").trim() || "#b06bff",
      c: cs.getPropertyValue("--accent-3").trim() || "#2dd4ff",
      dark: !document.documentElement.getAttribute("data-theme") ||
            document.documentElement.getAttribute("data-theme") === "dark",
    };
  }

  function resize() {
    dpr = Math.min(window.devicePixelRatio || 1, 2);
    W = canvas.clientWidth; H = canvas.clientHeight;
    canvas.width = Math.round(W * dpr);
    canvas.height = Math.round(H * dpr);
    g.setTransform(dpr, 0, 0, dpr, 0, 0);
  }

  function makeOrbs() {
    const th = theme();
    const cols = [th.a, th.b, th.c];
    orbs.length = 0;
    for (let i = 0; i < 5; i++) {
      orbs.push({
        x: Math.random(), y: Math.random(),
        r: 160 + Math.random() * 220,
        vx: (Math.random() - 0.5) * 0.02, vy: (Math.random() - 0.5) * 0.02,
        hue: cols[i % cols.length],
      });
    }
  }

  function draw() {
    const th = theme();
    g.clearRect(0, 0, W, H);

    // glow orbs
    g.globalCompositeOperation = "lighter";
    for (const o of orbs) {
      const cx = o.x * W, cy = o.y * H;
      const grad = g.createRadialGradient(cx, cy, 0, cx, cy, o.r);
      grad.addColorStop(0, hexA(o.hue, th.dark ? 0.22 : 0.12));
      grad.addColorStop(1, hexA(o.hue, 0));
      g.fillStyle = grad;
      g.beginPath();
      g.arc(cx, cy, o.r, 0, Math.PI * 2);
      g.fill();
    }
    g.globalCompositeOperation = "source-over";

    // perspective grid in the lower portion, scrolling toward the viewer
    const horizon = H * 0.62;
    g.strokeStyle = th.grid;
    g.lineWidth = 1;
    // horizontal lines receding to the horizon
    const rows = 22;
    for (let i = 0; i < rows; i++) {
      const p = ((i + (t * 0.06) % 1)) / rows;      // 0..1 as it scrolls
      const y = horizon + Math.pow(p, 2.4) * (H - horizon);
      if (y > H) continue;
      g.globalAlpha = 0.25 + 0.75 * p;
      g.beginPath();
      g.moveTo(0, y);
      g.lineTo(W, y);
      g.stroke();
    }
    // vanishing vertical lines
    const vx = W / 2;
    const cols = 24;
    for (let i = 0; i <= cols; i++) {
      const fx = (i / cols - 0.5) * 2;               // -1..1
      g.globalAlpha = 0.35;
      g.beginPath();
      g.moveTo(vx + fx * 90, horizon);
      g.lineTo(vx + fx * W * 1.4, H);
      g.stroke();
    }
    g.globalAlpha = 1;
  }

  function hexA(hex, a) {
    const m = /^#?([0-9a-f]{6})$/i.exec(hex.trim());
    if (!m) return hex;
    const n = parseInt(m[1], 16);
    return `rgba(${n >> 16},${(n >> 8) & 255},${n & 255},${a})`;
  }

  function frame() {
    t += 0.016;
    for (const o of orbs) {
      o.x += o.vx * 0.016; o.y += o.vy * 0.016;
      if (o.x < -0.2 || o.x > 1.2) o.vx *= -1;
      if (o.y < -0.2 || o.y > 1.2) o.vy *= -1;
    }
    draw();
    raf = requestAnimationFrame(frame);
  }

  function start() {
    resize();
    makeOrbs();
    if (reduce) { draw(); return; }
    cancelAnimationFrame(raf);
    raf = requestAnimationFrame(frame);
  }

  window.addEventListener("resize", () => { resize(); if (reduce) draw(); });
  // recolour when the theme toggles
  const mo = new MutationObserver(() => { makeOrbs(); if (reduce) draw(); });
  mo.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
  start();
})();
