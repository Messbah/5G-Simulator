/* Lesson 7 - link adaptation: CQI reports, modulation choice and the constellation. */
(function () {
  "use strict";
  const { draw: D, U, phy } = Anim;

  const SLOTS_PER_S = 5;               // slots per real second at 1x
  const NPRB = 273;                    // 100 MHz at 30 kHz
  const BITS = (cqi) => phy.efficiency(cqi) * NPRB * phy.RE_PER_PRB_SLOT * (1 - phy.OVERHEAD);
  const HIST = 80;
  const GNB = { x: 64, y: 196 };
  const UE = { x: 340, y: 168 };
  const TR = { x: 440, y: 44, w: 340, h: 150 };
  const CON = { cx: 200, cy: 348, half: 82 };
  const ST = { x: 440, y: 262, w: 340, h: 140 };

  function levels(qm) {
    const L = 2 ** (qm / 2), norm = Math.sqrt((2 * (L * L - 1)) / 3);
    return { L, norm, v: Array.from({ length: L }, (_, i) => (2 * i - (L - 1)) / norm) };
  }

  Anim.register("07_link_adaptation", {
    title: "Choosing the modulation",
    intro: "The phone measures its SINR and reports a **CQI** to the base station (grey bubbles). The base station " +
      "picks a modulation from that report and sends data blocks (coloured): green arrive fine, red fail. " +
      "Bottom left shows the received symbols: noise smears them, and dense modulations need a clean signal.",
    width: 800,
    height: 450,
    speeds: [0.25, 0.5, 1, 2, 4, 16],
    controls: [
      { key: "mean", type: "range", label: "Average SINR", min: -5, max: 28, step: 0.5, value: 12, unit: "dB" },
      { key: "fading", type: "select", label: "Channel changes", value: "slow", options: [
        ["none", "Not at all"], ["slow", "Slowly (walking)"], ["fast", "Quickly (driving)"]] },
      { key: "delay", type: "range", label: "Age of the CQI report", min: 0, max: 20, step: 1, value: 2, unit: "slots",
        help: "How old the report is when the base station uses it." },
      { key: "mode", type: "select", label: "Base station strategy", value: "adaptive", options: [
        ["adaptive", "Adaptive: follow the CQI"], ["fixed", "Fixed modulation"]] },
      { key: "fixed", type: "range", label: "Fixed CQI (fixed strategy)", min: 1, max: 15, step: 1, value: 9,
        format: (v) => `CQI ${v} \u00b7 ${phy.CQI[v - 1].mod}` },
    ],

    create(api) {
      const p = api.p;
      const rnd = api.rng(5);
      let tSlots = 0, k = 0;
      let hRe = 1, hIm = 0, sinr = p.mean;
      const MEAS = 64;                 // ring buffer of the UE's measured CQI per slot
      const measured = new Array(MEAS).fill(0);
      let hist = [], blocks = [], bubbles = [], symbols = [], results = [];
      let used = phy.sinrToCqi(p.mean), lastMod = null, thr = 0;

      function channel() {
        if (p.fading === "none") { hRe = 1; hIm = 0; return p.mean; }
        const rho = p.fading === "slow" ? 0.995 : 0.92, sd = Math.sqrt((1 - rho * rho) / 2);
        hRe = rho * hRe + sd * rnd.gauss();
        hIm = rho * hIm + sd * rnd.gauss();
        return p.mean + phy.linToDb(hRe * hRe + hIm * hIm);
      }

      function slot() {
        sinr = channel();
        const cqiNow = phy.sinrToCqi(sinr);
        measured[k % MEAS] = cqiNow;
        if (k % 4 === 0) bubbles.push({ born: k, cqi: cqiNow, travel: Math.max(p.delay, 1) });
        const reported = k - p.delay >= 0 ? measured[(k - p.delay) % MEAS] : phy.sinrToCqi(p.mean);
        used = p.mode === "fixed" ? p.fixed : reported;
        let ok = false;
        if (used > 0) {
          ok = rnd() > phy.bler(sinr, used);
          blocks.push({ born: k, cqi: used, ok });
          const mod = phy.CQI[used - 1].mod;
          if (lastMod && mod !== lastMod) {
            api.log(`Slot ${k}: ${lastMod} \u2192 **${mod}** (CQI ${used})`, phy.CQI[used - 1].qm > (lastMod === "QPSK" ? 2 : lastMod === "16QAM" ? 4 : 6) ? "good" : "warn");
          }
          lastMod = mod;
          // constellation symbols for display
          const lv = levels(phy.CQI[used - 1].qm), sd = Math.sqrt(1 / phy.dbToLin(sinr) / 2);
          for (let i = 0; i < 8; i++) {
            const ix = rnd.int(lv.L), iy = rnd.int(lv.L);
            const x = lv.v[ix] + sd * rnd.gauss(), y = lv.v[iy] + sd * rnd.gauss();
            const dx = U.clamp(Math.round((x * lv.norm + (lv.L - 1)) / 2), 0, lv.L - 1);
            const dy = U.clamp(Math.round((y * lv.norm + (lv.L - 1)) / 2), 0, lv.L - 1);
            symbols.push({ x, y, err: dx !== ix || dy !== iy, born: k });
          }
        } else if (lastMod !== "none") {
          api.log(`Slot ${k}: SINR too low, **nothing sent** (CQI 0)`, "bad");
          lastMod = "none";
        }
        results.push(used > 0 ? (ok ? 1 : 0) : null);
        if (results.length > 100) results.shift();
        // running average over the last ~40 slots; plain mean while fewer slots exist
        const w = 1 / Math.min(k + 1, 40);
        thr = thr * (1 - w) + ((ok ? BITS(used) : 0) / 0.5e-3 / 1e6) * w;
        hist.push({ k, s: sinr, need: used > 0 ? phy.CQI[used - 1].thr : null, ok, sent: used > 0 });
        if (hist.length > HIST) hist.shift();
        symbols = symbols.filter((s) => k - s.born < 20);
        blocks = blocks.filter((b) => k - b.born < 3);
        bubbles = bubbles.filter((b) => k - b.born < b.travel + 1);
        k++;
      }

      function recentBler() {
        const sent = results.filter((r) => r !== null);
        return sent.length ? 1 - sent.reduce((a, b) => a + b, 0) / sent.length : NaN;
      }

      function report() {
        const best = phy.sinrToCqi(sinr), b = recentBler();
        let s = `SINR is **${U.num(sinr, 1)} dB** right now. `;
        if (used === 0) {
          s += "That is below what even the most robust setting (CQI 1, QPSK) needs, so **nothing is sent**.";
        } else {
          const e = phy.CQI[used - 1];
          s += p.mode === "fixed"
            ? `The base station always uses **CQI ${used}: ${e.mod}, code rate ${e.cr}/1024**. `
            : `The phone's report from ${p.delay} slot${p.delay === 1 ? "" : "s"} ago said CQI ${used}, so the base station sends **${e.mod}, code rate ${e.cr}/1024**. `;
          if (used > best) s += `That is **too ambitious** for the channel now (it supports CQI ${best}): blocks are likely to fail. `;
          else if (used < best - 2) s += `The channel could carry CQI ${best}: capacity is being **wasted**. `;
          else s += "That matches the channel. ";
          if (Number.isFinite(b)) s += `Recent block errors: **${U.pct(b, 0)}** (the target is about 10%).`;
          if (p.mode === "adaptive" && b > 0.3 && p.fading !== "none") s += " The reports are too old for how fast the channel changes: try a shorter report age.";
        }
        api.caption(s);
        const e = used ? phy.CQI[used - 1] : null;
        api.stats([
          ["SINR now", `${U.num(sinr, 1)} dB`],
          ["CQI used / CQI the channel supports", `${used} / ${best}`],
          ["Modulation and code rate", e ? `${e.mod}, ${e.cr}/1024` : "nothing sent"],
          ["Block errors (last 100)", U.pct(b, 0)],
          ["Throughput (1 layer, 100 MHz)", `${thr.toFixed(0)} Mbit/s`],
          ["Shannon limit at this SINR", `${phy.shannon(sinr).toFixed(2)} bit/s/Hz`],
        ]);
      }

      function update(dt) {
        tSlots += dt * SLOTS_PER_S;
        while (k < Math.floor(tSlots)) slot();
        report();
      }

      const modColor = (cqi) => {
        const th = api.theme;
        return !cqi ? th.muted : phy.CQI[cqi - 1].qm === 2 ? th.c[0] : phy.CQI[cqi - 1].qm === 4 ? th.c[1] : th.c[4];
      };

      function drawLink(g) {
        const th = api.theme, now = tSlots;
        D.text(g, "Base station", GNB.x - 30, 24, { size: 12, weight: 700, color: th.text });
        D.text(g, "Phone", UE.x - 18, 24, { size: 12, weight: 700, color: th.text });
        D.tower(g, GNB.x, GNB.y, 1.25, th.text);
        D.phone(g, UE.x, UE.y, 1.5, th.text);
        D.text(g, `SINR ${U.num(sinr, 1)} dB`, UE.x, UE.y + 34, { size: 11, weight: 700, color: th.text, align: "center" });
        D.line(g, GNB.x + 20, 150, UE.x - 16, 150, D.alpha(th.muted, 0.4), 1, [3, 3]);
        D.text(g, "data blocks \u2192", GNB.x + 24, 128, { size: 10, color: th.muted });
        D.line(g, GNB.x + 20, 205, UE.x - 16, 205, D.alpha(th.muted, 0.4), 1, [3, 3]);
        D.text(g, "\u2190 CQI reports", UE.x - 90, 228, { size: 10, color: th.muted });
        for (const b of blocks) {
          const prog = U.clamp(now - b.born, 0, 1.6);
          const x = U.lerp(GNB.x + 26, UE.x - 52, Math.min(prog, 1)), c = modColor(b.cqi);
          const arrived = prog >= 1;
          D.rr(g, x, 140, 36, 20, 4);
          g.fillStyle = arrived ? (b.ok ? th.good : th.bad) : c;
          g.fill();
          D.text(g, arrived ? (b.ok ? "\u2713 ok" : "\u2717 lost") : phy.CQI[b.cqi - 1].mod, x + 18, 154,
            { size: 9.5, weight: 700, color: "#fff", align: "center" });
        }
        for (const b of bubbles) {
          const prog = U.clamp((now - b.born) / b.travel, 0, 1);
          const x = U.lerp(UE.x - 40, GNB.x + 40, prog);
          D.label(g, `CQI ${b.cqi}`, x, 205, { size: 10, color: th.text, bg: th.code, border: th.border });
        }
      }

      function drawTrace(g) {
        const th = api.theme;
        const P = D.plot(TR, Math.max(k - HIST, 0), Math.max(k, HIST), -10, 30);
        D.axes(g, P, th, { yticks: [30, 20, 10, 0, -10], title: "SINR, slot by slot (dB)" });
        g.beginPath();
        let first = true;
        for (const h of hist) {
          if (h.need === null) { first = true; continue; }
          const x = P.x(h.k), y = P.y(h.need);
          if (first) { g.moveTo(x, y); first = false; } else g.lineTo(x, y);
          g.lineTo(P.x(h.k + 1), y);
        }
        g.strokeStyle = th.c[1]; g.lineWidth = 2; g.stroke();
        g.beginPath();
        hist.forEach((h, i) => { const x = P.x(h.k + 0.5), y = P.y(h.s); if (i) g.lineTo(x, y); else g.moveTo(x, y); });
        g.strokeStyle = th.accent; g.lineWidth = 1.6; g.stroke();
        for (const h of hist) if (h.sent && !h.ok) {
          const x = P.x(h.k + 0.5), y = P.y(h.s);
          D.line(g, x - 3, y - 3, x + 3, y + 3, th.bad, 2);
          D.line(g, x - 3, y + 3, x + 3, y - 3, th.bad, 2);
        }
        D.text(g, "\u2014 actual SINR", TR.x + 4, TR.y + TR.h + 14, { size: 10, color: th.accent });
        D.text(g, "\u2014 SINR the chosen modulation needs", TR.x + 90, TR.y + TR.h + 14, { size: 10, color: th.c[1] });
        D.text(g, "\u2717 lost", TR.x + TR.w - 36, TR.y + TR.h + 14, { size: 10, color: th.bad });
      }

      function drawConstellation(g) {
        const th = api.theme, { cx, cy, half } = CON;
        const cqi = used || (lastMod ? 0 : 1);
        D.text(g, cqi ? `Received symbols: ${phy.CQI[cqi - 1].mod}` : "Received symbols: nothing sent",
          cx - half, cy - half - 10, { size: 12, weight: 700, color: th.text });
        g.fillStyle = th.code;
        g.fillRect(cx - half, cy - half, 2 * half, 2 * half);
        if (!cqi) return;
        const lv = levels(phy.CQI[cqi - 1].qm), sc = half / 1.25;
        for (let i = 1; i < lv.L; i++) {
          const b = ((lv.v[i] + lv.v[i - 1]) / 2) * sc;
          D.line(g, cx + b, cy - half, cx + b, cy + half, D.alpha(th.muted, 0.35), 1);
          D.line(g, cx - half, cy + b, cx + half, cy + b, D.alpha(th.muted, 0.35), 1);
        }
        g.save();
        g.beginPath();
        g.rect(cx - half, cy - half, 2 * half, 2 * half);
        g.clip();
        for (const s of symbols) {
          const age = (k - s.born) / 20;
          D.circle(g, cx + s.x * sc, cy - s.y * sc, s.err ? 2.6 : 2, D.alpha(s.err ? th.bad : th.accent, 0.85 * (1 - age) + 0.1));
        }
        g.restore();
        for (const a of lv.v) for (const b of lv.v) {
          const x = cx + a * sc, y = cy - b * sc;
          D.line(g, x - 3, y, x + 3, y, th.text, 1.5);
          D.line(g, x, y - 3, x, y + 3, th.text, 1.5);
        }
        D.text(g, "+ ideal points   \u25cf received   \u25cf wrong side of a line", cx - half, cy + half + 14, { size: 10, color: th.muted });
        D.circle(g, cx - half + 168, cy + half + 10, 2.6, th.bad);
      }

      function drawStair(g) {
        const th = api.theme;
        const P = D.plot(ST, -10, 30, 0, 6);
        D.axes(g, P, th, { yticks: [0, 2, 4, 6], xticks: [-10, 0, 10, 20, 30], xfmt: (v) => `${U.num(v, 0)} dB`,
          title: "SINR \u2192 bits per symbol", ylabel: "bit/s/Hz" });
        g.beginPath();
        for (let s = -10; s <= 30; s += 0.5) { const x = P.x(s), y = P.y(phy.shannon(s)); if (s === -10) g.moveTo(x, y); else g.lineTo(x, y); }
        g.strokeStyle = th.muted; g.setLineDash([4, 3]); g.lineWidth = 1.2; g.stroke(); g.setLineDash([]);
        g.beginPath();
        let prev = 0;
        g.moveTo(P.x(-10), P.y(0));
        for (const e of phy.CQI) {
          g.lineTo(P.x(e.thr), P.y(prev));
          g.lineTo(P.x(e.thr), P.y(e.eff));
          prev = e.eff;
        }
        g.lineTo(P.x(30), P.y(prev));
        g.strokeStyle = th.accent; g.lineWidth = 2; g.stroke();
        D.line(g, P.x(sinr), ST.y, P.x(sinr), ST.y + ST.h, th.text, 1.2, [3, 2]);
        if (used) {
          const tooHigh = used > phy.sinrToCqi(sinr);
          D.circle(g, P.x(U.clamp(sinr, -10, 30)), P.y(phy.efficiency(used)), 6, tooHigh ? th.bad : th.good, th.bg, 2);
        }
        D.text(g, "- - Shannon limit", ST.x + 6, ST.y + 14, { size: 10, color: th.muted });
        D.text(g, "\u2014 5G CQI table", ST.x + 6, ST.y + 27, { size: 10, color: th.accent });
        D.text(g, `Throughput \u2248 ${thr.toFixed(0)} Mbit/s`, ST.x, 440, { size: 13, weight: 700, color: th.text });
      }

      for (let i = 0; i < 3; i++) slot();
      tSlots = k;
      report();
      return {
        update,
        step() { tSlots = k + 1; slot(); report(); },
        draw(g) { drawLink(g); drawTrace(g); drawConstellation(g); drawStair(g); },
        onChange() { report(); },
        clock: () => `slot ${k} \u00b7 one slot = 0.5 ms, shown at ${SLOTS_PER_S} slots per second`,
      };
    },
  });
})();
