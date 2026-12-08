/* Lesson 13 - handover: a car drives between two cells; A3 event with hysteresis and TTT. */
(function () {
  "use strict";
  const { draw: D, U, phy } = Anim;

  const CELLS = [0, 500];          // base-station positions along the road [m]
  const START = 30, END = 470, OFFSET = 35;
  const DT = 0.04;                 // simulation step [s]
  const SIM_PER_S = 2;             // simulated seconds per real second at 1x
  const WIN = 15;                  // seconds of history in the chart
  const NOISE = phy.linToDb(phy.dbToLin(phy.noiseDbm(100e6, 7)));
  const X = (m) => 100 + m * 1.2;
  const NAMES = ["A", "B"];

  Anim.register("13_handover", {
    title: "Driving between two cells",
    intro: "The car drives from cell A to cell B and back. It keeps measuring both cells (chart). To hand over, the " +
      "other cell must be stronger by the **hysteresis** for the whole **time-to-trigger** (the ring around the car). " +
      "Too little protection causes **ping-pong**; too much makes the car hang on to a weak cell.",
    width: 800,
    height: 450,
    speeds: [0.5, 1, 2, 4, 8],
    controls: [
      { key: "hys", type: "range", label: "Hysteresis", min: 0, max: 15, step: 0.5, value: 2, unit: "dB" },
      { key: "ttt", type: "range", label: "Time-to-trigger", min: 0, max: 1000, step: 40, value: 160, unit: "ms" },
      { key: "v", type: "range", label: "Speed", min: 10, max: 200, step: 10, value: 60, unit: "km/h" },
      { key: "sigma", type: "range", label: "Shadowing (buildings, trees)", min: 0, max: 10, step: 0.5, value: 6, unit: "dB" },
      { type: "button", label: "New random terrain", action: "reseed" },
      { type: "button", label: "Reset counters", action: "reset" },
    ],

    create(api) {
      const p = api.p;
      let seed = 11, rnd;
      let pos, dir, t, shadow, filt, raw, serving, pending, timer, hos, pings, outage, hist, flash, sinr, acc;

      function init() {
        rnd = api.rng(seed);
        pos = START; dir = 1; t = 0; acc = 0;
        shadow = [rnd.gauss() * p.sigma, rnd.gauss() * p.sigma];
        raw = measure();
        filt = raw.slice();
        serving = filt[0] >= filt[1] ? 0 : 1;
        pending = null; timer = 0; hist = []; flash = null;
        resetCounters();
        sinr = sinrNow();
      }
      function resetCounters() { hos = []; pings = 0; outage = 0; t = Math.max(t || 0, 0); counterStart = t; }
      let counterStart = 0;

      function measure() {
        return CELLS.map((cx, c) => 43 - phy.umaPathLossDb(Math.hypot(pos - cx, OFFSET), 3.5, false) + shadow[c]);
      }
      function sinrNow() {
        const s = phy.dbToLin(raw[serving]), i = phy.dbToLin(raw[1 - serving]);
        return phy.linToDb(s / (i + phy.dbToLin(NOISE)));
      }

      function stepSim() {
        const v = p.v / 3.6;
        pos += dir * v * DT;
        if (pos >= END) { pos = END; dir = -1; }
        if (pos <= START) { pos = START; dir = 1; }
        const rho = Math.exp((-v * DT) / 37);
        for (let c = 0; c < 2; c++) shadow[c] = rho * shadow[c] + Math.sqrt(1 - rho * rho) * p.sigma * rnd.gauss();
        raw = measure();
        for (let c = 0; c < 2; c++) filt[c] = 0.7 * filt[c] + 0.3 * raw[c];
        const nb = 1 - serving;
        if (filt[nb] > filt[serving] + p.hys) {
          if (pending === nb) timer += DT; else { pending = nb; timer = DT; }
          if (timer >= p.ttt / 1000 - 1e-9) handover(serving, nb);
        } else if (pending !== null) {
          if (timer >= 2 * DT && p.ttt > 0) api.log(`${t.toFixed(1)} s: cell ${NAMES[pending]} dropped back, **time-to-trigger cancelled** after ${(timer * 1000).toFixed(0)} ms`);
          pending = null; timer = 0;
        }
        sinr = sinrNow();
        if (sinr < -6.7) outage += DT;
        t += DT;
        hist.push({ t, a: filt[0], b: filt[1], thr: filt[serving] + p.hys, s: serving, sinr });
        while (hist.length && hist[0].t < t - WIN) hist.shift();
      }

      function handover(from, to) {
        const prev = hos[hos.length - 1];
        hos.push({ t, from, to });
        serving = to; pending = null; timer = 0;
        if (prev && prev.from === to && prev.to === from && t - prev.t <= 5) {
          pings++;
          flash = { text: "Ping-pong!", kind: "bad", until: t + 2.5, gap: t - prev.t };
          api.log(`${t.toFixed(1)} s: handover ${NAMES[from]} \u2192 ${NAMES[to]}: **ping-pong**, back after only ${(t - prev.t).toFixed(1)} s`, "bad");
        } else {
          flash = { text: `Handover ${NAMES[from]} \u2192 ${NAMES[to]}`, kind: "good", until: t + 2.5 };
          api.log(`${t.toFixed(1)} s: handover ${NAMES[from]} \u2192 ${NAMES[to]} at ${pos.toFixed(0)} m`, "good");
        }
      }

      function report() {
        const nb = 1 - serving, diff = filt[nb] - filt[serving];
        let s;
        if (flash && t < flash.until && flash.kind === "bad") {
          s = `**Ping-pong:** the car went back to cell ${NAMES[serving]} only ${flash.gap.toFixed(1)} s after leaving it. ` +
            "Shadowing made the two signals cross several times. More hysteresis or a longer time-to-trigger would have ignored this.";
        } else if (flash && t < flash.until) {
          s = `**${flash.text}.** Cell ${NAMES[serving]} was stronger by more than ${p.hys} dB for the full ${p.ttt} ms, so the network moved the connection.`;
        } else if (sinr < -6.7) {
          s = `SINR is ${U.num(sinr, 1)} dB: the car has **no usable service**. The handover to cell ${NAMES[nb]} is coming too late.`;
        } else if (pending !== null) {
          s = `Cell ${NAMES[nb]} is now **${U.num(diff, 1)} dB** stronger than cell ${NAMES[serving]}, more than the ${p.hys} dB hysteresis. ` +
            `Time-to-trigger running: **${Math.round(timer * 1000)} / ${p.ttt} ms**. If ${NAMES[nb]} stays ahead, the car hands over.`;
        } else if (diff > 0) {
          s = `Cell ${NAMES[nb]} is ${U.num(diff, 1)} dB stronger, but not by the ${p.hys} dB hysteresis yet, so the car stays on **cell ${NAMES[serving]}**.`;
        } else {
          s = `Connected to **cell ${NAMES[serving]}**. Cell ${NAMES[nb]} is ${U.num(-diff, 1)} dB weaker. To hand over, ${NAMES[nb]} must be ` +
            `${p.hys} dB stronger for ${p.ttt} ms straight.`;
        }
        api.caption(s);
        const elapsed = Math.max(t - counterStart, 1e-9);
        api.stats([
          ["Serving cell", `cell ${NAMES[serving]}`],
          ["Handovers", String(hos.length)],
          ["Ping-pongs", String(pings)],
          ["Time without service", U.pct(outage / elapsed, 1)],
          ["SINR now", `${U.num(sinr, 1)} dB`],
          ["Ideal per round trip", "2 handovers, 0 ping-pongs"],
        ]);
      }

      function update(dt) {
        acc += dt * SIM_PER_S;
        while (acc >= DT) { acc -= DT; stepSim(); }
        report();
      }

      function drawScene(g) {
        const th = api.theme;
        D.text(g, "The road", 12, 20, { size: 12, weight: 700, color: th.text });
        g.fillStyle = D.alpha(th.muted, 0.18);
        g.fillRect(40, 138, 720, 26);
        for (let x = 50; x < 760; x += 30) D.line(g, x, 151, x + 14, 151, D.alpha(th.muted, 0.7), 2);
        for (const m of [0, 250, 500]) D.text(g, `${m} m`, X(m), 180, { size: 10, color: th.muted, align: "center" });
        const cx = X(pos), top = [X(CELLS[0]), X(CELLS[1])];
        const nb = 1 - serving;
        D.line(g, top[nb], 58, cx, 140, D.alpha(th.c[nb], 0.7), 1.5, [5, 5]);
        D.line(g, top[serving], 58, cx, 140, th.c[serving], 4);
        D.tower(g, top[0], 98, 1.1, th.c[0], "Cell A");
        D.tower(g, top[1], 98, 1.1, th.c[1], "Cell B");
        D.car(g, cx, 154, 1, th.c[serving]);
        D.arrow(g, cx + dir * 22, 168, cx + dir * 40, 168, th.text, 1.5, 6);
        if (pending !== null && p.ttt > 0) {
          const f = U.clamp(timer / (p.ttt / 1000), 0, 1);
          g.beginPath();
          g.arc(cx, 148, 28, -Math.PI / 2, -Math.PI / 2 + f * 2 * Math.PI);
          g.strokeStyle = th.c[pending];
          g.lineWidth = 4;
          g.stroke();
          D.label(g, `TTT ${Math.round(timer * 1000)} / ${p.ttt} ms`, cx, 105, { size: 11, color: th.c[pending], bg: th.bg, border: th.c[pending] });
        }
        if (flash && t < flash.until) {
          D.label(g, flash.text, cx, pending !== null ? 82 : 105, { size: 13, color: "#fff", bg: flash.kind === "bad" ? th.bad : th.good });
        }
      }

      function drawChart(g) {
        const th = api.theme;
        const P = D.plot({ x: 60, y: 214, w: 725, h: 140 }, t - WIN, t, -110, -40);
        const ticks = [];
        for (let v = Math.ceil((t - WIN) / 5) * 5; v <= t; v += 5) ticks.push(v);
        D.axes(g, P, th, { yticks: [-40, -60, -80, -100], xticks: ticks, xfmt: (v) => `${v.toFixed(0)} s`,
          title: "Signal strength the car measures (RSRP, dBm)", ylabel: "dashed = what the other cell must beat" });
        const line = (key, color, width, dash) => {
          g.beginPath();
          hist.forEach((h, i) => { const x = P.x(h.t), y = P.y(h[key]); if (i) g.lineTo(x, y); else g.moveTo(x, y); });
          g.strokeStyle = color; g.lineWidth = width; g.setLineDash(dash || []); g.stroke(); g.setLineDash([]);
        };
        line("a", th.c[0], 2);
        line("b", th.c[1], 2);
        // threshold, coloured by the serving cell it belongs to
        for (let i = 1; i < hist.length; i++) {
          D.line(g, P.x(hist[i - 1].t), P.y(hist[i - 1].thr), P.x(hist[i].t), P.y(hist[i].thr), D.alpha(th.c[hist[i].s], 0.75), 1.2, [3, 3]);
        }
        for (const h of hos) if (h.t > t - WIN) {
          D.line(g, P.x(h.t), P.r.y, P.x(h.t), P.r.y + P.r.h, th.bad, 1.2, [4, 3]);
        }
        D.text(g, "cell A", 64, 228, { size: 10, weight: 700, color: th.c[0] });
        D.text(g, "cell B", 104, 228, { size: 10, weight: 700, color: th.c[1] });
        D.text(g, "red = handover", 144, 228, { size: 10, color: th.bad });

        const S = D.plot({ x: 60, y: 384, w: 725, h: 52 }, t - WIN, t, -10, 40);
        D.text(g, "Serving cell (background) and SINR (line)", 60, 378, { size: 11, weight: 700, color: th.text });
        for (let i = 1; i < hist.length; i++) {
          g.fillStyle = D.alpha(th.c[hist[i].s], 0.22);
          g.fillRect(S.x(hist[i - 1].t), S.r.y, S.x(hist[i].t) - S.x(hist[i - 1].t) + 0.5, S.r.h);
        }
        D.line(g, S.r.x, S.y(-6.7), S.r.x + S.r.w, S.y(-6.7), th.bad, 1, [3, 3]);
        for (let i = 1; i < hist.length; i++) {
          D.line(g, S.x(hist[i - 1].t), S.y(hist[i - 1].sinr), S.x(hist[i].t), S.y(hist[i].sinr), hist[i].sinr < -6.7 ? th.bad : th.text, 1.4);
        }
        g.strokeStyle = th.border;
        g.strokeRect(S.r.x, S.r.y, S.r.w, S.r.h);
        D.text(g, "no service", S.r.x + S.r.w - 4, S.y(-6.7) - 3, { size: 9, color: th.bad, align: "right" });
      }

      init();
      report();
      return {
        update,
        draw(g) { drawScene(g); drawChart(g); },
        onChange() { report(); },
        action(name) {
          if (name === "reseed") { seed += 1; init(); api.log("New random terrain: the drive starts again", "warn"); }
          if (name === "reset") { resetCounters(); api.log("Counters reset"); }
          report();
        },
        clock: () => `t = ${t.toFixed(1)} s \u00b7 ${SIM_PER_S} s of driving per second at 1\u00d7`,
      };
    },
  });
})();
