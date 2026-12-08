/* Lesson 14 - error correction and HARQ: retries that build on each other. */
(function () {
  "use strict";
  const { draw: D, U, phy } = Anim;

  const BS = { x: 70, y: 112 }, UE = { x: 520, y: 98 };
  const PHASE = { send: 1.1, decode: 0.6, reply: 0.9, pause: 0.5 };   // seconds at 1x
  const BITS = { x: 556, y: 64, cell: 24 };

  Anim.register("14_harq", {
    title: "Fixing errors and asking again",
    intro: "The base station sends a data block. The phone tries to decode it. The **bar** shows how close it is to " +
      "decoding (it must reach the line). If it fails, the phone replies **NACK** and the block is sent again. With " +
      "**combining**, the phone keeps what it got from every try, so the bar keeps growing. On the right, **click a " +
      "bit** to flip it and watch the Hamming code fix it.",
    width: 800,
    height: 450,
    draggable: false,
    speeds: [0.5, 1, 2, 4, 8],
    controls: [
      { key: "sinr", type: "range", label: "Signal quality (SINR)", min: -4, max: 14, step: 0.5, value: 4, unit: "dB" },
      { key: "cqi", type: "range", label: "Modulation and coding (CQI)", min: 1, max: 15, step: 1, value: 8,
        format: (v) => `CQI ${v} \u00b7 ${phy.CQI[v - 1].mod}, needs ${U.num(phy.CQI[v - 1].thr, 1)} dB` },
      { key: "mode", type: "select", label: "When a try fails", value: "chase", options: [
        ["none", "Throw it away, start over"], ["chase", "Chase: add the same copy again"], ["ir", "Incremental redundancy: send new extra bits"]] },
      { key: "maxTx", type: "range", label: "Maximum tries", min: 1, max: 6, step: 1, value: 4 },
      { key: "fading", type: "check", label: "Signal changes from try to try (fading)", value: true },
      { type: "button", label: "New data bits", action: "newBits" },
      { type: "button", label: "Clear statistics", action: "clear" },
    ],

    create(api) {
      const p = api.p;
      const rnd = api.rng(13);
      let blk = null, phase = "send", pt = 0, id = 0, stats, history = [];
      let data = [1, 0, 1, 1], code = phy.hammingEncode(data), rx = code.slice(), flips = new Set();

      function clearStats() { stats = { blocks: 0, byTry: [0, 0, 0, 0, 0, 0], lost: 0, tries: 0 }; history = []; }
      clearStats();

      function newBlock() {
        blk = { id: ++id, tries: [], ok: false, done: false };
        startTry();
      }
      function startTry() {
        let s = p.sinr;
        if (p.fading) { const h = (rnd.gauss() ** 2 + rnd.gauss() ** 2) / 2; s += phy.linToDb(Math.max(h, 1e-6)); }
        blk.tries.push(s);
        phase = "send"; pt = 0;
      }
      const effective = () => phy.combinedSinrDb(blk.tries, p.mode, phy.CQI[p.cqi - 1].qm);
      function decide() {
        const eff = effective(), pOk = 1 - phy.bler(eff, p.cqi);
        blk.eff = eff; blk.pOk = pOk;
        blk.ok = rnd() < pOk;
        const n = blk.tries.length;
        if (blk.ok) {
          api.log(`Block #${blk.id}: decoded on try **${n}**${n > 1 ? ` (combined ${U.num(eff, 1)} dB)` : ""} \u2192 ACK`, "good");
        } else if (n >= p.maxTx) {
          api.log(`Block #${blk.id}: **lost** after ${n} tries`, "bad");
        } else {
          api.log(`Block #${blk.id}: try ${n} failed (${U.num(blk.tries[n - 1], 1)} dB) \u2192 NACK`, "warn");
        }
      }
      function finish() {
        const n = blk.tries.length;
        stats.blocks++; stats.tries += n;
        if (blk.ok) stats.byTry[n - 1]++; else stats.lost++;
        history.push({ ok: blk.ok, n });
        if (history.length > 30) history.shift();
        blk.done = true;
      }

      function update(dt) {
        if (!blk) newBlock();
        pt += dt;
        if (phase === "send" && pt >= PHASE.send) { phase = "decode"; pt = 0; }
        else if (phase === "decode" && pt >= PHASE.decode) { decide(); phase = "reply"; pt = 0; }
        else if (phase === "reply" && pt >= PHASE.reply) {
          if (blk.ok || blk.tries.length >= p.maxTx) { finish(); phase = "pause"; pt = 0; }
          else startTry();
        } else if (phase === "pause" && pt >= PHASE.pause) newBlock();
        report();
      }

      function report() {
        if (!blk) return;
        const n = blk.tries.length, e = phy.CQI[p.cqi - 1];
        const eff = effective(), need = e.thr;
        let s;
        if (phase === "send") {
          s = `Try **${n}** of block #${blk.id}: the base station sends it with **${e.mod}**, which needs about ${U.num(need, 1)} dB. ` +
            `This copy arrives at **${U.num(blk.tries[n - 1], 1)} dB**.`;
          if (n > 1 && p.mode === "chase") s += " It is the **same copy** as before, so the phone can add them together.";
          if (n > 1 && p.mode === "ir") s += " It carries **new extra bits**, so the code gets stronger with every try.";
          if (n > 1 && p.mode === "none") s += " The phone threw the old copy away, so this try is on its own.";
        } else if (phase === "decode") {
          s = n > 1 && p.mode !== "none"
            ? `The phone combines all ${n} copies: together they are worth **${U.num(eff, 1)} dB**. Decoding\u2026`
            : `The phone tries to decode this copy (${U.num(eff, 1)} dB). Decoding\u2026`;
        } else if (blk.ok) {
          s = `Decoded! The phone sends **ACK** ("got it"). ${n > 1 ? `It took ${n} tries.` : "First time right."}`;
        } else if (n >= p.maxTx) {
          s = `Still not decodable after **${n}** tries, the maximum. The block is **lost**; a higher layer (or the app) has to deal with it.`;
        } else {
          s = `Decoding failed: the bar did not reach the line. The phone sends **NACK** ("not OK") and the base station will send it again.` +
            (p.mode === "none" ? " The phone **drops** what it received." : " The phone **keeps** what it received.");
        }
        api.caption(s);
        const done = stats.blocks;
        api.stats([
          ["Blocks sent", String(done)],
          ["Decoded on the first try", done ? U.pct(stats.byTry[0] / done, 0) : "\u2013"],
          ["Rescued by a retry", done ? U.pct(stats.byTry.slice(1).reduce((a, b) => a + b, 0) / done, 0) : "\u2013"],
          ["Lost", done ? U.pct(stats.lost / done, 1) : "\u2013"],
          ["Average tries per block", done ? (stats.tries / done).toFixed(2) : "\u2013"],
        ]);
      }

      function drawLink(g) {
        const th = api.theme;
        D.tower(g, BS.x, BS.y, 1.3, th.text, "Base station");
        D.phone(g, UE.x, UE.y, 1.6, th.text);
        D.text(g, "Phone", UE.x, UE.y + 36, { size: 11, weight: 700, color: th.text, align: "center" });
        D.line(g, BS.x + 22, 74, UE.x - 22, 74, D.alpha(th.muted, 0.4), 1, [4, 4]);
        if (!blk) return;
        const n = blk.tries.length, c = th.c[(blk.id - 1) % 4];
        if (phase === "send") {
          const x = U.lerp(BS.x + 30, UE.x - 60, Math.min(pt / PHASE.send, 1));
          D.rr(g, x, 62, 52, 24, 5); g.fillStyle = c; g.fill();
          D.text(g, `#${blk.id} try ${n}`, x + 26, 78, { size: 10, weight: 700, color: "#fff", align: "center" });
        } else if (phase === "decode") {
          g.beginPath(); g.arc(UE.x, UE.y, 26, pt * 8, pt * 8 + 4); g.strokeStyle = c; g.lineWidth = 3; g.stroke();
        } else if (phase === "reply" || phase === "pause") {
          const f = phase === "reply" ? Math.min(pt / PHASE.reply, 1) : 1;
          const x = U.lerp(UE.x - 30, BS.x + 40, f);
          const ok = blk.ok, lost = !ok && n >= p.maxTx;
          D.label(g, ok ? "ACK \u2713" : lost ? "lost \u2717" : "NACK \u2717", lost ? UE.x - 40 : x, 50, { size: 12, color: "#fff", bg: ok ? th.good : th.bad });
        }
      }

      function drawMeter(g) {
        const th = api.theme, x0 = 40, y0 = 196, w = 460, hgt = 26;
        D.text(g, "How close is the phone to decoding the block?", x0, y0 - 20, { size: 12, weight: 700, color: th.text });
        if (!blk) return;
        const need = phy.CQI[p.cqi - 1].thr, lo = -8, hi = 22;
        const sx = (v) => x0 + ((U.clamp(v, lo, hi) - lo) / (hi - lo)) * w;
        g.fillStyle = D.alpha(th.muted, 0.15); g.fillRect(x0, y0, w, hgt);
        // stacked contributions of each try
        const upto = phase === "send" ? blk.tries.length - 1 : blk.tries.length;
        let prev = lo;
        for (let i = 0; i < upto; i++) {
          const val = p.mode === "none" ? blk.tries[i] : phy.combinedSinrDb(blk.tries.slice(0, i + 1), p.mode, phy.CQI[p.cqi - 1].qm);
          const start = p.mode === "none" ? lo : prev;
          if (p.mode === "none" && i < upto - 1) continue;
          g.fillStyle = D.alpha(th.c[i % th.c.length], 0.85);
          g.fillRect(sx(start), y0, Math.max(sx(val) - sx(start), 0), hgt);
          if (sx(val) - sx(start) > 30) D.text(g, `try ${i + 1}`, (sx(start) + sx(val)) / 2, y0 + 17, { size: 10, weight: 700, color: "#fff", align: "center" });
          prev = Math.max(val, prev);
        }
        const xn = sx(need);
        D.line(g, xn, y0 - 6, xn, y0 + hgt + 6, th.text, 2.5);
        D.text(g, `needed for ${phy.CQI[p.cqi - 1].mod}: ${U.num(need, 1)} dB`, xn, y0 + hgt + 18, { size: 10, weight: 700, color: th.text, align: "center" });
        for (const v of [-5, 0, 5, 10, 15, 20]) D.text(g, `${U.num(v, 0)}`, sx(v), y0 - 2, { size: 9, color: th.muted, align: "center" });
        if (phase !== "send") D.text(g, `chance to decode now: ${U.pct(1 - phy.bler(effective(), p.cqi), 0)}`, x0 + w, y0 + hgt + 18, { size: 10, color: th.muted, align: "right" });
      }

      function drawHistory(g) {
        const th = api.theme, x0 = 40, y0 = 280, w = 460;
        D.text(g, "Last 30 blocks (number = tries needed)", x0, y0, { size: 12, weight: 700, color: th.text });
        history.forEach((h, i) => {
          const x = x0 + i * (w / 30);
          g.fillStyle = h.ok ? (h.n === 1 ? th.good : th.warn) : th.bad;
          g.fillRect(x, y0 + 10, w / 30 - 3, 22);
          D.text(g, h.ok ? String(h.n) : "\u2717", x + (w / 30 - 3) / 2, y0 + 25, { size: 10, weight: 700, color: "#fff", align: "center" });
        });
        D.text(g, "green = first try, amber = rescued by a retry, red = lost", x0, y0 + 48, { size: 10, color: th.muted });
        // tries distribution
        const y1 = y0 + 78, done = Math.max(stats.blocks, 1);
        D.text(g, "Decoded on try\u2026", x0, y1, { size: 12, weight: 700, color: th.text });
        const cols = p.maxTx + 1, bw = w / cols;
        for (let i = 0; i < cols; i++) {
          const v = i < p.maxTx ? stats.byTry[i] / done : stats.lost / done, x = x0 + i * bw;
          g.fillStyle = D.alpha(th.muted, 0.15); g.fillRect(x + 4, y1 + 8, bw - 8, 50);
          g.fillStyle = i < p.maxTx ? (i ? th.warn : th.good) : th.bad;
          g.fillRect(x + 4, y1 + 58 - 50 * v, bw - 8, 50 * v);
          D.text(g, i < p.maxTx ? `${i + 1}` : "lost", x + bw / 2, y1 + 72, { size: 10, color: th.text, align: "center" });
          if (stats.blocks) D.text(g, U.pct(v, 0), x + bw / 2, y1 + 54 - 50 * v, { size: 9.5, color: th.text, align: "center" });
        }
      }

      function drawHamming(g) {
        const th = api.theme, { x, y, cell } = BITS;
        D.text(g, "Error correction: Hamming(7,4)", x - 20, 22, { size: 12, weight: 700, color: th.text });
        D.text(g, "4 data bits are sent as 7 bits", x - 20, 38, { size: 10, color: th.muted });
        const row = (label, bits, yy, kinds) => {
          D.text(g, label, x - 20, yy + 17, { size: 10.5, weight: 700, color: th.text });
          bits.forEach((b, i) => {
            const bx = x + 46 + i * cell, kind = kinds ? kinds[i] : null;
            D.rr(g, bx, yy, cell - 4, cell - 2, 4);
            g.fillStyle = kind === "flip" ? th.bad : kind === "fixed" ? th.good : kind === "parity" ? D.alpha(th.c[4], 0.25) : th.code;
            g.fill();
            g.strokeStyle = th.border; g.lineWidth = 1; g.stroke();
            D.text(g, String(b), bx + (cell - 4) / 2, yy + 17, { size: 13, weight: 700, color: kind === "flip" || kind === "fixed" ? "#fff" : th.text, align: "center" });
          });
        };
        const parityKinds = [0, 1, 2, 3, 4, 5, 6].map((i) => ([0, 1, 3].includes(i) ? "parity" : null));
        row("data", data, y, null);
        row("sent", code, y + 40, parityKinds);
        row("received", rx, y + 80, rx.map((b, i) => (flips.has(i) ? "flip" : parityKinds[i])));
        const dec = phy.hammingDecode(rx);
        const okData = dec.data.every((b, i) => b === data[i]);
        row("decoded", dec.data, y + 128, dec.data.map((b, i) => (b !== data[i] ? "flip" : null)));
        D.text(g, "\u2191 click a received bit to flip it", x + 46, y + 116, { size: 9.5, color: th.muted });
        let msg, ok;
        if (flips.size === 0) { msg = "No errors"; ok = true; }
        else if (dec.fixed && okData) { msg = `Bit ${dec.fixed} was wrong \u2192 fixed \u2713`; ok = true; }
        else { msg = `${flips.size} bits flipped: too many to fix \u2717`; ok = false; }
        D.label(g, msg, x + 46 + 3.5 * cell, y + 178, { size: 11, color: "#fff", bg: ok ? th.good : th.bad });
        D.text(g, "purple = extra (parity) bits", x - 20, y + 202, { size: 10, color: th.muted });
        D.text(g, "1 flipped bit can always be fixed;", x - 20, y + 220, { size: 10, color: th.muted });
        D.text(g, "2 or more need HARQ (a new copy).", x - 20, y + 234, { size: 10, color: th.muted });
      }

      newBlock();
      for (let i = 0; i < 400; i++) update(0.05);   // a few finished blocks so the history is not empty
      report();
      return {
        update,
        draw(g) { drawLink(g); drawMeter(g); drawHistory(g); drawHamming(g); },
        onChange(key) { if (key !== "maxTx") clearStats(); report(); },
        action(name) {
          if (name === "clear") clearStats();
          if (name === "newBits") {
            data = [0, 1, 2, 3].map(() => (rnd() < 0.5 ? 1 : 0));
            code = phy.hammingEncode(data); rx = code.slice(); flips = new Set();
          }
          report();
        },
        pointerDown(px, py) {
          const { x, y, cell } = BITS, yy = y + 80;
          if (py < yy || py > yy + cell) return false;
          const i = Math.floor((px - x - 46) / cell);
          if (i < 0 || i > 6) return false;
          rx[i] ^= 1;
          if (flips.has(i)) flips.delete(i); else flips.add(i);
          const dec = phy.hammingDecode(rx);
          api.log(flips.size === 0 ? "Hamming: no errors" : dec.fixed && dec.data.every((b, k) => b === data[k])
            ? `Hamming: bit ${dec.fixed} was flipped and **fixed**` : `Hamming: ${flips.size} bits flipped, **cannot fix**`, flips.size > 1 ? "bad" : "good");
          return false;
        },
        cursor(px, py) {
          const { x, y, cell } = BITS, yy = y + 80;
          return py >= yy && py <= yy + cell && px >= x + 46 && px < x + 46 + 7 * cell ? "pointer" : "";
        },
        clock: () => `block #${blk ? blk.id : 0} \u00b7 slow motion (a real try takes about 2 ms)`,
      };
    },
  });
})();
