/* Lesson 15 - LDPC: a Tanner graph you can decode, plus the waterfall and the HARQ buffer. */
(function () {
  "use strict";
  const { draw: D, U, phy } = Anim;

  const H = phy.H_SMALL;                   // 3 checks x 7 bits
  const BIT_Y = 320, CHK_Y = 170, BIT_X0 = 48, BIT_DX = 60, CHK_X0 = 110, CHK_DX = 150;
  const RV_COLORS = ["#16a34a", "#2563eb", "#f59e0b", "#ef4444"];

  function codewords() {
    const out = [];
    for (let b = 0; b < 128; b++) {
      const bits = Array.from({ length: 7 }, (_, i) => (b >> i) & 1);
      if (phy.ldpcIsCodeword(H, bits)) out.push(bits);
    }
    return out;
  }

  Anim.register("15_ldpc", {
    title: "LDPC: repairing data by passing beliefs",
    intro: "The bottom circles are **bits**, the top squares are **parity checks**. A line joins a check to each bit " +
      "it watches; a check is happy (green) only when its bits XOR to zero. **Click a bit** to flip it (inject an " +
      "error), then **Step** the decoder: it flips whichever bit sits in the most unhappy checks until all are green. " +
      "The panels on the right show the waterfall and the HARQ circular buffer.",
    width: 800,
    height: 450,
    log: true,
    controls: [
      { key: "rate", type: "select", label: "Code rate (for the waterfall)", value: 0.5, options: [
        [1 / 3, "1/3 (strong)"], [0.5, "1/2"], [2 / 3, "2/3"], [0.8, "0.8"], [0.92, "0.92 (light)"]] },
      { key: "block", type: "select", label: "Block length", value: 8448, options: [[100, "100 bits"], [1000, "1000 bits"], [8448, "8448 (5G)"]] },
      { key: "snr", type: "range", label: "SNR (marker on the waterfall)", min: -8, max: 12, step: 0.5, value: 0, unit: "dB" },
      { key: "auto", type: "check", label: "Decode automatically", value: true },
      { type: "button", label: "New codeword", action: "newcw" },
      { type: "button", label: "Add a random error", action: "error" },
      { type: "button", label: "Reset to the codeword", action: "reset" },
    ],

    create(api) {
      const p = api.p;
      let cws = codewords(), base = cws[5].slice(), bits = base.slice(), autoT = 0, lastFlip = -1, settled = false, nonce = 1;

      function step() {
        const r = phy.ldpcBitFlipStep(H, bits);
        if (r.done) { settled = true; api.log("All checks satisfied: decoded \u2713", "good"); return false; }
        bits = r.bits;
        lastFlip = r.flipped;
        const ok = phy.ldpcIsCodeword(H, bits);
        api.log(`Flipped bit ${r.flipped + 1} (it was in ${Math.max(...r.votes)} failing checks)` + (ok ? " \u2192 decoded \u2713" : ""), ok ? "good" : "info");
        if (ok) settled = true;
        return !ok;
      }

      function update(dt) {
        if (p.auto && !settled && !phy.ldpcIsCodeword(H, bits)) {
          autoT += dt;
          if (autoT > 0.8) { autoT = 0; step(); }
        }
        report();
      }

      function report() {
        const syn = phy.ldpcSyndrome(H, bits), failed = syn.reduce((a, b) => a + b, 0);
        const isCw = failed === 0, matches = JSON.stringify(bits) === JSON.stringify(base);
        let s;
        if (isCw && matches) s = "Every parity check is satisfied (all green) and the bits match the sent codeword. Nothing to do.";
        else if (isCw) s = "All checks pass, so this **is** a valid codeword, but a different one: too many errors fooled the decoder. (This tiny code only guarantees single-error repair on the well-connected bits.)";
        else s = `**${failed} of 3** checks are failing (red). The decoder will flip the bit that appears in the most failing checks. ` +
          "With soft values instead of hard 0/1 (what 5G really uses), it would weigh how *sure* it is about each bit.";
        const thr = phy.shannonLimitDb(p.rate), bler = phy.waterfallBler(p.snr, p.rate, p.block);
        api.caption(s);
        api.stats([
          ["Failing checks", `${failed} of 3`],
          ["Is a valid codeword", isCw ? "yes" : "no"],
          ["Shannon limit (rate " + p.rate.toFixed(2) + ")", `${thr.toFixed(1)} dB`],
          ["Block error rate at " + p.snr + " dB", bler > 1e-4 ? U.pct(bler, 1) : bler.toExponential(1)],
          ["From the Shannon limit", `${(p.snr - thr).toFixed(1)} dB`],
        ]);
      }

      function drawGraph(g) {
        const th = api.theme, syn = phy.ldpcSyndrome(H, bits);
        D.text(g, "Decode it (Tanner graph)", 14, 22, { size: 12, weight: 700, color: th.text });
        // edges
        for (let c = 0; c < 3; c++) {
          for (let b = 0; b < 7; b++) {
            if (!H[c][b]) continue;
            D.line(g, CHK_X0 + c * CHK_DX, CHK_Y + 16, BIT_X0 + b * BIT_DX, BIT_Y - 14,
              D.alpha(syn[c] ? th.bad : th.good, 0.5), syn[c] ? 2 : 1);
          }
        }
        // check nodes
        for (let c = 0; c < 3; c++) {
          const x = CHK_X0 + c * CHK_DX;
          D.rr(g, x - 16, CHK_Y - 16, 32, 32, 6);
          g.fillStyle = syn[c] ? th.bad : th.good; g.fill();
          D.text(g, syn[c] ? "\u2717" : "\u2713", x, CHK_Y + 6, { size: 18, weight: 700, color: "#fff", align: "center" });
          D.text(g, `check ${c + 1}`, x, CHK_Y - 24, { size: 10, color: th.muted, align: "center" });
        }
        // bit nodes
        for (let b = 0; b < 7; b++) {
          const x = BIT_X0 + b * BIT_DX, err = bits[b] !== base[b];
          D.circle(g, x, BIT_Y, 16, b === lastFlip ? th.accent : th.code, err ? th.bad : th.border, err ? 3 : 1.5);
          D.text(g, String(bits[b]), x, BIT_Y + 6, { size: 16, weight: 700, color: th.text, align: "center" });
          D.text(g, `bit ${b + 1}`, x, BIT_Y + 30, { size: 10, color: err ? th.bad : th.muted, align: "center" });
        }
        D.text(g, "click a bit to flip it \u00b7 lines turn red when a check fails", 14, BIT_Y + 54, { size: 10, color: th.muted });
      }

      function drawWaterfall(g) {
        const th = api.theme, R = { x: 470, y: 48, w: 314, h: 150 };
        const P = D.plot(R, -8, 14, -5, 0);   // y is log10(BLER)
        g.strokeStyle = th.border; g.strokeRect(R.x, R.y, R.w, R.h);
        D.text(g, "The LDPC waterfall", R.x, R.y - 6, { size: 12, weight: 700, color: th.text });
        for (const v of [0, -1, -2, -3, -4]) {
          const y = R.y + R.h - ((v + 5) / 5) * R.h;
          D.line(g, R.x, y, R.x + R.w, y, D.alpha(th.muted, 0.2), 1);
          D.text(g, `1e${v}`, R.x - 3, y + 3, { size: 9, color: th.muted, align: "right" });
        }
        for (const [r, c] of [[1 / 3, "#16a34a"], [0.5, "#2563eb"], [0.8, "#ef4444"]]) {
          g.beginPath();
          for (let i = 0; i <= 80; i++) {
            const s = -8 + (i / 80) * 22, bl = Math.max(phy.waterfallBler(s, r, p.block), 1e-5);
            const x = P.x(s), y = R.y + R.h - ((Math.log10(bl) + 5) / 5) * R.h;
            if (i) g.lineTo(x, y); else g.moveTo(x, y);
          }
          g.strokeStyle = D.alpha(c, p.rate === r ? 1 : 0.4); g.lineWidth = p.rate === r ? 2.5 : 1.3; g.stroke();
          D.line(g, P.x(phy.shannonLimitDb(r)), R.y, P.x(phy.shannonLimitDb(r)), R.y + R.h, D.alpha(c, 0.5), 1, [3, 3]);
        }
        D.line(g, P.x(p.snr), R.y, P.x(p.snr), R.y + R.h, th.text, 1.5);
        D.text(g, `${p.snr} dB`, P.x(p.snr), R.y + R.h + 12, { size: 9.5, color: th.text, align: "center" });
        D.text(g, "dotted = Shannon limit (no code can beat it)", R.x, R.y + R.h + 26, { size: 9.5, color: th.muted });
      }

      function drawBuffer(g) {
        const th = api.theme, x0 = 470, y0 = 258, n = 24, w = 314, bw = w / n;
        D.text(g, "HARQ redundancy versions (circular buffer)", x0, y0, { size: 12, weight: 700, color: th.text });
        phy.RV_ORDER.forEach((rv, k) => {
          const y = y0 + 14 + k * 30, win = phy.circularBufferBits(n, rv, n / 2);
          D.text(g, `RV ${rv}`, x0, y + 13, { size: 10.5, weight: 700, color: RV_COLORS[k] });
          for (let i = 0; i < n; i++) {
            D.rr(g, x0 + 44 + i * ((w - 44) / n), y, (w - 44) / n - 1.5, 16, 2);
            g.fillStyle = win.includes(i) ? RV_COLORS[k] : D.alpha(th.muted, 0.15);
            g.fill();
          }
          if (k === 0) D.text(g, "sent first", x0 + 44 + (w - 44), y - 2, { size: 8.5, color: th.muted, align: "right" });
        });
        D.text(g, "each retransmission sends a different window of coded bits", x0, y0 + 14 + 4 * 30 + 4, { size: 9.5, color: th.muted });
      }

      report();
      return {
        update,
        step() { if (!phy.ldpcIsCodeword(H, bits)) step(); report(); },
        draw(g) { drawGraph(g); drawWaterfall(g); drawBuffer(g); },
        onChange() { report(); },
        action(name) {
          if (name === "newcw") { base = cws[api.rng(nonce++).int(cws.length)].slice(); bits = base.slice(); settled = false; lastFlip = -1; api.log("New codeword sent"); }
          if (name === "error") { const b = bits.slice(); b[api.rng(nonce++).int(7)] ^= 1; bits = b; settled = false; api.log("Injected a random bit error", "warn"); }
          if (name === "reset") { bits = base.slice(); settled = false; lastFlip = -1; }
          report();
        },
        pointerDown(x, y) {
          if (Math.abs(y - BIT_Y) > 20) return false;
          const b = Math.round((x - BIT_X0) / BIT_DX);
          if (b < 0 || b > 6 || Math.abs(x - (BIT_X0 + b * BIT_DX)) > 18) return false;
          const nb = bits.slice(); nb[b] ^= 1; bits = nb; settled = false; lastFlip = -1;
          report();
          return false;
        },
        cursor: (x, y) => (Math.abs(y - BIT_Y) <= 18 ? "pointer" : ""),
        clock: () => (phy.ldpcIsCodeword(H, bits) ? "decoded \u2713" : `${phy.ldpcSyndrome(H, bits).reduce((a, b) => a + b, 0)} checks failing`),
      };
    },
  });
})();
