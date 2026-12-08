/* Lesson 6 - wideband fading: echoes at different delays make the band ripple. */
(function () {
  "use strict";
  const { draw: D, U, phy } = Anim;

  const PROFILES = ["TDL-A (NLOS, 5 taps)", "TDL-C (NLOS, 7 taps)", "Two taps (echo)", "One tap (flat)"];
  const NSUB = 300;
  const GRID = { x: 60, y: 60, w: 724, h: 150 };     // frequency response plot
  const PDP = { x: 60, y: 258, w: 300, h: 92 };       // power-delay profile
  const SC = { x: 408, y: 258, w: 376, h: 92 };       // subcarrier strip

  Anim.register("06_wideband", {
    title: "Why the band is not flat",
    intro: "Each **tap** is an echo with its own delay. As the phone moves, the taps drift (the arrows turn), and " +
      "where they add or cancel changes **across frequency**. The top curve is the channel over the whole band right " +
      "now: green subcarriers are strong, red ones sit in a **notch**. A narrow signal only sees one spot; a wide " +
      "signal sees all of them.",
    width: 800,
    height: 450,
    speeds: [0.25, 0.5, 1, 2, 4],
    controls: [
      { key: "profile", type: "select", label: "Channel profile", value: "TDL-C (NLOS, 7 taps)", options: PROFILES.map((n) => [n, n]) },
      { key: "rms", type: "range", label: "Delay spread", min: 10, max: 2000, step: 10, value: 300, unit: "ns",
        help: "~30 ns indoors, ~300 ns city, >1000 ns rural." },
      { key: "bw", type: "select", label: "Bandwidth shown", value: 20, options: [[5, "5 MHz"], [20, "20 MHz"], [100, "100 MHz"]] },
      { key: "speed", type: "range", label: "Phone speed (how fast taps drift)", min: 0, max: 120, step: 5, value: 30, unit: "km/h" },
      { key: "spread", type: "check", label: "Spread one codeword across the whole band", value: false },
      { type: "button", label: "New surroundings", action: "reseed" },
    ],

    create(api) {
      const p = api.p;
      let seed = 6, taps = [], phases = [], rates = [], t = 0;

      function build() {
        const tp = phy.tapDelaysPowers(p.profile, p.rms);
        const rng = api.rng(seed);
        taps = tp.delays.map((d, i) => ({ delay: d, amp: Math.sqrt(tp.powers[i]), power: tp.powers[i] }));
        phases = taps.map(() => rng.range(0, 2 * Math.PI));
        rates = taps.map(() => rng.range(-1, 1));       // each tap drifts at its own rate
      }

      function gains() {
        // complex tap gain = amp * e^{j phase}, phase advances with "speed"
        return taps.map((tp, i) => {
          const ph = phases[i] + rates[i] * t * (p.speed / 30) * 2.2;
          return [tp.amp * Math.cos(ph), tp.amp * Math.sin(ph)];
        });
      }
      function freqs() {
        const half = (p.bw * 1e6) / 2;
        return Array.from({ length: NSUB }, (_, i) => -half + (i / (NSUB - 1)) * p.bw * 1e6);
      }
      function responseDb() { return phy.freqResponseDb(taps.map((t) => t.delay), gains(), freqs()); }

      function update(dt) { t += dt; report(); }

      function report() {
        const g = responseDb();
        const avg = 10 * Math.log10(g.reduce((a, d) => a + Math.pow(10, d / 10), 0) / g.length);
        const flat = g.filter((d) => Math.abs(d - avg) <= 3).length / g.length;
        const bc = phy.coherenceBwHz(p.rms * 1e-9);
        const notch = Math.min(...g);
        const sel = p.spread ? avg : g[Math.floor(NSUB / 2)];
        let s;
        if (p.profile === "One tap (flat)") {
          s = "With a single tap there are no echoes to cancel, so the channel is **flat**: every subcarrier fades together, exactly like Lesson 5.";
        } else {
          s = `The echoes arrive up to **${(p.rms / 1000).toFixed(2)} \u00b5s** apart. They line up and cancel at different frequencies, ` +
            `so the band ripples. The flat width (**coherence bandwidth**) is about **${(bc / 1e3).toFixed(0)} kHz**, ` +
            `roughly ${(bc / 30e3).toFixed(0)} subcarriers. The deepest notch is **${notch.toFixed(0)} dB**.`;
        }
        if (p.spread) s += " Spreading the codeword across the band, the receiver sees the **average** of all subcarriers (dashed line), not any single notch.";
        else s += " A narrow signal lives on one subcarrier (the marker): if it lands in a notch, it is in trouble.";
        api.caption(s);
        api.stats([
          ["Delay spread", `${p.rms} ns`],
          ["Coherence bandwidth", Number.isFinite(bc) ? `${(bc / 1e3).toFixed(0)} kHz (${(bc / 30e3).toFixed(0)} subcarriers)` : "whole band"],
          ["Subcarriers within 3 dB of average", U.pct(flat, 0)],
          ["Deepest notch", `${notch.toFixed(1)} dB`],
          ["What your signal gets now", `${sel.toFixed(1)} dB ${p.spread ? "(band average)" : "(one subcarrier)"}`],
        ]);
      }

      function drawResponse(g) {
        const th = api.theme, resp = responseDb();
        const P = D.plot(GRID, 0, NSUB - 1, -35, 8);
        D.axes(g, P, th, { yticks: [5, -5, -15, -25, -35], title: "The channel across the band, right now",
          ylabel: `${p.bw} MHz` });
        const avg = 10 * Math.log10(resp.reduce((a, d) => a + Math.pow(10, d / 10), 0) / resp.length);
        // coloured fill under the curve
        for (let i = 0; i < NSUB - 1; i++) {
          const c = D.ramp(D.RDYLGN, (resp[i] - avg + 12) / 24);
          g.strokeStyle = D.rgb(c);
          g.lineWidth = 1.5;
          g.beginPath();
          g.moveTo(P.x(i), P.y(resp[i]));
          g.lineTo(P.x(i + 1), P.y(resp[i + 1]));
          g.stroke();
        }
        D.line(g, GRID.x, P.y(avg), GRID.x + GRID.w, P.y(avg), D.alpha(th.text, 0.5), 1, [5, 4]);
        D.text(g, "average", GRID.x + GRID.w, P.y(avg) - 4, { size: 10, color: th.muted, align: "right" });
        D.line(g, GRID.x, P.y(-10), GRID.x + GRID.w, P.y(-10), D.alpha(th.bad, 0.5), 1, [3, 3]);
        D.text(g, "notch", GRID.x + 4, P.y(-10) + 11, { size: 9.5, color: th.bad });
        if (!p.spread) {
          const mid = Math.floor(NSUB / 2);
          D.circle(g, P.x(mid), P.y(resp[mid]), 5, th.accent, th.bg, 2);
          D.label(g, "your subcarrier", P.x(mid), GRID.y - 2, { size: 10, color: th.accent, bg: th.bg });
        } else {
          g.fillStyle = D.alpha(th.accent, 0.12);
          g.fillRect(GRID.x, GRID.y, GRID.w, GRID.h);
          D.label(g, "codeword spread across all of this", GRID.x + GRID.w / 2, GRID.y - 2, { size: 10, color: th.accent, bg: th.bg });
        }
      }

      function drawPdp(g) {
        const th = api.theme;
        D.text(g, "The echoes (power-delay profile)", PDP.x, PDP.y - 6, { size: 12, weight: 700, color: th.text });
        const maxDelay = Math.max(...taps.map((t) => t.delay), 1e-9);
        D.line(g, PDP.x, PDP.y + PDP.h, PDP.x + PDP.w, PDP.y + PDP.h, th.muted, 1);
        for (const tp of taps) {
          const x = PDP.x + (tp.delay / maxDelay) * (PDP.w - 20), h = tp.power * PDP.h * 1.6;
          D.line(g, x, PDP.y + PDP.h, x, PDP.y + PDP.h - Math.min(h, PDP.h), th.c[0], 3);
          D.circle(g, x, PDP.y + PDP.h - Math.min(h, PDP.h), 3, th.c[0]);
        }
        D.text(g, "delay \u2192", PDP.x + PDP.w, PDP.y + PDP.h + 13, { size: 10, color: th.muted, align: "right" });
        D.text(g, `0 to ${(maxDelay * 1e9).toFixed(0)} ns`, PDP.x, PDP.y + PDP.h + 13, { size: 10, color: th.muted });
        // phasor sum inset
        const cx = PDP.x + PDP.w - 36, cy = PDP.y + 24, R = 20;
        D.circle(g, cx, cy, R, null, D.alpha(th.muted, 0.4), 1);
        let x = cx, y = cy;
        for (const gg of gains()) { const nx = x + gg[0] * R * 1.4, ny = y - gg[1] * R * 1.4; D.line(g, x, y, nx, ny, D.alpha(th.c[1], 0.8), 1.5); x = nx; y = ny; }
        D.circle(g, cx, cy, 2, th.text);
        D.text(g, "taps add up", cx, cy + R + 10, { size: 9, color: th.muted, align: "center" });
      }

      function drawStrip(g) {
        const th = api.theme, resp = responseDb();
        D.text(g, "Subcarriers, coloured by strength", SC.x, SC.y - 6, { size: 12, weight: 700, color: th.text });
        const n = 60, bw = SC.w / n;
        const avg = 10 * Math.log10(resp.reduce((a, d) => a + Math.pow(10, d / 10), 0) / resp.length);
        for (let i = 0; i < n; i++) {
          const v = resp[Math.floor((i / n) * NSUB)];
          g.fillStyle = D.rgb(D.ramp(D.RDYLGN, (v - avg + 12) / 24));
          g.fillRect(SC.x + i * bw, SC.y, bw - 1, SC.h - 28);
        }
        if (p.spread) {
          g.strokeStyle = th.accent; g.lineWidth = 2; g.setLineDash([4, 2]);
          g.strokeRect(SC.x, SC.y, SC.w, SC.h - 28); g.setLineDash([]);
          D.text(g, "one codeword uses them all: the strong carry the weak", SC.x, SC.y + SC.h - 8, { size: 10, color: th.text });
        } else {
          const mid = Math.floor(n / 2);
          g.strokeStyle = th.accent; g.lineWidth = 2;
          g.strokeRect(SC.x + mid * bw - 1, SC.y - 2, bw + 1, SC.h - 24);
          D.text(g, "a narrow signal uses only one of these", SC.x, SC.y + SC.h - 8, { size: 10, color: th.text });
        }
      }

      build();
      report();
      return {
        update,
        draw(g) { drawResponse(g); drawPdp(g); drawStrip(g); },
        onChange(key) { if (key === "profile" || key === "rms" || key === "bw") build(); report(); },
        action(name) { if (name === "reseed") { seed += 1; build(); report(); } },
        clock: () => `${p.profile.split(" ")[0]} \u00b7 delay spread ${p.rms} ns \u00b7 ${p.speed} km/h`,
      };
    },
  });
})();
