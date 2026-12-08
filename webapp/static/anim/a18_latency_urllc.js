/* Lesson 18 - latency: follow one packet at a time, with HARQ retransmissions. */
(function () {
  "use strict";
  const { draw: D, U, phy } = Anim;

  const MS_PER_S = 0.6;              // simulated ms per real second at 1x
  const CORE = { x: 70, y: 96 }, GNB = { x: 362, y: 124 }, UE = { x: 708, y: 96 };
  const GANTT = { x: 60, y: 226, w: 725, h: 26 };
  const HISTO = { x: 60, y: 330, w: 650, h: 86 };
  const KIND = {
    transport: { label: "core \u2192 base station", c: 6 },
    wait: { label: "waiting for a slot", c: 1 },
    tx: { label: "on air", c: 0 },
    proc: { label: "decoding", c: 4 },
    harq: { label: "retransmission (HARQ)", c: 3 },
  };

  Anim.register("18_latency_urllc", {
    title: "A packet's journey",
    intro: "Follow one packet at a time from the core network to the phone. It travels to the base station, **waits** " +
      "for the next transmission opportunity, goes **over the air**, and is **decoded**. If decoding fails, the phone " +
      "asks for a **retransmission**. The bar below adds up every part; the red line is the latency target.",
    width: 800,
    height: 450,
    speeds: [0.25, 0.5, 1, 2, 4, 8],
    controls: [
      { key: "mu", type: "select", label: "Numerology", value: 1, options: [
        [0, "15 kHz (mu 0)"], [1, "30 kHz (mu 1)"], [2, "60 kHz (mu 2)"], [3, "120 kHz (mu 3)"]] },
      { key: "sym", type: "select", label: "Transmission length", value: 14, options: [
        [14, "14 symbols (full slot)"], [7, "7 symbols"], [4, "4 symbols"], [2, "2 symbols (mini-slot)"]] },
      { key: "bler", type: "select", label: "Block error rate", value: 0.1, options: [
        [0.3, "30%"], [0.1, "10%"], [0.01, "1%"], [0.001, "0.1%"]] },
      { key: "retx", type: "range", label: "Max retransmissions", min: 0, max: 4, step: 1, value: 3 },
      { key: "transport", type: "range", label: "Core network delay", min: 0, max: 3, step: 0.1, value: 0.5, unit: "ms" },
      { key: "target", type: "range", label: "Latency target", min: 0.5, max: 5, step: 0.5, value: 1, unit: "ms" },
      { type: "button", label: "eMBB settings", action: "embb" },
      { type: "button", label: "URLLC settings", action: "urllc" },
      { type: "button", label: "Send 10,000 packets instantly", action: "bulk" },
      { type: "button", label: "Clear statistics", action: "clear" },
    ],

    create(api) {
      const p = api.p;
      const rnd = api.rng(17);
      let pkt = null, pt = 0, gap = 0, id = 0, lat = [], lost = 0, batch = false;

      function newPacket() {
        const s = phy.sampleLatency(rnd, p.mu, p.bler, p.sym, p.retx, p.transport);
        const phases = [
          { kind: "transport", dur: s.transport },
          { kind: "wait", dur: s.align },
          { kind: "tx", dur: s.tx },
          { kind: "proc", dur: s.proc },
        ];
        const attempts = s.lost ? p.retx + 1 : s.retx + 1;
        for (let i = 1; i < attempts; i++) phases.push({ kind: "harq", dur: s.harq, attempt: i + 1 });
        let acc = 0;
        for (const ph of phases) { ph.start = acc; acc += ph.dur; }
        pkt = { id: ++id, phases, total: acc, lost: s.lost, attempts, done: false, unit: Math.max(s.tx, (1 / 2 ** p.mu) / 14) };
        pt = 0;
      }

      function finish() {
        pkt.done = true;
        if (pkt.lost) {
          lost++;
          api.log(`Packet #${pkt.id}: **lost** after ${pkt.attempts} attempts (${U.ms(pkt.total)})`, "bad");
        } else {
          lat.push(pkt.total);
          const ok = pkt.total <= p.target;
          api.log(`Packet #${pkt.id}: ${U.ms(pkt.total)}${pkt.attempts > 1 ? `, ${pkt.attempts - 1} retransmission${pkt.attempts > 2 ? "s" : ""}` : ""} \u2192 ` +
            (ok ? "meets the target" : "**misses the target**"), ok ? "good" : "warn");
        }
        gap = 0.45;
      }

      function clearStats(msg) {
        lat = []; lost = 0;
        if (msg) api.log(msg, "warn");
      }

      function update(dt) {
        if (!pkt) newPacket();
        if (pkt.done) {
          gap -= dt;
          if (gap <= 0) newPacket();
        } else {
          pt += dt * MS_PER_S;
          if (pt >= pkt.total) { pt = pkt.total; finish(); }
        }
        report();
      }

      function current() {
        if (!pkt) return null;
        let ph = pkt.phases[0];
        for (const x of pkt.phases) if (pt >= x.start) ph = x;
        return ph;
      }

      function report() {
        if (!pkt) return;
        const ph = current(), slot = 1 / 2 ** p.mu;
        let s;
        if (pkt.done) {
          s = pkt.lost
            ? `Packet #${pkt.id} was **lost**: all ${pkt.attempts} attempts failed. More retransmissions or a more robust modulation would help.`
            : `Packet #${pkt.id} delivered in **${U.ms(pkt.total)}**: ${pkt.total <= p.target ? "**meets**" : "**misses**"} the ${p.target} ms target.`;
        } else if (ph.kind === "transport") {
          s = `Packet #${pkt.id} travels from the core network to the base station: **${U.ms(ph.dur)}**. An edge server close to the base station shortens this.`;
        } else if (ph.kind === "wait") {
          s = `Waiting **${U.ms(ph.dur)}** for the next transmission opportunity. With ${p.sym}-symbol transmissions at ${15 * 2 ** p.mu} kHz ` +
            `one starts every ${U.ms(pkt.unit)}` + (p.sym > 2 ? "; mini-slots would start more often." : ".");
        } else if (ph.kind === "tx") {
          s = `On the air: ${p.sym} symbols at ${15 * 2 ** p.mu} kHz take **${U.ms(ph.dur)}**.`;
        } else if (ph.kind === "proc") {
          s = `The phone decodes the block (${U.ms(ph.dur)}, one slot of processing). ` +
            (pkt.attempts > 1 ? "**Decoding fails** this time." : "It succeeds.");
        } else {
          s = `**Retransmission ${ph.attempt - 1}:** the phone sent a NACK, the base station sends the block again and the phone decodes it: ` +
            `**+${U.ms(ph.dur)}** (a HARQ round trip of 4 slots of ${slot} ms). Each retransmission adds this much.`;
        }
        api.caption(s);
        const all = lat.length + lost;
        const within = lat.filter((v) => v <= p.target).length;
        const withLost = lat.concat(new Array(lost).fill(Infinity));
        api.stats([
          ["This packet so far", U.ms(pt)],
          ["Packets measured", all.toLocaleString("en")],
          [`Delivered within ${p.target} ms`, all ? U.pct(within / all, 3) : "\u2013"],
          ["Lost (all attempts failed)", all ? U.pct(lost / all, 3) : "\u2013"],
          ["99th / 99.9th percentile", all ? `${fmtP(withLost, 0.99)} / ${fmtP(withLost, 0.999)}` : "\u2013"],
          ["Theory: 1 \u2212 BLER^(retx+1)", U.pct(phy.reliability(p.bler, p.retx), 4)],
        ]);
      }
      function fmtP(arr, q) {
        const sorted = arr.slice().sort((a, b) => a - b);
        const v = sorted[Math.min(sorted.length - 1, Math.floor(q * sorted.length))];
        return Number.isFinite(v) ? U.ms(v) : "lost";
      }

      const scaleMax = () => {
        const slot = 1 / 2 ** p.mu, unit = Math.max((p.sym * slot) / 14, slot / 14);
        const worst = p.transport + unit + (p.sym * slot) / 14 + slot + p.retx * 4 * slot;
        return Math.min(Math.max(worst * 1.05, p.target * 1.6), 14);
      };

      function drawDiagram(g) {
        const th = api.theme;
        D.rr(g, CORE.x - 50, CORE.y - 26, 100, 52, 8);
        g.fillStyle = th.code; g.fill();
        g.strokeStyle = th.border; g.lineWidth = 1; g.stroke();
        D.text(g, "Core network", CORE.x, CORE.y - 4, { size: 11, weight: 700, color: th.text, align: "center" });
        D.text(g, "(internet side)", CORE.x, CORE.y + 11, { size: 10, color: th.muted, align: "center" });
        D.line(g, CORE.x + 50, CORE.y, GNB.x - 20, CORE.y, th.muted, 3);
        D.text(g, `fibre: ${U.ms(p.transport)}`, (CORE.x + GNB.x) / 2, CORE.y - 10, { size: 10, color: th.muted, align: "center" });
        D.tower(g, GNB.x, GNB.y, 1.25, th.text, "Base station");
        for (let i = 0; i < 4; i++) {
          g.beginPath();
          g.arc(GNB.x + 20, CORE.y, 10 + i * 12, -0.35, 0.35);
          g.strokeStyle = D.alpha(th.accent, 0.4 - i * 0.08);
          g.lineWidth = 2;
          g.stroke();
        }
        D.text(g, "radio", (GNB.x + UE.x) / 2, CORE.y - 10, { size: 10, color: th.muted, align: "center" });
        D.line(g, GNB.x + 20, CORE.y, UE.x - 20, CORE.y, D.alpha(th.accent, 0.5), 1.5, [4, 4]);
        D.phone(g, UE.x, UE.y, 1.6, th.text);
        D.text(g, "Phone", UE.x, UE.y + 34, { size: 11, weight: 700, color: th.text, align: "center" });
        if (!pkt) return;
        const ph = current(), f = ph.dur > 0 ? U.clamp((pt - ph.start) / ph.dur, 0, 1) : 1;
        const box = (x, y, color) => { D.rr(g, x - 13, y - 9, 26, 18, 4); g.fillStyle = color; g.fill(); D.text(g, `#${pkt.id}`, x, y + 4, { size: 9.5, weight: 700, color: "#fff", align: "center" }); };
        const c = th.c[KIND[ph.kind].c];
        if (pkt.done) {
          D.label(g, pkt.lost ? "\u2717 lost" : `\u2713 ${U.ms(pkt.total)}`, UE.x, UE.y - 36, { size: 13, color: "#fff", bg: pkt.lost ? th.bad : pkt.total <= p.target ? th.good : th.warn });
          return;
        }
        if (ph.kind === "transport") box(U.lerp(CORE.x + 60, GNB.x - 30, f), CORE.y, c);
        else if (ph.kind === "wait") {
          box(GNB.x, GNB.y - 64, c);
          const left = ph.dur * (1 - f);
          D.label(g, `next slot in ${U.ms(left)}`, GNB.x, GNB.y - 84, { size: 10.5, color: th.text, bg: th.bg, border: c });
        } else if (ph.kind === "tx") box(U.lerp(GNB.x + 30, UE.x - 30, f), CORE.y, c);
        else if (ph.kind === "proc") {
          box(UE.x - 40, UE.y, c);
          g.beginPath(); g.arc(UE.x, UE.y, 22, pt * 9, pt * 9 + 4); g.strokeStyle = c; g.lineWidth = 3; g.stroke();
          if (pkt.attempts > 1 && f > 0.8) D.label(g, "\u2717 decoding failed", UE.x, UE.y - 36, { size: 11, color: "#fff", bg: th.bad });
        } else {
          if (f < 0.35) {
            const x = U.lerp(UE.x - 30, GNB.x + 30, f / 0.35);
            D.label(g, "NACK", x, CORE.y + 24, { size: 10, color: "#fff", bg: th.bad });
            D.arrow(g, x + 20, CORE.y + 24, x - 24, CORE.y + 24, th.bad, 1.5, 6);
          } else if (f < 0.75) box(U.lerp(GNB.x + 30, UE.x - 30, (f - 0.35) / 0.4), CORE.y, c);
          else {
            box(UE.x - 40, UE.y, c);
            g.beginPath(); g.arc(UE.x, UE.y, 22, pt * 9, pt * 9 + 4); g.strokeStyle = c; g.lineWidth = 3; g.stroke();
          }
          const failsAgain = ph.attempt < pkt.attempts || pkt.lost;
          if (f > 0.9 && failsAgain) D.label(g, "\u2717 failed again", UE.x, UE.y - 36, { size: 11, color: "#fff", bg: th.bad });
          D.label(g, `attempt ${ph.attempt}`, UE.x, UE.y + 50, { size: 10, color: th.text, bg: th.bg });
        }
      }

      function drawGantt(g) {
        const th = api.theme, mx = scaleMax();
        const P = D.plot(GANTT, 0, mx, 0, 1);
        D.text(g, pkt ? `Packet #${pkt.id}: where the time goes` : "Where the time goes", GANTT.x, GANTT.y - 24, { size: 12, weight: 700, color: th.text });
        g.fillStyle = D.alpha(th.muted, 0.12);
        g.fillRect(GANTT.x, GANTT.y, GANTT.w, GANTT.h);
        if (pkt) {
          for (const ph of pkt.phases) {
            if (pt <= ph.start) break;
            const x1 = P.x(ph.start), x2 = P.x(Math.min(pt, ph.start + ph.dur));
            g.fillStyle = th.c[KIND[ph.kind].c];
            g.fillRect(x1, GANTT.y, Math.max(x2 - x1, 0.5), GANTT.h);
            g.strokeStyle = th.bg; g.lineWidth = 1; g.strokeRect(x1, GANTT.y, Math.max(x2 - x1, 0.5), GANTT.h);
          }
        }
        const step = mx > 8 ? 2 : mx > 4 ? 1 : mx > 2 ? 0.5 : 0.25;
        for (let v = 0; v <= mx + 1e-9; v += step) {
          D.line(g, P.x(v), GANTT.y + GANTT.h, P.x(v), GANTT.y + GANTT.h + 4, th.muted, 1);
          D.text(g, `${v} ms`, P.x(v), GANTT.y + GANTT.h + 15, { size: 10, color: th.muted, align: "center" });
        }
        const xt = P.x(p.target);
        D.line(g, xt, GANTT.y - 6, xt, GANTT.y + GANTT.h + 4, th.bad, 2, [4, 3]);
        D.label(g, `target ${p.target} ms`, xt, GANTT.y - 6, { size: 10, color: "#fff", bg: th.bad });
        let lx = GANTT.x;
        for (const k of Object.keys(KIND)) {
          g.fillStyle = th.c[KIND[k].c];
          g.fillRect(lx, 290, 10, 10);
          D.text(g, KIND[k].label, lx + 14, 299, { size: 10, color: th.text });
          lx += 30 + KIND[k].label.length * 5.4;
        }
      }

      function drawHisto(g) {
        const th = api.theme, mx = scaleMax(), bins = 40, counts = new Array(bins).fill(0);
        for (const v of lat) counts[Math.min(bins - 1, Math.floor((v / mx) * bins))]++;
        const top = Math.max(...counts, lost, 1);
        const hscale = (c) => (c ? (Math.log10(1 + c) / Math.log10(1 + top)) * HISTO.h : 0);
        D.text(g, `All packets so far: ${(lat.length + lost).toLocaleString("en")} (bar height on a log scale)`, HISTO.x, HISTO.y - 8, { size: 12, weight: 700, color: th.text });
        g.strokeStyle = th.border;
        g.strokeRect(HISTO.x, HISTO.y, HISTO.w, HISTO.h);
        const bw = HISTO.w / bins;
        counts.forEach((c, i) => {
          const hh = hscale(c), late = ((i + 0.5) / bins) * mx > p.target;
          g.fillStyle = late ? th.warn : th.good;
          g.fillRect(HISTO.x + i * bw + 1, HISTO.y + HISTO.h - hh, bw - 2, hh);
        });
        const xt = HISTO.x + (p.target / mx) * HISTO.w;
        D.line(g, xt, HISTO.y, xt, HISTO.y + HISTO.h, th.bad, 2, [4, 3]);
        const lh = hscale(lost);
        g.fillStyle = th.bad;
        g.fillRect(HISTO.x + HISTO.w + 30, HISTO.y + HISTO.h - lh, 30, lh);
        D.text(g, "lost", HISTO.x + HISTO.w + 45, HISTO.y + HISTO.h + 13, { size: 10, color: th.bad, align: "center" });
        D.text(g, "0 ms", HISTO.x, HISTO.y + HISTO.h + 13, { size: 10, color: th.muted });
        D.text(g, `${mx.toFixed(1)} ms`, HISTO.x + HISTO.w, HISTO.y + HISTO.h + 13, { size: 10, color: th.muted, align: "right" });
        const all = lat.length + lost, within = lat.filter((v) => v <= p.target).length;
        if (all) D.text(g, `${U.pct(within / all, 2)} within ${p.target} ms`, HISTO.x + 6, HISTO.y + 14, { size: 11, weight: 700, color: th.text });
      }

      function preset(kind) {
        batch = true;
        const v = kind === "urllc" ? { mu: 3, sym: 2, bler: 0.001, retx: 1, transport: 0.5 } : { mu: 1, sym: 14, bler: 0.1, retx: 3, transport: 0.5 };
        for (const [k, val] of Object.entries(v)) api.set(k, val);
        batch = false;
        clearStats(kind === "urllc"
          ? "**URLLC settings**: 120 kHz, 2-symbol mini-slots, 0.1% BLER, 1 retransmission"
          : "**eMBB settings**: 30 kHz, full 14-symbol slots, 10% BLER, 3 retransmissions");
        newPacket();
      }

      newPacket();
      report();
      return {
        update,
        step() {
          if (!pkt || pkt.done) { newPacket(); report(); return; }
          const next = pkt.phases.find((x) => x.start > pt + 1e-12);
          pt = next ? next.start : pkt.total;
          if (pt >= pkt.total) finish();
          report();
        },
        draw(g) { drawDiagram(g); drawGantt(g); drawHisto(g); },
        onChange(key) {
          if (batch) return;
          if (key !== "target") { clearStats("Settings changed: statistics cleared"); newPacket(); }
          report();
        },
        action(name) {
          if (name === "embb" || name === "urllc") preset(name);
          if (name === "clear") clearStats("Statistics cleared");
          if (name === "bulk") {
            for (let i = 0; i < 10000; i++) {
              const s = phy.sampleLatency(rnd, p.mu, p.bler, p.sym, p.retx, p.transport);
              if (s.lost) lost++; else lat.push(s.total);
            }
            if (lat.length > 300000) lat = lat.slice(-300000);
            api.log("Sent 10,000 packets instantly", "good");
          }
          report();
        },
        clock: () => `slow motion: 1 s shows ${MS_PER_S} ms`,
      };
    },
  });
})();
