/* Lesson 12 - MAC scheduling: watch the scheduler decide, slot by slot. */
(function () {
  "use strict";
  const { draw: D, U, phy } = Anim;

  const SLOTS_PER_S = 2;
  const BS = { x: 38, y: 178 };
  const ROWS = [70, 136, 202, 268];
  const XMIN = 92, XMAX = 252;
  const sinrAt = (x) => 30 - ((x - XMIN) / (XMAX - XMIN)) * 32;
  const xAt = (s) => XMIN + ((30 - s) / 32) * (XMAX - XMIN);
  const NAMES = {
    round_robin: "Round robin",
    max_ci: "Max C/I",
    proportional_fair: "Proportional fair",
  };

  Anim.register("12_scheduling", {
    title: "Who gets the next slot?",
    intro: "Every 0.5 ms the base station gives the whole carrier to one phone. Each phone's channel flickers (bars " +
      "under the phones). The table shows what the scheduler sees in this slot and **why** it picks the winner. " +
      "**Drag the phones** closer or farther, or switch the policy.",
    width: 800,
    height: 450,
    draggable: true,
    speeds: [0.5, 1, 2, 4, 16, 64],
    controls: [
      { key: "policy", type: "select", label: "Scheduling policy", value: "proportional_fair", options: [
        ["round_robin", "Round robin: take turns"], ["max_ci", "Max C/I: best channel right now"],
        ["proportional_fair", "Proportional fair: best compared with its own average"]] },
      { key: "users", type: "range", label: "Phones", min: 2, max: 4, step: 1, value: 4 },
      { key: "fading", type: "select", label: "Channels change", value: "fast", options: [["slow", "Slowly"], ["fast", "Quickly"]] },
      { key: "tc", type: "range", label: "Proportional fair memory", min: 10, max: 500, step: 10, value: 50, unit: "slots",
        help: "How many slots the running average covers." },
      { type: "button", label: "Reset counters", action: "reset" },
    ],

    create(api) {
      const p = api.p;
      const rnd = api.rng(21);
      const ues = [22, 14, 8, 2].map((s, i) => ({ x: xAt(s), y: ROWS[i], hr: 1, hi: 0, inst: s, rate: 0, avg: 1 }));
      let tSlots = 0, k = 0, rr = -1, served, slotsWon, since, total, hist = [], decision = null, drag = -1;

      function reset(msg) {
        served = [0, 0, 0, 0]; slotsWon = [0, 0, 0, 0]; since = [0, 0, 0, 0]; total = 0; hist = [];
        // start each average at the phone's fair share of its typical rate
        ues.forEach((u) => { u.avg = Math.max(phy.rateMbps(sinrAt(u.x), 1, 100) / p.users, 1); });
        if (msg) api.log(msg, "warn");
      }
      reset();

      function slot() {
        const n = p.users, rho = p.fading === "slow" ? 0.97 : 0.6, sd = Math.sqrt((1 - rho * rho) / 2);
        const active = ues.slice(0, n);
        for (const u of active) {
          u.hr = rho * u.hr + sd * rnd.gauss();
          u.hi = rho * u.hi + sd * rnd.gauss();
          u.inst = sinrAt(u.x) + phy.linToDb(u.hr * u.hr + u.hi * u.hi);
          u.rate = phy.rateMbps(u.inst, 1, 100);
        }
        let w = 0;
        const metric = active.map((u) => (p.policy === "max_ci" ? u.rate : p.policy === "proportional_fair" ? u.rate / u.avg : 0));
        if (p.policy === "round_robin") { rr = (rr + 1) % n; w = rr; }
        else for (let i = 1; i < n; i++) if (metric[i] > metric[w]) w = i;
        decision = { k, w, rows: active.map((u, i) => ({ inst: u.inst, rate: u.rate, avg: u.avg, metric: metric[i] })) };
        active.forEach((u, i) => { u.avg = (1 - 1 / p.tc) * u.avg + (1 / p.tc) * (i === w ? u.rate : 0); });
        served[w] += active[w].rate * 0.5e-3;
        slotsWon[w]++;
        total++;
        for (let i = 0; i < n; i++) since[i] = i === w ? 0 : since[i] + 1;
        hist.push({ w, rate: active[w].rate });
        if (hist.length > 50) hist.shift();
        k++;
      }

      const thr = (i) => (total ? served[i] / (total * 0.5e-3) : 0);

      function report() {
        if (!decision) return;
        const n = p.users, d = decision, wr = d.rows[d.w];
        const best = d.rows.reduce((b, r, i) => (r.rate > d.rows[b].rate ? i : b), 0);
        let s;
        if (p.policy === "round_robin") {
          s = `Round robin: it is simply **UE${d.w + 1}'s turn**. Its channel is at ${U.num(wr.inst, 1)} dB now, so the slot carries ` +
            `**${wr.rate.toFixed(0)} Mbit/s**` + (best !== d.w ? `, while UE${best + 1} could have used ${d.rows[best].rate.toFixed(0)} Mbit/s.` : ", the best choice this time.");
        } else if (p.policy === "max_ci") {
          s = `Max C/I serves the best channel right now: **UE${d.w + 1}** at ${U.num(wr.inst, 1)} dB (**${wr.rate.toFixed(0)} Mbit/s**).`;
        } else {
          s = `Proportional fair divides each phone's rate now by its own average. **UE${d.w + 1}** wins with ` +
            `**${wr.metric.toFixed(1)}\u00d7** its average: a good moment for it.`;
          if (best !== d.w) s += ` UE${best + 1} has a higher rate (${d.rows[best].rate.toFixed(0)} Mbit/s) but that is normal for it.`;
        }
        const starving = since.slice(0, n).map((v, i) => [v, i]).filter(([v]) => v > 40).sort((a, b) => b[0] - a[0])[0];
        if (starving) s += ` **UE${starving[1] + 1} has not been served for ${starving[0]} slots.**`;
        api.caption(s);
        const tp = ues.slice(0, n).map((_, i) => thr(i));
        api.stats([
          ["Policy", NAMES[p.policy]],
          ["Total throughput", `${tp.reduce((a, b) => a + b, 0).toFixed(0)} Mbit/s`],
          ["Fairness (Jain, 1 = equal)", phy.jain(tp).toFixed(3)],
          ["Slots simulated", String(total)],
        ]);
      }

      function update(dt) {
        tSlots += dt * SLOTS_PER_S;
        while (k < Math.floor(tSlots)) slot();
        report();
      }

      function drawCell(g) {
        const th = api.theme, n = p.users;
        D.text(g, "The cell", 12, 22, { size: 12, weight: 700, color: th.text });
        D.text(g, "near", XMIN - 6, 304, { size: 10, color: th.muted });
        D.text(g, "cell edge", XMAX - 38, 304, { size: 10, color: th.muted });
        D.arrow(g, XMIN + 20, 300, XMAX - 44, 300, th.muted, 1, 5);
        D.tower(g, BS.x, BS.y + 20, 1.1, th.text);
        const flash = U.clamp(1 - (tSlots - (k - 1)), 0, 1);
        ues.slice(0, n).forEach((u, i) => {
          const c = th.c[i];
          if (decision && decision.w === i) D.line(g, BS.x, BS.y - 24, u.x - 10, u.y, D.alpha(c, 0.35 + 0.6 * flash), 3 + 3 * flash);
          D.phone(g, u.x, u.y, 1.05, c);
          D.text(g, `UE${i + 1}`, u.x + 12, u.y - 4, { size: 11, weight: 700, color: c });
          D.text(g, `avg ${U.num(sinrAt(u.x), 0)} dB`, u.x + 12, u.y + 9, { size: 10, color: th.muted });
          const bw = U.clamp((u.inst + 5) / 40, 0, 1) * 70;
          g.fillStyle = D.alpha(th.muted, 0.2);
          g.fillRect(u.x - 10, u.y + 17, 70, 6);
          g.fillStyle = c;
          g.fillRect(u.x - 10, u.y + 17, bw, 6);
        });
      }

      function drawTable(g) {
        const th = api.theme, x0 = 290, d = decision;
        D.text(g, `Slot ${d ? d.k : 0}: who gets it?`, x0, 22, { size: 12, weight: 700, color: th.text });
        D.text(g, p.policy === "round_robin" ? "rule: next in turn" : p.policy === "max_ci" ? "rule: highest rate now" : "rule: highest (rate now \u00f7 own average)",
          786, 22, { size: 10.5, color: th.muted, align: "right" });
        const cols = [x0, x0 + 60, x0 + 170, x0 + 290, x0 + 400];
        ["phone", "channel now", "rate if chosen", "average so far", p.policy === "proportional_fair" ? "rate \u00f7 average" : p.policy === "max_ci" ? "score" : ""]
          .forEach((h, i) => D.text(g, h, cols[i], 44, { size: 10, weight: 700, color: th.muted }));
        if (!d) return;
        d.rows.forEach((r, i) => {
          const y = 52 + i * 26, win = i === d.w, c = th.c[i];
          if (win) { D.rr(g, x0 - 6, y, 502, 24, 5); g.fillStyle = D.alpha(c, 0.18); g.fill(); }
          D.text(g, `UE${i + 1}`, cols[0], y + 16, { size: 11, weight: 700, color: c });
          D.text(g, `${U.num(r.inst, 1)} dB`, cols[1], y + 16, { size: 11, color: th.text });
          D.text(g, `${r.rate.toFixed(0)} Mbit/s`, cols[2], y + 16, { size: 11, color: th.text });
          D.text(g, `${r.avg.toFixed(0)} Mbit/s`, cols[3], y + 16, { size: 11, color: th.text });
          const m = p.policy === "proportional_fair" ? `${r.metric.toFixed(2)}\u00d7` : p.policy === "max_ci" ? `${r.metric.toFixed(0)}` : "";
          D.text(g, win ? `${m}  \u25c0 served` : m, cols[4], y + 16, { size: 11, weight: win ? 700 : 400, color: win ? c : th.text });
        });
      }

      function drawHistory(g) {
        const th = api.theme, x0 = 290, y0 = 168, w = 496, hgt = 110;
        D.text(g, "Last 50 slots (bar height = data sent in that slot)", x0, y0 - 4, { size: 11, weight: 700, color: th.text });
        g.strokeStyle = th.border;
        g.strokeRect(x0, y0 + 2, w, hgt);
        const bw = w / 50;
        hist.forEach((h, i) => {
          const bh = U.clamp(h.rate / 600, 0, 1) * (hgt - 6);
          g.fillStyle = th.c[h.w];
          g.fillRect(x0 + (50 - hist.length + i) * bw + 1, y0 + 2 + hgt - bh, bw - 2, bh);
        });
      }

      function drawTotals(g) {
        const th = api.theme, n = p.users, x0 = 20, y0 = 318;
        D.text(g, "Since the last reset", x0, y0, { size: 12, weight: 700, color: th.text });
        const tp = ues.slice(0, n).map((_, i) => thr(i)), mx = Math.max(...tp, 1);
        tp.forEach((v, i) => {
          const y = y0 + 10 + i * 28;
          D.text(g, `UE${i + 1}`, x0, y + 13, { size: 11, weight: 700, color: th.c[i] });
          g.fillStyle = D.alpha(th.c[i], 0.85);
          g.fillRect(x0 + 40, y + 3, (v / mx) * 360, 14);
          D.text(g, `${v.toFixed(1)} Mbit/s \u00b7 ${U.pct(total ? slotsWon[i] / total : 0, 0)} of slots`, x0 + 410, y + 14, { size: 11, color: th.text });
        });
        const sum = tp.reduce((a, b) => a + b, 0);
        D.text(g, `Total ${sum.toFixed(0)} Mbit/s`, 786, y0 + 26, { size: 15, weight: 700, color: th.text, align: "right" });
        D.text(g, `Fairness ${phy.jain(tp).toFixed(2)}`, 786, y0 + 50, { size: 13, weight: 700, color: th.text, align: "right" });
        D.text(g, "(1.00 = everyone equal)", 786, y0 + 66, { size: 10, color: th.muted, align: "right" });
      }

      slot();
      tSlots = k;
      report();
      return {
        update,
        step() { tSlots = k + 1; slot(); report(); },
        draw(g) { drawCell(g); drawTable(g); drawHistory(g); drawTotals(g); },
        onChange(key) {
          if (key === "policy") reset(`Policy changed to **${NAMES[p.policy]}**: counters reset`);
          if (key === "users") { rr = -1; reset(`${p.users} phones: counters reset`); }
          report();
        },
        action(name) { if (name === "reset") { reset("Counters reset"); report(); } },
        pointerDown(x, y) {
          drag = ues.slice(0, p.users).findIndex((u) => Math.hypot(u.x - x, u.y - y) < 22);
          return drag >= 0;
        },
        pointerMove(x) {
          if (drag < 0) return;
          ues[drag].x = U.clamp(x, XMIN, XMAX);
        },
        pointerUp() {
          if (drag >= 0) api.log(`UE${drag + 1} moved: average SINR now ${U.num(sinrAt(ues[drag].x), 0)} dB`);
          drag = -1;
        },
        cursor: (x, y) => (ues.slice(0, p.users).some((u) => Math.hypot(u.x - x, u.y - y) < 22) ? "grab" : ""),
        clock: () => `slot ${k} \u00b7 shown at ${SLOTS_PER_S} slots per second (real: 2000)`,
      };
    },
  });
})();
