/* Lesson 2 - OFDM: symbols with a cyclic prefix, an echo, and what the receiver hears. */
(function () {
  "use strict";
  const { draw: D, U, phy } = Anim;
  const cx = phy.cx;

  const K = 12;                 // subcarriers shown
  const PX = 175;               // px per useful symbol length
  const X_NOW = 772;            // "now" is the right edge of the time lanes
  const X_LEFT = 120;
  const LANES = [{ y: 42, label: "Direct signal" }, { y: 104, label: "Echo (arrives later)" }];
  const LANE_H = 42;
  const WIN_Y = 168;
  const U_PER_S = 0.22;         // symbols-worth of time per second at 1x
  const SYM_COLORS = 6;

  Anim.register("02_ofdm", {
    title: "OFDM and the cyclic prefix",
    intro: "Each block is one OFDM symbol: 12 subcarriers sent at once (the wiggly line is their sum). The dark " +
      "part at the front is the **cyclic prefix**: a copy of the symbol's end. Below it, an **echo** of the same " +
      "signal arrives later. The receiver only listens inside the bracket. If the echo of the **previous** symbol " +
      "reaches into the bracket (red), the symbols get mixed up.",
    width: 800,
    height: 450,
    speeds: [0.25, 0.5, 1, 2, 4],
    controls: [
      { key: "cp", type: "range", label: "Cyclic prefix length", min: 0, max: 30, step: 1, value: 7, unit: "% of symbol",
        help: "5G's normal CP is about 7%." },
      { key: "delay", type: "range", label: "Echo delay", min: 0, max: 40, step: 1, value: 5, unit: "% of symbol" },
      { key: "echo", type: "range", label: "Echo strength", min: 0, max: 95, step: 5, value: 60, unit: "%" },
      { key: "qm", type: "select", label: "Modulation", value: 4, options: [[2, "QPSK (2 bits)"], [4, "16QAM (4 bits)"], [6, "64QAM (6 bits)"]] },
      { key: "cfo", type: "range", label: "Frequency error (e.g. Doppler)", min: 0, max: 30, step: 1, value: 0, unit: "% of spacing" },
      { key: "noise", type: "check", label: "Add some noise (SNR 25 dB)", value: false },
      { type: "button", label: "5G normal CP (7%)", action: "cp7" },
      { type: "button", label: "Echo just past the CP", action: "past" },
      { type: "button", label: "Remove the CP", action: "nocp" },
    ],

    create(api) {
      const p = api.p;
      const rnd = api.rng(8);
      let X = [], waves = [], t = 0, done = -1, points = [], lastH = null, lastEvm = null, evms = [], errs = [];
      let flash = null, lastState = null;

      const cp = () => p.cp / 100, delay = () => p.delay / 100, P = () => 1 + cp();
      const echo = () => [0, p.echo / 100];           // 90 degrees phase so it visibly changes the shape

      function ensure(n) {
        const pts = phy.qamPoints(p.qm);
        while (X.length <= n) {
          const sym = [];
          for (let k = 0; k < K; k++) sym.push(pts[rnd.int(pts.length)]);
          X.push(sym);
          waves.push(null);
        }
      }
      function wave(i) {
        if (waves[i] && waves[i].cp === p.cp) return waves[i].v;
        const n = 90, v = new Float32Array(n + 1);
        for (let j = 0; j <= n; j++) v[j] = phy.ofdmTx(X[i], -cp() + (j / n) * P())[0];
        waves[i] = { cp: p.cp, v };
        return v;
      }
      function restart(keepTime) {
        X = []; waves = []; points = []; evms = []; errs = [];
        if (!keepTime) t = 0;
        done = Math.floor((t - cp() - 1) / P());
        lastH = null; lastEvm = null;
      }

      function decide(z) {
        const pts = phy.qamPoints(p.qm);
        let best = 0, bd = Infinity;
        pts.forEach((q, j) => { const d = cx.abs2([z[0] - q[0], z[1] - q[1]]); if (d < bd) { bd = d; best = j; } });
        return pts[best];
      }

      function process(i) {
        ensure(i + 1);
        const noise = p.noise ? Math.sqrt(64 / phy.dbToLin(25)) : 0;
        const r = phy.ofdmReceive(X, i, cp(), delay(), echo(), p.cfo / 100, 64, noise, rnd);
        lastH = r.H;
        const e = phy.evm(r.Z, X[i]);
        let wrong = 0;
        r.Z.forEach((z, k) => {
          const d = decide(z);
          const bad = Math.abs(d[0] - X[i][k][0]) > 1e-9 || Math.abs(d[1] - X[i][k][1]) > 1e-9;
          if (bad) wrong++;
          points.push({ z, ref: X[i][k], bad, born: t });
        });
        if (points.length > 12 * 14) points.splice(0, points.length - 12 * 14);
        if (i > 0) {
          lastEvm = e;
          evms.push(e); errs.push(wrong / K);
          if (evms.length > 20) { evms.shift(); errs.shift(); }
        }
        const leak = Math.max(0, Math.min(1, delay() - cp()));
        const state = p.echo === 0 ? "none" : leak > 0 ? "leak" : "ok";
        if (state !== lastState && i > 0) {
          if (state === "leak") api.log(`Symbol ${i}: the echo is longer than the CP, **${Math.round(leak * 100)}%** of the window hears the previous symbol`, "bad");
          else if (state === "ok") api.log(`Symbol ${i}: the echo fits inside the CP, symbols decode cleanly`, "good");
          lastState = state;
        }
        if (wrong) api.log(`Symbol ${i}: **${wrong} of ${K}** subcarriers decoded wrongly`, "warn");
        flash = { i, until: t + 0.35 };
      }

      function update(dt) {
        t += dt * U_PER_S;
        ensure(Math.ceil(t / P()) + 2);
        // a symbol can be decoded once its listening window has fully arrived
        while ((done + 1) * P() + cp() + 1 <= t) { done++; process(done); }
        report();
      }

      function report() {
        const leak = Math.max(0, Math.min(1, delay() - cp()));
        const us = delay() * phy.ofdmUsefulUs(1), cpUs = cp() * phy.ofdmUsefulUs(1);
        let s;
        if (p.echo === 0) s = "There is no echo, so each window only hears its own symbol: the points land on the grid.";
        else if (leak === 0) {
          s = `The echo arrives **${(us).toFixed(2)} µs** late (at 30 kHz), but the CP is **${cpUs.toFixed(2)} µs** long. ` +
            "The tail of the previous symbol's echo ends **inside the CP**, which the receiver throws away. " +
            "The window only hears this symbol plus a delayed copy of itself, and the equaliser removes that copy exactly.";
        } else {
          s = `The echo is **longer than the CP** (${us.toFixed(2)} µs vs ${cpUs.toFixed(2)} µs). For the first **${Math.round(leak * 100)}%** ` +
            "of the window the receiver hears the echo of the **previous** symbol (red). That cannot be undone, so the points " +
            "spread out and some are decided wrongly.";
        }
        if (p.cfo > 0) s += ` The ${p.cfo}% frequency error makes the subcarriers leak into each other too.`;
        if (p.noise) s += " Noise adds a small random spread.";
        api.caption(s);
        const meanEvm = evms.length ? evms.reduce((a, b) => a + b, 0) / evms.length : null;
        const meanErr = errs.length ? errs.reduce((a, b) => a + b, 0) / errs.length : null;
        api.stats([
          ["CP length at 30 kHz", `${cpUs.toFixed(2)} µs (${phy.echoPathM(cpUs).toFixed(0)} m of extra path)`],
          ["Echo delay at 30 kHz", `${us.toFixed(2)} µs (${phy.echoPathM(us).toFixed(0)} m longer path)`],
          ["Window hearing the previous symbol", `${Math.round(leak * 100)}%`],
          ["Error (EVM), last symbols", meanEvm === null ? "measuring\u2026" : meanEvm < 1e-6 ? "0% (perfect)" : U.pct(meanEvm, 1)],
          ["Wrongly decoded subcarriers", meanErr === null ? "measuring\u2026" : U.pct(meanErr, 1)],
          ["Air time spent on the CP", U.pct(phy.cpOverhead(cp()), 1)],
        ]);
      }

      const xOf = (time) => X_NOW - (t - time) * PX;

      function drawLanes(g) {
        const th = api.theme, per = P();
        D.text(g, "time \u2192", X_NOW, 24, { size: 10, color: th.muted, align: "right" });
        LANES.forEach((ln, li) => D.text(g, ln.label, 12, ln.y + LANE_H / 2 + 4, { size: 11, weight: 700, color: li ? th.muted : th.text }));
        D.text(g, "Receiver listens", 12, WIN_Y + 14, { size: 11, weight: 700, color: th.text });
        const i0 = Math.max(0, Math.floor((t - (X_NOW - X_LEFT) / PX - 0.5) / per)), i1 = Math.floor(t / per);
        ensure(i1 + 1);
        g.save();
        g.beginPath();
        g.rect(X_LEFT, 30, X_NOW - X_LEFT, WIN_Y + 30);
        g.clip();
        for (let li = 0; li < 2; li++) {
          const shift = li ? delay() : 0, amp = li ? p.echo / 100 : 1, y = LANES[li].y;
          if (li && p.echo === 0) continue;
          for (let i = i0; i <= i1 + 1; i++) {
            const start = i * per + shift, xs = xOf(start), xe = xOf(Math.min(start + per, t));
            if (start > t) continue;
            const c = th.c[i % SYM_COLORS];
            g.fillStyle = D.alpha(c, li ? 0.12 : 0.18);
            g.fillRect(xs, y, xe - xs, LANE_H);
            const xcp = xOf(Math.min(start + cp(), t));
            g.fillStyle = D.alpha(c, li ? 0.25 : 0.42);
            g.fillRect(xs, y, xcp - xs, LANE_H);
            D.line(g, xs, y, xs, y + LANE_H, D.alpha(c, 0.9), 1.5);
            // waveform
            const v = wave(i), n = v.length - 1;
            g.beginPath();
            let first = true;
            for (let j = 0; j <= n; j++) {
              const tt = start + (j / n) * per;
              if (tt > t) break;
              const x = xOf(tt), yy = y + LANE_H / 2 - (v[j] / 4.2) * (LANE_H / 2) * amp;
              if (first) { g.moveTo(x, yy); first = false; } else g.lineTo(x, yy);
            }
            g.strokeStyle = D.alpha(c, li ? 0.7 : 1);
            g.lineWidth = 1.4;
            g.stroke();
            if (!li && xe - xs > 60 && cp() > 0) D.text(g, "CP", (xs + xcp) / 2, y - 3, { size: 9.5, weight: 700, color: c, align: "center" });
            if (!li && xe - xs > 60) D.text(g, `symbol ${i}`, xcp + 6, y + 12, { size: 10, weight: 700, color: c });
          }
        }
        // listening windows
        for (let i = i0; i <= i1; i++) {
          const w0 = i * per + cp(), w1 = w0 + 1;
          if (w0 > t) continue;
          const xa = xOf(w0), xb = xOf(Math.min(w1, t)), y = WIN_Y;
          const c = th.c[i % SYM_COLORS];
          const leak = p.echo > 0 && i > 0 ? Math.max(0, Math.min(1, delay() - cp())) : 0;
          g.fillStyle = D.alpha(c, 0.3);
          g.fillRect(xa, y, xb - xa, 18);
          if (leak > 0) {
            const xl = xOf(Math.min(w0 + leak, t));
            g.fillStyle = D.alpha(th.bad, 0.75);
            g.fillRect(xa, y, xl - xa, 18);
            g.fillStyle = D.alpha(th.bad, 0.12);
            g.fillRect(xa, LANES[0].y, xl - xa, WIN_Y - LANES[0].y);
          }
          D.line(g, xa, y - 4, xa, y + 22, th.text, 1.5);
          if (w1 <= t) D.line(g, xOf(w1), y - 4, xOf(w1), y + 22, th.text, 1.5);
          const lit = flash && flash.i === i && t < flash.until;
          if (lit) { g.strokeStyle = th.accent; g.lineWidth = 3; g.strokeRect(xa, y - 2, xOf(w1) - xa, 22); }
          if (xb - xa > 70) D.text(g, leak > 0 ? "previous symbol leaks in!" : "only this symbol", (xa + xb) / 2, y + 13,
            { size: 10, weight: 700, color: leak > 0 ? "#fff" : th.text, align: "center" });
        }
        g.restore();
        // "copy" arrow on the newest complete direct-path symbol
        const ic = Math.floor((t - per) / per);
        if (ic >= 0 && cp() > 0.02) {
          const s0 = ic * per, xa = xOf(s0 + cp() / 2), xb = xOf(s0 + per - cp() / 2), y = LANES[0].y - 2;
          if (xa > X_LEFT) {
            g.beginPath();
            g.moveTo(xb, y);
            g.quadraticCurveTo((xa + xb) / 2, y - 16, xa, y);
            g.strokeStyle = th.muted; g.lineWidth = 1.2; g.setLineDash([3, 3]); g.stroke(); g.setLineDash([]);
            D.arrow(g, xa + 6, y - 3, xa, y, th.muted, 1.2, 6);
            D.label(g, "copy of the end", (xa + xb) / 2, y - 13, { size: 9.5, color: th.muted, bg: th.bg });
          }
        }
        D.line(g, X_NOW, 30, X_NOW, WIN_Y + 26, th.text, 1.5);
        D.text(g, "now", X_NOW, WIN_Y + 38, { size: 10, color: th.text, align: "center" });
      }

      function drawConstellation(g) {
        const th = api.theme, cx0 = 128, cy0 = 330, half = 100, sc = half / 1.45;
        D.text(g, `Received points (${p.qm === 2 ? "QPSK" : p.qm === 4 ? "16QAM" : "64QAM"})`, cx0 - half, cy0 - half - 8, { size: 12, weight: 700, color: th.text });
        g.fillStyle = th.code;
        g.fillRect(cx0 - half, cy0 - half, 2 * half, 2 * half);
        g.save();
        g.beginPath(); g.rect(cx0 - half, cy0 - half, 2 * half, 2 * half); g.clip();
        for (const q of points) {
          const age = U.clamp((t - q.born) / 3, 0, 1);
          D.circle(g, cx0 + q.z[0] * sc, cy0 - q.z[1] * sc, q.bad ? 3 : 2.4, D.alpha(q.bad ? th.bad : th.accent, 0.95 - 0.6 * age));
        }
        g.restore();
        for (const q of phy.qamPoints(p.qm)) {
          const x = cx0 + q[0] * sc, y = cy0 - q[1] * sc;
          D.line(g, x - 3.5, y, x + 3.5, y, th.text, 1.4);
          D.line(g, x, y - 3.5, x, y + 3.5, th.text, 1.4);
        }
        D.text(g, "+ ideal   \u25cf received   \u25cf decided wrongly", cx0 - half, cy0 + half + 13, { size: 10, color: th.muted });
      }

      function drawChannel(g) {
        const th = api.theme, x0 = 262, y0 = 232, w = 270, hgt = 150;
        D.text(g, "What the echo does to each subcarrier", x0, y0 - 2, { size: 12, weight: 700, color: th.text });
        const P2 = D.plot({ x: x0 + 26, y: y0 + 12, w: w - 26, h: hgt }, 0, K, 0, 2);
        D.axes(g, P2, th, { yticks: [0, 1, 2], yfmt: (v) => `${v}\u00d7` });
        const bw = (w - 26) / K;
        for (let k = 0; k < K; k++) {
          const mag = lastH ? Math.sqrt(cx.abs2(lastH[k])) : 1;
          const x = P2.x(k) + 3;
          g.fillStyle = D.alpha(th.c[0], 0.7);
          g.fillRect(x, P2.y(mag), bw - 6, P2.y(0) - P2.y(mag));
          D.text(g, String(k + 1), x + (bw - 6) / 2, P2.y(0) + 12, { size: 9, color: th.muted, align: "center" });
        }
        D.line(g, P2.r.x, P2.y(1), P2.r.x + P2.r.w, P2.y(1), th.good, 2, [5, 3]);
        D.text(g, "subcarrier", x0 + w, P2.y(0) + 24, { size: 10, color: th.muted, align: "right" });
        D.text(g, "bars = strength after the echo; the equaliser", x0, y0 + hgt + 46, { size: 10, color: th.muted });
        D.text(g, "scales each one back to 1\u00d7 (green line)", x0, y0 + hgt + 59, { size: 10, color: th.muted });
      }

      function drawVerdict(g) {
        const th = api.theme, x0 = 562, y0 = 232, w = 222;
        const leak = p.echo > 0 ? Math.max(0, Math.min(1, delay() - cp())) : 0;
        D.text(g, "Inside one listening window", x0, y0 - 2, { size: 12, weight: 700, color: th.text });
        g.fillStyle = D.alpha(th.c[1], 0.6);
        g.fillRect(x0, y0 + 14, w * (1 - leak), 22);
        g.fillStyle = th.bad;
        g.fillRect(x0 + w * (1 - leak), y0 + 14, w * leak, 22);
        D.text(g, `this symbol ${Math.round((1 - leak) * 100)}%`, x0, y0 + 52, { size: 10.5, color: th.text });
        D.text(g, `previous symbol ${Math.round(leak * 100)}%`, x0 + w, y0 + 52, { size: 10.5, color: leak ? th.bad : th.muted, align: "right" });
        // CP vs echo ruler
        const y = y0 + 84, sc = w / 0.4;
        D.text(g, "CP vs echo delay", x0, y, { size: 11, weight: 700, color: th.text });
        g.fillStyle = D.alpha(th.text, 0.25);
        g.fillRect(x0, y + 8, sc * cp(), 12);
        D.text(g, "CP", x0 + 3, y + 18, { size: 9.5, weight: 700, color: th.text });
        g.fillStyle = D.alpha(leak ? th.bad : th.good, 0.85);
        g.fillRect(x0, y + 24, sc * Math.min(delay(), 0.4), 12);
        D.text(g, "echo", x0 + 3, y + 34, { size: 9.5, weight: 700, color: "#fff" });
        const ok = leak === 0 && p.cfo === 0;
        const msg = p.echo === 0 && p.cfo === 0 ? "No echo: clean" : ok ? "\u2713 Echo fits in the CP" : leak ? "\u2717 Echo longer than the CP" : "\u2717 Frequency error";
        D.label(g, msg, x0 + w / 2, y + 66, { size: 13, color: "#fff", bg: ok ? th.good : th.bad });
        if (lastEvm !== null) D.text(g, `error (EVM) of the last symbol: ${lastEvm < 1e-6 ? "0%" : U.pct(lastEvm, 1)}`, x0, y + 98, { size: 10.5, color: th.text });
      }

      ensure(4);
      t = 3.2 * P();                 // start with three symbols already on screen
      update(0);
      report();
      return {
        update,
        draw(g) { drawLanes(g); drawConstellation(g); drawChannel(g); drawVerdict(g); },
        step() { const target = (done + 1) * P() + cp() + 1; t = Math.max(t, target); update(0); },
        onChange(key) {
          if (key === "qm") { restart(true); api.log(`Modulation changed`); }
          else if (key === "cp") { restart(true); }
          else { points = []; evms = []; errs = []; }
          report();
        },
        action(name) {
          if (name === "cp7") api.set("cp", 7);
          if (name === "past") api.set("delay", Math.min(40, p.cp + 4));
          if (name === "nocp") api.set("cp", 0);
          report();
        },
        clock: () => `symbol ${Math.max(done, 0)} \u00b7 slow motion: one 33 µs symbol takes about ${(1 / U_PER_S).toFixed(1)} s`,
      };
    },
  });
})();
