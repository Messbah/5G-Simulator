/* Advanced A07 – PUCCH: uplink control in a slot resource grid. */
(function () {
  "use strict";
  const { draw: D, U } = Anim;

  const NSYM = 14, NPRB = 8;
  const CELL_W = 38, CELL_H = 24;
  const GRID_X = 36, GRID_Y = 30;

  const FMT_COLORS = ["#19f5c8", "#2dd4ff", "#b06bff", "#ffd166", "#ff5d7a"];
  const FMT_NAMES = ["Format 0", "Format 1", "Format 2", "Format 3", "Format 4"];

  // Symbol occupancy per format: [start_sym, n_syms]
  const FMT_SYMS = [[0, 1], [0, 7], [12, 2], [0, 10], [4, 10]];
  // PRB occupancy per format: [start_prb, n_prbs]
  const FMT_PRBS = [[0, 1], [0, 1], [0, 2], [1, 1], [2, 1]];

  Anim.register("25_pucch", {
    title: "Reply postcards: PUCCH formats in the resource grid",
    intro: "Multiple phones reply to the base station in the **same slot**, " +
      "each using a different PUCCH format. Short formats (0 and 1) occupy few symbols. " +
      "Wider formats (2–4) carry more UCI bits but use more resources. " +
      "**Frequency hopping** jumps the PUCCH to a new PRB halfway through the slot " +
      "for time diversity.",
    width: 700, height: 360, speeds: [0.5, 1, 2, 4],

    controls: [
      { key: "uci_bits", type: "range", label: "UCI payload bits", min: 1, max: 15, step: 1, value: 2,
        format: v => {
          const fmt = v <= 2 ? (v <= 2 ? "→ Fmt 0/1" : "→ Fmt 1") : "→ Fmt 2/3";
          return `${v} bits  ${fmt}`;
        } },
      { key: "hop", type: "check", label: "Frequency hopping", value: true },
    ],

    create(api) {
      const p = api.p;
      let pt = 0, activeFmt = 0, animTimer = 0;
      const CYCLE = 2.5;

      function autoFmt(bits) {
        if (bits <= 2) return 0;
        return bits <= 11 ? 2 : 3;
      }

      function update(dt) {
        pt += dt;
        animTimer += dt;
        if (animTimer >= CYCLE) { animTimer -= CYCLE; }
        activeFmt = autoFmt(p.uci_bits);

        const fmtName = FMT_NAMES[activeFmt];
        const capMap = {
          0: `**Format 0**: 1-2 bits, sequence-based (no coding). One of 12 cyclic shifts IS the message. Very robust.`,
          1: `**Format 1**: same 1-2 bits but spread over many symbols with OCC — up to 7 UEs can share one resource.`,
          2: `**Format 2**: up to 11 bits, polar-coded QPSK. Needs ${Math.ceil(p.uci_bits / 22)} PRB(s). Used for small CSI reports.`,
          3: `**Format 3**: >2 bits, DM-RS-based, long burst. Carries large HARQ-ACK payloads for carrier aggregation.`,
          4: `**Format 4**: same as 3 but with OCC — up to 4 UEs multiplexed on one resource.`,
        };
        api.caption(capMap[activeFmt]);
        api.stats([
          ["UCI bits", String(p.uci_bits)],
          ["Auto format", String(activeFmt)],
          ["Format name", fmtName],
          ["Mux capacity", ["12 UEs (CS)", "7 UEs (OCC)", "1 UE", "1 UE", "4 UEs (OCC)"][activeFmt]],
        ]);
      }

      function draw(g) {
        const th = api.theme;
        const hop = p.hop;
        const autoF = autoFmt(p.uci_bits);
        const hopPhase = animTimer / CYCLE;

        // Draw base grid
        for (let sym = 0; sym < NSYM; sym++) {
          for (let prb = 0; prb < NPRB; prb++) {
            const x = GRID_X + sym * CELL_W, y = GRID_Y + prb * CELL_H;
            g.fillStyle = D.alpha(th.border, 0.08);
            g.fillRect(x + 1, y + 1, CELL_W - 2, CELL_H - 2);
            g.strokeStyle = D.alpha(th.border, 0.2); g.lineWidth = 0.5;
            g.strokeRect(x, y, CELL_W, CELL_H);
          }
        }

        // Hopping line
        if (hop) {
          const hx = GRID_X + 7 * CELL_W;
          g.strokeStyle = D.alpha(th.muted, 0.3); g.lineWidth = 1; g.setLineDash([3, 3]);
          g.beginPath(); g.moveTo(hx, GRID_Y); g.lineTo(hx, GRID_Y + NPRB * CELL_H); g.stroke();
          g.setLineDash([]);
          D.text(g, "hop", hx, GRID_Y - 10, { size: 9, color: th.muted, align: "center" });
        }

        // Draw PUCCH allocations for each format (5 UEs)
        for (let f = 0; f < 5; f++) {
          const [ss, ns] = FMT_SYMS[f];
          const [sp, np] = FMT_PRBS[f];
          const col = FMT_COLORS[f];
          const isActive = f === autoF;
          const alpha = isActive ? 0.75 : 0.25;

          // First half
          const x1 = GRID_X + ss * CELL_W, y1 = GRID_Y + sp * CELL_H;
          const halfNs = hop ? Math.min(ns, 7 - ss) : ns;
          g.fillStyle = D.alpha(col, alpha);
          D.rr(g, x1 + 2, y1 + 2, halfNs * CELL_W - 4, np * CELL_H - 4, 5); g.fill();
          g.strokeStyle = col; g.lineWidth = isActive ? 2.5 : 1;
          D.rr(g, x1 + 2, y1 + 2, halfNs * CELL_W - 4, np * CELL_H - 4, 5); g.stroke();

          // Second half (frequency hop)
          if (hop && ns > 7 - ss) {
            const hpOff = (f + 2) % NPRB;
            const y2 = GRID_Y + hpOff * CELL_H;
            const remaining = ns - (7 - ss);
            const x2 = GRID_X + 7 * CELL_W;
            g.fillStyle = D.alpha(col, alpha * 0.8);
            D.rr(g, x2 + 2, y2 + 2, remaining * CELL_W - 4, np * CELL_H - 4, 5); g.fill();
            g.strokeStyle = col; g.lineWidth = isActive ? 2 : 0.8;
            D.rr(g, x2 + 2, y2 + 2, remaining * CELL_W - 4, np * CELL_H - 4, 5); g.stroke();
          }

          // Label inside
          if (isActive) {
            D.text(g, `F${f}`, x1 + 8, y1 + np * CELL_H / 2 + 4,
              { size: 10, weight: 700, color: col, align: "left" });
          }
        }

        // Legend on right
        const LX = GRID_X + NSYM * CELL_W + 10;
        for (let f = 0; f < 5; f++) {
          const isAct = f === autoF;
          g.fillStyle = D.alpha(FMT_COLORS[f], isAct ? 0.75 : 0.3);
          g.fillRect(LX, GRID_Y + f * 26, 12, 12);
          D.text(g, FMT_NAMES[f] + (isAct ? " ◀" : ""), LX + 15, GRID_Y + f * 26 + 11,
            { size: 9, color: isAct ? FMT_COLORS[f] : th.muted, weight: isAct ? 700 : 400 });
        }

        // Axis labels
        D.text(g, "← 14 symbols →", GRID_X + NSYM * CELL_W / 2, GRID_Y + NPRB * CELL_H + 18,
          { size: 10, color: th.muted, align: "center" });
      }

      update(0);
      return { update, draw };
    },
  });
})();
