/* Lesson 3 - TDD vs FDD: who may talk when, queues in both directions, and the guard period. */
(function () {
  "use strict";
  const { draw: D, U, phy } = Anim;

  const PATTERNS = ["DDDSU", "DDDDDDDSUU", "DDSUU", "DSUUU"];
  const SLOT_PX = 64;                 // px per slot on the timeline
  const NOW_X = 520;
  const MS_PER_S = 0.9;               // simulated ms per real second at 1x (slot = 0.5 ms)
  const RATE_FULL = 1000;             // Mbit/s if one direction had the whole carrier
  const PKT_MBIT = 0.12;              // one packet = 15 kB

  Anim.register("03_duplexing", {
    title: "Taking turns: TDD and FDD",
    intro: "The timeline shows who may talk in each slot: **blue = downlink** (to the phones), **orange = uplink** " +
      "(from the phones), grey = silent guard. Packets wait in the two queues until their direction gets a turn. " +
      "Switch to **FDD** to give each direction its own band. The lower picture shows why the guard period exists.",
    width: 800,
    height: 450,
    speeds: [0.25, 0.5, 1, 2, 4],
    controls: [
      { key: "mode", type: "select", label: "Duplexing", value: "tdd", options: [["tdd", "TDD: one band, take turns"], ["fdd", "FDD: two bands, both always on"]] },
      { key: "pattern", type: "select", label: "TDD pattern", value: "DDDSU", options: PATTERNS.map((p) => [p, p]) },
      { key: "dlLoad", type: "range", label: "Downlink traffic", min: 50, max: 1000, step: 50, value: 400, unit: "Mbit/s" },
      { key: "ulLoad", type: "range", label: "Uplink traffic", min: 10, max: 600, step: 10, value: 120, unit: "Mbit/s" },
      { key: "guard", type: "range", label: "Guard symbols", min: 1, max: 6, step: 1, value: 2 },
      { key: "radius", type: "range", label: "Distance of the far phone", min: 1, max: 30, step: 0.5, value: 6, unit: "km" },
      { type: "button", label: "Video-call evening (more uplink)", action: "uplinkHeavy" },
    ],

    create(api) {
      const p = api.p;
      const rnd = api.rng(3);
      let t = 0, qD = [], qU = [], sentD = [], sentU = [], waitsD = [], waitsU = [], nextD = 0, nextU = 0, lastSlot = -1;
      let servedD = 0, servedU = 0;

      const special = () => [14 - p.guard - 2, p.guard, 2];
      const slotLetter = (k) => (p.mode === "fdd" ? "F" : p.pattern[((k % p.pattern.length) + p.pattern.length) % p.pattern.length]);
      // fraction of a slot each direction can send (FDD: each direction has half the spectrum all the time)
      function share(letter, dir) {
        if (letter === "F") return 0.5;
        if (letter === dir) return 1;
        if (letter === "S") return dir === "D" ? special()[0] / 14 : special()[2] / 14;
        return 0;
      }
      const capPerSlot = (letter, dir) => (share(letter, dir) * RATE_FULL * 0.5) / 1000;   // Mbit per 0.5 ms slot

      function arrive(q, now) { q.push({ born: now, left: PKT_MBIT }); if (q.length > 400) q.shift(); }

      function serveSlot(k) {
        const letter = slotLetter(k);
        for (const [q, dir, sent, waits] of [[qD, "D", sentD, waitsD], [qU, "U", sentU, waitsU]]) {
          let cap = capPerSlot(letter, dir), sentHere = 0;
          while (cap > 1e-9 && q.length) {
            const pk = q[0], take = Math.min(cap, pk.left);
            pk.left -= take; cap -= take;
            if (pk.left <= 1e-9) {
              q.shift(); sentHere++;
              waits.push(k * 0.5 + 0.5 - pk.born);
              if (waits.length > 300) waits.shift();
            }
          }
          if (sentHere) sent.push({ k, n: sentHere });
          if (dir === "D") servedD += capPerSlot(letter, dir) - cap; else servedU += capPerSlot(letter, dir) - cap;
        }
        while (sentD.length && sentD[0].k < k - 12) sentD.shift();
        while (sentU.length && sentU[0].k < k - 12) sentU.shift();
      }

      function update(dt) {
        const dms = dt * MS_PER_S;
        const t1 = t + dms;
        // Poisson packet arrivals for both directions
        while (nextD <= t1) { arrive(qD, nextD); nextD += rnd.exp(PKT_MBIT / p.dlLoad * 1000); }
        while (nextU <= t1) { arrive(qU, nextU); nextU += rnd.exp(PKT_MBIT / p.ulLoad * 1000); }
        t = t1;
        const k = Math.floor(t / 0.5);
        while (lastSlot < k - 1) { lastSlot++; serveSlot(lastSlot); }
        report();
      }

      const mean = (a) => (a.length ? a.reduce((x, y) => x + y, 0) / a.length : NaN);

      function report() {
        const pat = p.pattern, sp = p.mode === "fdd" ? { dl: 0.5, ul: 0.5, guard: 0 } : phy.symbolSplit(pat, special());
        const capD = sp.dl * RATE_FULL, capU = sp.ul * RATE_FULL;
        const overD = p.dlLoad > capD, overU = p.ulLoad > capU;
        const letter = slotLetter(Math.floor(t / 0.5));
        let s;
        if (p.mode === "fdd") {
          s = "**FDD:** the downlink and the uplink each have their own 50 MHz band and **both talk in every slot**. " +
            "No packet waits for its turn, but each direction can never use more than its half, even when the other is idle.";
        } else {
          const now = letter === "D" ? "a **downlink** slot: the base station talks, the phones listen"
            : letter === "U" ? "an **uplink** slot: the phones talk, the base station listens"
            : "the **special** slot: a little downlink, then **silence** (the guard), then a little uplink";
          s = `**TDD ${pat}:** right now it is ${now}. The downlink gets **${U.pct(sp.dl, 0)}** of the time and the uplink **${U.pct(sp.ul, 0)}**, ` +
            "so uplink packets wait longer for their turn.";
        }
        if (overD) s += ` **The downlink queue keeps growing:** ${p.dlLoad} Mbit/s of traffic but only ${capD.toFixed(0)} Mbit/s of capacity.`;
        if (overU) s += ` **The uplink queue keeps growing:** ${p.ulLoad} Mbit/s of traffic but only ${capU.toFixed(0)} Mbit/s of capacity.`;
        const r = phy.guardRadiusKm(1, p.guard);
        if (p.mode === "tdd" && p.radius > r) s += ` **The far phone (${p.radius} km) is too far for a ${p.guard}-symbol guard** (max ${r.toFixed(1)} km): its uplink would crash into the next downlink.`;
        api.caption(s);
        api.stats([
          ["Capacity downlink / uplink", `${capD.toFixed(0)} / ${capU.toFixed(0)} Mbit/s`],
          ["Waiting packets downlink / uplink", `${qD.length} / ${qU.length}`],
          ["Average wait downlink", Number.isFinite(mean(waitsD)) ? U.ms(mean(waitsD)) : "measuring\u2026"],
          ["Average wait uplink", Number.isFinite(mean(waitsU)) ? U.ms(mean(waitsU)) : "measuring\u2026"],
          ["Theory: wait for a turn (no queue)", p.mode === "fdd" ? `${phy.meanWaitMs("D", 1, "D").toFixed(2)} ms both ways`
            : `${phy.meanWaitMs(pat, 1, "D", special()).toFixed(2)} / ${phy.meanWaitMs(pat, 1, "U", special()).toFixed(2)} ms`],
          ["Largest cell for this guard", `${r.toFixed(1)} km`],
        ]);
      }

      const xOf = (ms) => NOW_X + ((ms - t) / 0.5) * SLOT_PX;
      const COL = () => ({ D: api.theme.c[0], U: api.theme.c[1], G: D.alpha(api.theme.muted, 0.45) });

      function drawTimeline(g) {
        const th = api.theme, col = COL();
        D.text(g, p.mode === "fdd" ? "FDD: two bands at the same time" : `TDD pattern ${p.pattern}, repeating`, 14, 22, { size: 12, weight: 700, color: th.text });
        const k0 = Math.floor((t - (NOW_X / SLOT_PX) * 0.5) / 0.5) - 1, k1 = Math.ceil((t + ((800 - NOW_X) / SLOT_PX) * 0.5) / 0.5) + 1;
        const rows = p.mode === "fdd" ? [{ y: 34, h: 26, dir: "D" }, { y: 64, h: 26, dir: "U" }] : [{ y: 34, h: 56 }];
        g.save();
        g.beginPath(); g.rect(0, 30, 800, 64); g.clip();
        for (let k = k0; k <= k1; k++) {
          const x0 = xOf(k * 0.5), letter = slotLetter(k), past = (k + 1) * 0.5 <= t;
          for (const r of rows) {
            if (p.mode === "fdd") {
              g.fillStyle = D.alpha(col[r.dir], past ? 0.85 : 0.35);
              g.fillRect(x0 + 1, r.y, SLOT_PX - 2, r.h);
            } else {
              const segs = letter === "S" ? [["D", special()[0]], ["G", special()[1]], ["U", special()[2]]] : [[letter, 14]];
              let x = x0 + 1;
              for (const [c, n] of segs) {
                const w = ((SLOT_PX - 2) * n) / 14;
                g.fillStyle = c === "G" ? col.G : D.alpha(col[c], past ? 0.85 : 0.35);
                g.fillRect(x, r.y, w, r.h);
                x += w;
              }
              D.text(g, letter, x0 + SLOT_PX / 2, r.y + r.h / 2 + 5, { size: 14, weight: 700, color: "#fff", align: "center" });
            }
          }
          const sd = sentD.find((e) => e.k === k), su = sentU.find((e) => e.k === k);
          if (sd) D.text(g, `${sd.n}\u2193`, x0 + 5, 46 + (p.mode === "fdd" ? 0 : 0), { size: 10, weight: 700, color: "#fff" });
          if (su) D.text(g, `${su.n}\u2191`, x0 + 5, p.mode === "fdd" ? 76 : 84, { size: 10, weight: 700, color: "#fff" });
        }
        g.restore();
        D.line(g, NOW_X, 28, NOW_X, 96, th.text, 2);
        D.text(g, "now", NOW_X, 108, { size: 10, color: th.text, align: "center" });
        D.text(g, "\u2190 already sent (numbers = packets sent)", NOW_X - 24, 108, { size: 10, color: th.muted, align: "right" });
        D.text(g, "coming next \u2192", NOW_X + 24, 108, { size: 10, color: th.muted });
      }

      function drawQueues(g) {
        const th = api.theme, col = COL(), y0 = 128;
        const sp = p.mode === "fdd" ? { dl: 0.5, ul: 0.5 } : phy.symbolSplit(p.pattern, special());
        D.tower(g, 60, y0 + 92, 1.15, th.text, "Base station");
        for (let i = 0; i < 3; i++) D.phone(g, 470 + i * 26, y0 + 70, 0.9, th.text);
        D.text(g, "Phones", 496, y0 + 100, { size: 11, weight: 700, color: th.text, align: "center" });
        const letter = slotLetter(Math.floor(t / 0.5));
        const dlOn = p.mode === "fdd" || letter === "D" || letter === "S", ulOn = p.mode === "fdd" || letter === "U" || letter === "S";
        // downlink queue at the base station, uplink queue at the phones
        const lane = (y, q, color, label, on, rightToLeft, cap, load) => {
          D.text(g, label, 110, y - 6, { size: 11, weight: 700, color });
          D.text(g, `in ${load} \u00b7 out max ${cap.toFixed(0)} Mbit/s`, 440, y - 6, { size: 10, color: load > cap ? th.bad : th.muted, align: "right" });
          g.fillStyle = D.alpha(th.muted, 0.12);
          g.fillRect(110, y, 330, 18);
          const n = Math.min(q.length, 40);
          for (let i = 0; i < n; i++) {
            const x = rightToLeft ? 440 - 4 - (i + 1) * 8 : 110 + 4 + i * 8;
            g.fillStyle = color;
            g.fillRect(x, y + 3, 6, 12);
          }
          if (q.length > 40) D.text(g, `+${q.length - 40}`, rightToLeft ? 116 : 434, y + 13, { size: 10, weight: 700, color: th.bad, align: rightToLeft ? "left" : "right" });
          D.arrow(g, rightToLeft ? 440 : 110, y + 9 + 14, rightToLeft ? 110 : 440, y + 9 + 14, D.alpha(color, on ? 1 : 0.2), on ? 3 : 1.5, 8);
          D.label(g, on ? "sending" : "waiting for its turn", 275, y + 40, { size: 10, color: on ? "#fff" : th.muted, bg: on ? color : th.bg, border: on ? null : th.border });
        };
        lane(y0 + 10, qD, col.D, "Downlink queue \u2192", dlOn, false, sp.dl * RATE_FULL, p.dlLoad);
        lane(y0 + 80, qU, col.U, "\u2190 Uplink queue", ulOn, true, sp.ul * RATE_FULL, p.ulLoad);
      }

      function drawGuard(g) {
        const th = api.theme, col = COL(), y0 = 330;
        D.text(g, "Why the special slot needs a silent guard", 14, y0 - 22, { size: 12, weight: 700, color: th.text });
        const guardUs = p.guard * (1000 / 2 / 14);
        const rt = (2 * p.radius * 1000) / phy.C * 1e6, oneWay = rt / 2;
        const ulStart = guardUs - oneWay, clash = ulStart < oneWay;
        // time axis: from 30 us before the downlink ends to 40 us after the uplink should arrive
        const L = 118, R = 520, t0 = -30, t1 = Math.max(guardUs, oneWay) + 40;
        const x = (us) => L + ((us - t0) / (t1 - t0)) * (R - L);
        const rowY = [y0, y0 + 46];
        D.text(g, "base station", 14, rowY[0] + 12, { size: 10.5, weight: 700, color: th.text });
        D.text(g, `phone ${p.radius} km away`, 14, rowY[1] + 12, { size: 10.5, weight: 700, color: th.text });
        g.save();
        g.beginPath(); g.rect(L, y0 - 14, R - L, 80); g.clip();
        // base station: sends downlink until 0, guard, expects uplink from guardUs
        g.fillStyle = col.D; g.fillRect(x(t0), rowY[0], x(0) - x(t0), 16);
        g.fillStyle = col.G; g.fillRect(x(0), rowY[0], x(guardUs) - x(0), 16);
        g.fillStyle = col.U; g.fillRect(x(guardUs), rowY[0], x(t1) - x(guardUs), 16);
        // phone: hears downlink until oneWay, sends uplink from guardUs - oneWay (timing advance)
        g.fillStyle = D.alpha(col.D, 0.6); g.fillRect(x(t0), rowY[1], x(oneWay) - x(t0), 14);
        g.fillStyle = col.U; g.fillRect(x(ulStart), rowY[1] + 16, x(t1) - x(ulStart), 10);
        if (clash) { g.fillStyle = D.alpha(th.bad, 0.8); g.fillRect(x(ulStart), rowY[1], x(oneWay) - x(ulStart), 26); }
        g.restore();
        D.text(g, "guard", (x(0) + x(guardUs)) / 2, rowY[0] - 4, { size: 10, weight: 700, color: th.text, align: "center" });
        D.arrow(g, x(0), rowY[0] + 17, x(oneWay), rowY[1], D.alpha(col.D, 0.95), 1.5, 6);
        D.arrow(g, x(Math.max(ulStart, t0)), rowY[1] + 18, x(guardUs), rowY[0] + 16, D.alpha(col.U, 0.95), 1.5, 6);
        D.text(g, "receiving", x(t0) + 4, rowY[1] + 11, { size: 9.5, color: "#fff", weight: 700 });
        D.text(g, `round trip ${rt.toFixed(0)} µs, guard ${guardUs.toFixed(0)} µs`, L, y0 + 90, { size: 11, weight: 700, color: clash ? th.bad : th.good });
        D.label(g, clash ? "\u2717 too far: it must send while still receiving" : "\u2713 the round trip fits in the guard",
          R, y0 + 110, { size: 11, color: "#fff", bg: clash ? th.bad : th.good, align: "right" });
      }


      function drawShare(g) {
        const th = api.theme, col = COL(), x0 = 560, y0 = 128, w = 220;
        D.text(g, "Share of the air time", x0, y0 + 4, { size: 12, weight: 700, color: th.text });
        const sp = p.mode === "fdd" ? null : phy.symbolSplit(p.pattern, special());
        if (sp) {
          let x = x0;
          for (const [k, c, lab] of [["dl", col.D, "downlink"], ["guard", col.G, "guard"], ["ul", col.U, "uplink"]]) {
            g.fillStyle = c; g.fillRect(x, y0 + 14, w * sp[k], 22);
            x += w * sp[k];
          }
          D.text(g, `downlink ${U.pct(sp.dl, 0)}`, x0, y0 + 50, { size: 10.5, color: col.D, weight: 700 });
          D.text(g, `uplink ${U.pct(sp.ul, 0)}`, x0 + w, y0 + 50, { size: 10.5, color: col.U, weight: 700, align: "right" });
        } else {
          g.fillStyle = col.D; g.fillRect(x0, y0 + 14, w, 10);
          g.fillStyle = col.U; g.fillRect(x0, y0 + 27, w, 10);
          D.text(g, "each direction: 100% of the time, half the spectrum", x0, y0 + 50, { size: 10.5, color: th.text });
        }
        // waits
        const y1 = y0 + 78, wd = waitsD.length ? waitsD.reduce((a, b) => a + b, 0) / waitsD.length : 0, wu = waitsU.length ? waitsU.reduce((a, b) => a + b, 0) / waitsU.length : 0;
        D.text(g, "Average wait to be sent", x0, y1, { size: 12, weight: 700, color: th.text });
        const mx = Math.max(wd, wu, 2.5);
        [[wd, col.D, "downlink"], [wu, col.U, "uplink"]].forEach(([v, c, lab], i) => {
          const y = y1 + 12 + i * 26;
          g.fillStyle = D.alpha(th.muted, 0.15); g.fillRect(x0 + 60, y, w - 60, 14);
          g.fillStyle = c; g.fillRect(x0 + 60, y, ((w - 60) * Math.min(v, mx)) / mx, 14);
          D.text(g, lab, x0, y + 11, { size: 10.5, color: c, weight: 700 });
          D.text(g, v ? U.ms(v) : "\u2013", x0 + w, y + 11, { size: 10, color: th.text, align: "right" });
        });
      }

      // fill the timeline a little so the first frame is not empty
      for (let i = 0; i < 40; i++) update(0.05);
      report();
      return {
        update,
        draw(g) { drawTimeline(g); drawQueues(g); drawShare(g); drawGuard(g); },
        onChange(key) {
          if (key === "mode" || key === "pattern" || key === "guard") {
            waitsD = []; waitsU = [];
            api.log(p.mode === "fdd" ? "Switched to **FDD**: two 50 MHz bands" : `TDD pattern **${p.pattern}**, ${p.guard} guard symbol(s)`, "warn");
          }
          report();
        },
        action(name) {
          if (name === "uplinkHeavy") { api.set("ulLoad", 350); api.set("dlLoad", 300); api.log("Video-call evening: uplink traffic jumps to 350 Mbit/s", "warn"); }
        },
        clock: () => `t = ${t.toFixed(1)} ms \u00b7 one slot = 0.5 ms (30 kHz), shown slowed down`,
      };
    },
  });
})();
