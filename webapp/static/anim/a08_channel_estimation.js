/* Lesson 8 - channel estimation: pilots measure the channel, interpolation fills the gaps. */
(function () {
  "use strict";
  const { draw: D, U, phy } = Anim;

  const PROFILES = ["TDL-A (NLOS, 5 taps)", "TDL-C (NLOS, 7 taps)", "Two taps (echo)", "One tap (flat)"];
  const N = 240, BW = 20;
  const GRID = { x: 56, y: 70, w: 728, h: 200 };

  Anim.register("08_channel_estimation", {
    title: "Measuring the channel with pilots",
    intro: "The black curve is the real channel (unknown to the receiver). **Pilots** (red dots) are known symbols: " +
      "the receiver measures the channel there, then draws a line between them (blue) to guess the rest. Watch the " +
      "guess follow or miss the truth as you change the **pilot spacing**, the **noise**, and the **delay spread**.",
    width: 800,
    height: 450,
    speeds: [0.25, 0.5, 1, 2, 4],
    controls: [
      { key: "spacing", type: "range", label: "Pilot spacing", min: 1, max: 48, step: 1, value: 6, unit: "subcarriers" },
      { key: "snr", type: "range", label: "SNR at the pilots", min: -5, max: 40, step: 1, value: 20, unit: "dB" },
      { key: "avg", type: "range", label: "Average neighbouring pilots", min: 1, max: 9, step: 2, value: 1 },
      { key: "profile", type: "select", label: "Channel profile", value: "TDL-C (NLOS, 7 taps)", options: PROFILES.map((n) => [n, n]) },
      { key: "rms", type: "range", label: "Delay spread", min: 10, max: 2000, step: 10, value: 300, unit: "ns" },
      { key: "drift", type: "check", label: "Channel drifts (phone moving)", value: true },
      { type: "button", label: "New noise draw", action: "reseed" },
    ],

    create(api) {
      const p = api.p;
      let taps = [], phase0 = [], rate = [], t = 0, seed = 8, noise = [], noiseFor = -1;

      function build() {
        const tp = phy.tapDelaysPowers(p.profile, p.rms);
        const rng = api.rng(42);
        taps = tp.delays.map((d, i) => ({ d, amp: Math.sqrt(tp.powers[i]) }));
        phase0 = taps.map(() => rng.range(0, 2 * Math.PI));
        rate = taps.map(() => rng.range(-1, 1));
      }
      function freqs() {
        const half = (BW * 1e6) / 2;
        return Array.from({ length: N }, (_, i) => -half + (i / (N - 1)) * BW * 1e6);
      }
      function trueChannel() {
        const f = freqs();
        const g = taps.map((tp, i) => {
          const ph = phase0[i] + (p.drift ? rate[i] * t * 1.4 : 0);
          return [tp.amp * Math.cos(ph), tp.amp * Math.sin(ph)];
        });
        return f.map((ff) => {
          let re = 0, im = 0;
          for (let i = 0; i < taps.length; i++) {
            const ph = -2 * Math.PI * ff * taps[i].d, c = Math.cos(ph), s = Math.sin(ph);
            re += g[i][0] * c - g[i][1] * s;
            im += g[i][0] * s + g[i][1] * c;
          }
          return [re, im];
        });
      }

      function ensureNoise(nPil) {
        if (noise.length < nPil || noiseFor !== seed) {
          const rng = api.rng(seed + 100);
          noise = Array.from({ length: nPil }, () => [rng.gauss(), rng.gauss()]);
          noiseFor = seed;
        }
      }

      function estimate(h) {
        const idx = phy.pilotPositions(N, p.spacing);
        ensureNoise(idx.length);
        const nstd = Math.sqrt(Math.pow(10, -p.snr / 10) / 2);
        let hp = idx.map((k, i) => [h[k][0] + nstd * noise[i][0], h[k][1] + nstd * noise[i][1]]);
        if (p.avg > 1) {
          const half = (p.avg - 1) / 2, sm = [];
          for (let i = 0; i < hp.length; i++) {
            let re = 0, im = 0, c = 0;
            for (let j = Math.max(0, i - half); j <= Math.min(hp.length - 1, i + half); j++) { re += hp[j][0]; im += hp[j][1]; c++; }
            sm.push([re / c, im / c]);
          }
          hp = sm;
        }
        return { idx, hp, est: phy.interpComplex(idx, hp, N) };
      }

      function update(dt) { t += dt; report(); }

      function report() {
        const h = trueChannel(), { idx, est } = estimate(h);
        const nmse = phy.nmseDb(est, h);
        const maxSp = (1 / (p.rms * 1e-9)) / ((BW * 1e6) / N);
        const aliased = p.spacing > maxSp;
        let s;
        if (p.profile === "One tap (flat)") {
          s = "A flat channel is the same everywhere, so even a few pilots describe it perfectly. The only error is noise.";
        } else if (nmse < -20) {
          s = `The estimate (blue) tracks the true channel (black) well: error **${nmse.toFixed(0)} dB**. The pilots are close enough together and clean enough.`;
        } else if (aliased) {
          s = `The pilots are **too far apart** for this channel. Between them the channel dips into notches the pilots never saw, so the blue line **cuts the corners** and misses them. Error **${nmse.toFixed(0)} dB**.`;
        } else {
          s = `The pilots are dense enough, but **noisy** (SNR ${p.snr} dB), so the estimate is jittery. Error **${nmse.toFixed(0)} dB**. Averaging neighbouring pilots would smooth it.`;
        }
        if (p.avg > 1) s += ` Averaging ${p.avg} pilots trades a little blurring for less noise.`;
        api.caption(s);
        api.stats([
          ["Pilots", `${idx.length} of ${N} (${(100 * idx.length / N).toFixed(0)}% overhead)`],
          ["Estimate error (NMSE)", `${nmse.toFixed(1)} dB`],
          ["Quality", nmse < -20 ? "excellent" : nmse < -10 ? "usable" : aliased ? "broken: aliased" : "poor: noisy"],
          ["Largest spacing that still works", `${maxSp.toFixed(0)} subcarriers`],
          ["Your spacing", `${p.spacing} ${p.spacing <= maxSp ? "(fine)" : "(too sparse)"}`],
        ]);
      }

      function drawPlot(g) {
        const th = api.theme, h = trueChannel(), { idx, hp, est } = estimate(h);
        const db = (z) => 10 * Math.log10(Math.max(z[0] * z[0] + z[1] * z[1], 1e-6));
        const P = D.plot(GRID, 0, N - 1, -32, 8);
        D.axes(g, P, th, { yticks: [5, -5, -15, -25], title: "Channel across the band: truth, pilots, estimate", ylabel: `${BW} MHz` });
        // true channel
        g.beginPath();
        h.forEach((z, i) => { const x = P.x(i), y = P.y(db(z)); if (i) g.lineTo(x, y); else g.moveTo(x, y); });
        g.strokeStyle = D.alpha(th.text, 0.55); g.lineWidth = 2; g.stroke();
        // estimate
        g.beginPath();
        est.forEach((z, i) => { const x = P.x(i), y = P.y(db(z)); if (i) g.lineTo(x, y); else g.moveTo(x, y); });
        g.strokeStyle = th.accent; g.lineWidth = 1.6; g.stroke();
        // pilots
        idx.forEach((k, i) => {
          D.line(g, P.x(k), P.y(db(h[k])), P.x(k), P.y(db(hp[i])), D.alpha(th.bad, 0.4), 1);
          D.circle(g, P.x(k), P.y(db(hp[i])), 3, th.bad);
        });
        D.text(g, "\u2014 true channel", GRID.x + 6, GRID.y + 14, { size: 10, color: th.text });
        D.text(g, "\u2014 estimate", GRID.x + 110, GRID.y + 14, { size: 10, color: th.accent });
        D.text(g, "\u25cf pilots (measured, with noise)", GRID.x + 190, GRID.y + 14, { size: 10, color: th.bad });
      }

      function drawBars(g) {
        const th = api.theme, h = trueChannel(), { est } = estimate(h);
        const nmse = phy.nmseDb(est, h), maxSp = (1 / (p.rms * 1e-9)) / ((BW * 1e6) / N);
        const y0 = 300;
        // NMSE meter
        D.text(g, "Estimate quality", 56, y0, { size: 12, weight: 700, color: th.text });
        const lo = -35, hi = 5, w = 300, sx = (v) => 56 + ((U.clamp(v, lo, hi) - lo) / (hi - lo)) * w;
        g.fillStyle = D.alpha(th.muted, 0.15); g.fillRect(56, y0 + 10, w, 16);
        const good = nmse < -10;
        g.fillStyle = good ? th.good : th.bad;
        g.fillRect(56, y0 + 10, sx(nmse) - 56, 16);
        D.text(g, `${nmse.toFixed(1)} dB`, sx(nmse) + 6, y0 + 23, { size: 11, weight: 700, color: th.text });
        for (const v of [-30, -20, -10, 0]) D.text(g, `${v}`, sx(v), y0 + 40, { size: 9, color: th.muted, align: "center" });
        D.text(g, "lower is better (true error between estimate and channel)", 56, y0 + 56, { size: 10, color: th.muted });
        // pilot spacing vs Nyquist
        const bx = 440, bw2 = 330;
        D.text(g, "Pilot spacing vs what this channel needs", bx, y0, { size: 12, weight: 700, color: th.text });
        const scale = bw2 / 64;
        g.fillStyle = D.alpha(th.good, 0.3); g.fillRect(bx, y0 + 12, Math.min(maxSp, 64) * scale, 14);
        D.text(g, "fine enough", bx + 4, y0 + 23, { size: 9.5, color: th.good, weight: 700 });
        g.fillStyle = D.alpha(th.bad, 0.2); g.fillRect(bx + Math.min(maxSp, 64) * scale, y0 + 12, Math.max(0, 64 - maxSp) * scale, 14);
        const px = bx + Math.min(p.spacing, 64) * scale;
        D.line(g, px, y0 + 6, px, y0 + 32, th.text, 2);
        D.label(g, `you: ${p.spacing}`, px, y0 + 44, { size: 10, color: th.text, bg: th.bg });
        D.text(g, `needs \u2264 ${maxSp.toFixed(0)} subcarriers (Nyquist for ${p.rms} ns)`, bx, y0 + 66, { size: 10, color: th.muted });
      }

      build();
      report();
      return {
        update,
        draw(g) { drawPlot(g); drawBars(g); },
        onChange(key) { if (key === "profile" || key === "rms") build(); report(); },
        action(name) { if (name === "reseed") { seed += 1; report(); } },
        clock: () => `${p.profile.split(" ")[0]} \u00b7 spacing ${p.spacing} \u00b7 SNR ${p.snr} dB`,
      };
    },
  });
})();
