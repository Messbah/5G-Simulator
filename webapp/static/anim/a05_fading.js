/* Lesson 5 - fading: many waves add up as rotating arrows (phasors). */
(function () {
  "use strict";
  const { draw: D, U, phy } = Anim;

  const PHONE = { x: 200, y: 178 };
  const TOWER = { x: 48, y: 84 };
  const PH = { cx: 497, cy: 162, s: 55 };
  const TR = { x: 52, y: 322, w: 728, h: 100 };
  const WIN = 120;          // ms shown in the trace
  const SAMPLE = 0.05;      // ms between trace samples
  const MS_PER_S = 25;      // simulated ms per real second at 1x

  Anim.register("05_fading", {
    title: "Why the signal flickers",
    intro: "The phone (centre left) gets copies of the signal bouncing off objects around it. Each copy is an " +
      "**arrow** in the middle panel: its length is the copy's strength, its angle its phase. The phone receives " +
      "the **sum** (black arrow). As the phone moves, the arrows turn at different speeds, so sometimes they line " +
      "up and sometimes they cancel: a **deep fade**.",
    width: 800,
    height: 450,
    log: false,
    controls: [
      { key: "v", type: "range", label: "Phone speed", min: 0, max: 200, step: 1, value: 30, unit: "km/h" },
      { key: "f", type: "select", label: "Carrier frequency", value: 3.5, options: [
        [0.7, "0.7 GHz"], [3.5, "3.5 GHz"], [28, "28 GHz"]] },
      { key: "n", type: "range", label: "Reflected paths", min: 2, max: 16, step: 1, value: 8 },
      { key: "los", type: "check", label: "Direct line of sight to the tower", value: false },
      { key: "k", type: "range", label: "Line-of-sight strength (K-factor)", min: -5, max: 15, step: 1, value: 6, unit: "dB",
        help: "Only used with line of sight. Higher = the direct wave dominates." },
      { type: "button", label: "New surroundings", action: "reseed" },
    ],

    create(api) {
      const p = api.p;
      let seed = 3;
      let paths = [], t = 0, vis = 0, stripes = 0, acc = 0;
      const buf = new Float32Array(Math.round(WIN / SAMPLE));
      let head = 0, filled = 0, level = 0;
      let below = false, fades = 0, belowTime = 0, total = 0;

      function build() {
        const r = api.rng(seed);
        paths = [];
        const n = p.n;
        let sum2 = 0;
        for (let i = 0; i < n; i++) {
          const ang = (i / n) * 2 * Math.PI + r.range(-0.3, 0.3);
          const dist = r.range(78, 128);
          const b = r.range(0.55, 1.45);
          sum2 += b * b;
          paths.push({ x: PHONE.x + dist * Math.cos(ang), y: PHONE.y + dist * Math.sin(ang) * 0.82,
                       b, phase0: r.range(0, 2 * Math.PI), color: api.theme.c[i % api.theme.c.length] });
        }
        const k = phy.dbToLin(p.k);
        const pScat = p.los ? 1 / (k + 1) : 1;
        for (const q of paths) {
          q.a = q.b * Math.sqrt(pScat / sum2);
          const dx = q.x - PHONE.x, dy = q.y - PHONE.y;
          q.cos = dx / Math.hypot(dx, dy);
        }
        const dx = TOWER.x - PHONE.x, dy = TOWER.y - 40 - PHONE.y;
        paths.los = p.los ? { a: Math.sqrt(k / (k + 1)), cos: dx / Math.hypot(dx, dy), phase0: 0 } : null;
        head = 0; filled = 0; fades = 0; belowTime = 0; total = 0; below = false;
      }

      const fd = () => phy.dopplerHz(p.v, p.f);
      function phasors(tMs) {
        const w = 2 * Math.PI * fd() * (tMs / 1000);
        const list = paths.map((q) => ({ a: q.a, ph: q.phase0 + w * q.cos, color: q.color }));
        if (paths.los) list.unshift({ a: paths.los.a, ph: w * paths.los.cos, color: api.theme.text, los: true });
        return list;
      }
      function powerDb(tMs) {
        let re = 0, im = 0;
        for (const q of phasors(tMs)) { re += q.a * Math.cos(q.ph); im += q.a * Math.sin(q.ph); }
        return phy.linToDb(re * re + im * im);
      }

      function update(dt) {
        const dms = dt * MS_PER_S;
        vis += dt;
        stripes = (stripes + dt * Math.min(p.v, 150) * 1.1) % 40;
        acc += dms;
        while (acc >= SAMPLE) {
          acc -= SAMPLE;
          t += SAMPLE;
          level = powerDb(t);
          buf[head] = level;
          head = (head + 1) % buf.length;
          filled = Math.min(filled + 1, buf.length);
          total += SAMPLE;
          if (level < -10) {
            belowTime += SAMPLE;
            if (!below) fades++;
            below = true;
          } else if (level > -8) below = false;
        }
        report();
      }

      function report() {
        const f = fd(), lam = phy.wavelengthM(p.f) * 100;
        const halfMs = p.v > 0 ? ((lam / 200) / (p.v / 3.6)) * 1000 : Infinity;
        let s;
        if (level < -10) s = `**Deep fade:** the waves arrive out of step and almost cancel. The signal is **${U.num(level, 1)} dB** below average right now. `;
        else if (level > 3) s = `The waves line up and add: the signal is **${U.signed(level, 1)} dB** above average. `;
        else s = `The signal is ${U.signed(level, 1)} dB from its average. `;
        if (p.v === 0) s += "The phone is not moving, so the arrows stand still. A phone parked in a fade stays in it.";
        else s += `At ${p.v} km/h the phone moves half a wavelength (${(lam / 2).toFixed(1)} cm) every **${U.ms(halfMs)}**, ` +
          "so a new fade can appear that often. Faster phone or higher frequency = faster fading.";
        if (p.los) s += ` The black arrow is the direct wave: with K = ${p.k} dB it keeps the sum from collapsing.`;
        api.caption(s);
        const coh = phy.coherenceMs(f);
        api.stats([
          ["Doppler shift", `${f.toFixed(1)} Hz`],
          ["Coherence time", Number.isFinite(coh) ? U.ms(coh) : "unlimited (not moving)"],
          ["Wavelength", `${lam.toFixed(1)} cm`],
          ["Signal now", `${U.num(level, 1)} dB vs average`],
          ["Time in deep fade (< \u221210 dB)", total >= 200 ? U.pct(belowTime / total) : "measuring\u2026"],
          ["Deep fades per second", total >= 200 ? (fades / (total / 1000)).toFixed(0) : "measuring\u2026"],
        ]);
      }

      function drawScene(g) {
        const th = api.theme;
        D.text(g, "The street (phone moving \u2192)", 12, 20, { size: 12, weight: 700, color: th.text });
        g.save();
        g.beginPath();
        g.rect(10, 28, 380, 262);
        g.clip();
        g.fillStyle = D.alpha(th.muted, 0.12);
        g.fillRect(10, PHONE.y - 18, 380, 36);
        for (let x = -stripes; x < 400; x += 40) D.line(g, 10 + x, PHONE.y, 10 + x + 20, PHONE.y, D.alpha(th.muted, 0.6), 2);
        for (const [i, q] of paths.entries()) {
          D.line(g, q.x, q.y, PHONE.x, PHONE.y, D.alpha(q.color, 0.45), 1.5);
          const prog = (vis * 0.7 + i * 0.137) % 1;
          D.circle(g, U.lerp(q.x, PHONE.x, prog), U.lerp(q.y, PHONE.y, prog), 2.6, q.color);
          g.fillStyle = D.alpha(q.color, 0.85);
          g.fillRect(q.x - 6, q.y - 6, 12, 12);
        }
        if (paths.los) {
          D.line(g, TOWER.x, TOWER.y - 40, PHONE.x, PHONE.y, th.text, 2.5);
          const prog = (vis * 0.7) % 1;
          D.circle(g, U.lerp(TOWER.x, PHONE.x, prog), U.lerp(TOWER.y - 40, PHONE.y, prog), 3, th.text);
        }
        D.tower(g, TOWER.x, TOWER.y, 0.9, paths.los ? th.text : D.alpha(th.muted, 0.6));
        D.phone(g, PHONE.x, PHONE.y, 1.25, level < -10 ? th.bad : th.accent);
        D.arrow(g, PHONE.x + 14, PHONE.y + 26, PHONE.x + 44, PHONE.y + 26, th.text, 1.5, 6);
        D.text(g, `${p.v} km/h`, PHONE.x + 48, PHONE.y + 30, { size: 11, color: th.text });
        g.restore();
        D.text(g, paths.los ? "squares = reflecting objects, black line = direct path" : "squares = reflecting objects (no direct path)",
          12, 298, { size: 10, color: th.muted });
      }

      function drawPhasors(g) {
        const th = api.theme;
        D.text(g, "Adding the waves", 402, 20, { size: 12, weight: 700, color: th.text });
        g.save();
        g.beginPath();
        g.rect(400, 28, 196, 262);
        g.clip();
        D.circle(g, PH.cx, PH.cy, PH.s, null, D.alpha(th.muted, 0.5), 1);
        D.circle(g, PH.cx, PH.cy, PH.s * Math.sqrt(0.1), null, D.alpha(th.bad, 0.5), 1);
        let x = PH.cx, y = PH.cy;
        for (const q of phasors(t)) {
          const nx = x + q.a * PH.s * Math.cos(q.ph), ny = y - q.a * PH.s * Math.sin(q.ph);
          D.arrow(g, x, y, nx, ny, q.color, q.los ? 3 : 2, 6);
          x = nx; y = ny;
        }
        D.arrow(g, PH.cx, PH.cy, x, y, level < -10 ? th.bad : th.text, 3.5, 10);
        D.circle(g, PH.cx, PH.cy, 2.5, th.text);
        g.restore();
        D.text(g, "grey circle = average strength", 402, 280, { size: 10, color: th.muted });
        D.text(g, "red circle = deep fade (\u221210 dB)", 402, 294, { size: 10, color: th.bad });
      }

      function drawMeter(g) {
        const th = api.theme;
        const P = D.plot({ x: 650, y: 46, w: 34, h: 220 }, 0, 1, -30, 10);
        D.text(g, "Signal now", 615, 20, { size: 12, weight: 700, color: th.text });
        g.fillStyle = D.alpha(th.muted, 0.15);
        g.fillRect(P.r.x, P.r.y, P.r.w, P.r.h);
        const yl = P.y(level);
        g.fillStyle = level < -10 ? th.bad : th.good;
        g.fillRect(P.r.x, yl, P.r.w, P.r.y + P.r.h - yl);
        for (const v of [10, 0, -10, -20, -30]) {
          D.line(g, P.r.x + P.r.w, P.y(v), P.r.x + P.r.w + 5, P.y(v), th.muted, 1);
          D.text(g, `${U.num(v, 0)} dB`, P.r.x + P.r.w + 8, P.y(v) + 3, { size: 10, color: v === -10 ? th.bad : th.muted });
        }
        D.text(g, `${U.num(level, 1)} dB`, 667, 290, { size: 15, weight: 700, color: level < -10 ? th.bad : th.text, align: "center" });
      }

      function drawTrace(g) {
        const th = api.theme;
        const P = D.plot(TR, -WIN, 0, -30, 10);
        D.axes(g, P, th, { yticks: [10, 0, -10, -20, -30], xticks: [-120, -100, -80, -60, -40, -20, 0],
          xfmt: (v) => (v === 0 ? "now" : `${v} ms`), title: "Signal strength over time (dB vs average)" });
        D.line(g, TR.x, P.y(-10), TR.x + TR.w, P.y(-10), D.alpha(th.bad, 0.7), 1, [4, 3]);
        if (!filled) return;
        g.lineWidth = 1.6;
        let prevRed = null;
        g.beginPath();
        for (let i = 0; i < filled; i++) {
          const idx = (head - filled + i + buf.length) % buf.length;
          const v = buf[idx], x = P.x(-(filled - 1 - i) * SAMPLE), y = P.y(v);
          const red = v < -10;
          if (prevRed === null) { g.moveTo(x, y); }
          else if (red !== prevRed) {
            g.lineTo(x, y);
            g.strokeStyle = prevRed ? th.bad : th.accent;
            g.stroke();
            g.beginPath();
            g.moveTo(x, y);
          } else g.lineTo(x, y);
          prevRed = red;
        }
        g.strokeStyle = prevRed ? th.bad : th.accent;
        g.stroke();
      }

      build();
      level = powerDb(0);
      report();
      return {
        update,
        draw(g) { drawScene(g); drawPhasors(g); drawMeter(g); drawTrace(g); },
        onChange(key) { if (key !== "v" && key !== "f") build(); report(); },
        action(name) { if (name === "reseed") { seed += 1; build(); report(); } },
        clock: () => `t = ${t.toFixed(1)} ms \u00b7 slow motion: 1 s shows ${MS_PER_S} ms`,
      };
    },
  });
})();
