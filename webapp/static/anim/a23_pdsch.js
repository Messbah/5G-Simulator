/* Advanced A05 – PDSCH: loading data blocks onto the resource grid. */
(function () {
  "use strict";
  const { draw: D, U } = Anim;

  const NSYM = 14, NPRB = 10;
  const CELL_W = 42, CELL_H = 20;
  const GRID_X = 36, GRID_Y = 24;

  Anim.register("23_pdsch", {
    title: "Loading the cargo ship: PDSCH data and HARQ",
    intro: "Watch the slot fill up symbol by symbol. **Cyan** = DM-RS pilots, " +
      "**coloured blocks** = data coded at the chosen MCS. If a block fails " +
      "(shown in red), the phone replies NACK and it is re-sent — that is **HARQ**. " +
      "Higher MCS packs more bits per RE but needs a cleaner channel.",
    width: 700, height: 360, speeds: [0.5, 1, 2, 4],

    controls: [
      { key: "mcs", type: "range", label: "MCS index", min: 0, max: 27, step: 1, value: 14,
        format: v => { const qms = [2,2,2,2,2,2,2,2,2,2,4,4,4,4,4,4,4,6,6,6,6,6,6,6,6,6,6,6];
                       const mods = {2:"QPSK",4:"16QAM",6:"64QAM",8:"256QAM"};
                       return `MCS ${v} · ${mods[qms[v]]}`; } },
      { key: "layers", type: "select", label: "Spatial layers", value: 1,
        options: [[1, "1 layer"], [2, "2 layers"], [4, "4 layers"]] },
    ],

    create(api) {
      const p = api.p;
      const rng = api.rng(5);
      let fillSym = 1, harqNack = false, nackTimer = 0, pt = 0;
      const SYM_DUR = 0.22;

      const QMS = [2,2,2,2,2,2,2,2,2,2,4,4,4,4,4,4,4,6,6,6,6,6,6,6,6,6,6,6];
      const MODS = {2:"QPSK",4:"16QAM",6:"64QAM",8:"256QAM"};
      const MCS_COLORS = ["#19f5c8","#2dd4ff","#b06bff","#ffd166","#fb923c","#a3e635","#f472b6"];

      function update(dt) {
        if (harqNack) { nackTimer -= dt; if (nackTimer <= 0) { harqNack = false; fillSym = 2; } return; }
        pt += dt;
        if (pt >= SYM_DUR) { pt -= SYM_DUR; fillSym = Math.min(fillSym + 1, NSYM); }
        if (fillSym === NSYM) {
          const bler = Math.max(0, 0.1 - (p.mcs - 7) * 0.015);
          if (rng() < bler) { harqNack = true; nackTimer = 0.9; }
          else { fillSym = 0; }
        }
        const qm = QMS[Math.min(p.mcs, 27)];
        const tpApprox = (NPRB * 162 * (p.mcs / 27) * qm * p.layers / 1000).toFixed(1);
        api.caption(harqNack
          ? "**NACK!** Block error — the phone replies NACK. The base station will retransmit with HARQ combining."
          : fillSym < 2
            ? "New slot starting. DM-RS pilots will appear at symbol 2 to let the phone measure the channel."
            : fillSym === 2
              ? "**DM-RS** pilots land at symbol 2. The phone uses them to estimate channel coefficients."
              : fillSym < NSYM
                ? `Data blocks filling symbols ${fillSym}/13. MCS ${p.mcs} = ${MODS[qm]} (${qm} bits/RE). ${p.layers} layer(s).`
                : `Slot complete. ~${tpApprox} Mbit/s throughput at MCS ${p.mcs}, ${p.layers} layer(s).`);
        api.stats([
          ["MCS", String(p.mcs)], ["Modulation", MODS[qm]],
          ["Layers", String(p.layers)],
          ["Est. throughput", tpApprox + " Mbit/s"],
        ]);
      }

      function draw(g) {
        const th = api.theme;
        const qm = QMS[Math.min(p.mcs, 27)];
        const dataColor = MCS_COLORS[Math.floor(p.mcs / 4) % MCS_COLORS.length];

        for (let sym = 0; sym < NSYM; sym++) {
          for (let prb = 0; prb < NPRB; prb++) {
            const x = GRID_X + sym * CELL_W;
            const y = GRID_Y + prb * CELL_H;
            let col;
            if (sym === 2) {
              col = sym <= fillSym ? D.alpha(th.accent, 0.8) : D.alpha(th.border, 0.08);
            } else if (sym < fillSym) {
              col = harqNack && sym >= 2 ? D.alpha(th.bad, 0.4) : D.alpha(dataColor, 0.55);
            } else {
              col = D.alpha(th.border, 0.08);
            }
            g.fillStyle = col; g.fillRect(x + 1, y + 1, CELL_W - 2, CELL_H - 2);
            g.strokeStyle = D.alpha(th.border, 0.25); g.lineWidth = 0.5;
            g.strokeRect(x, y, CELL_W, CELL_H);
          }
        }

        // Layer indicator (stack visual)
        for (let l = 1; l < p.layers; l++) {
          g.strokeStyle = D.alpha(dataColor, 0.4); g.lineWidth = 1;
          g.strokeRect(GRID_X - l * 4, GRID_Y - l * 4, NSYM * CELL_W, NPRB * CELL_H);
        }

        // NACK flash
        if (harqNack) {
          g.strokeStyle = th.bad; g.lineWidth = 3;
          g.strokeRect(GRID_X, GRID_Y, NSYM * CELL_W, NPRB * CELL_H);
          D.text(g, "NACK ✗ — retransmitting", GRID_X + NSYM * CELL_W / 2,
            GRID_Y + NPRB * CELL_H / 2, { size: 14, weight: 700, color: th.bad, align: "center" });
        }

        // Axis labels
        D.text(g, "← 14 symbols (1 slot) →", GRID_X + NSYM * CELL_W / 2, GRID_Y + NPRB * CELL_H + 18,
          { size: 10, color: th.muted, align: "center" });
        D.text(g, `${NPRB} PRBs`, GRID_X - 28, GRID_Y + NPRB * CELL_H / 2,
          { size: 10, color: th.muted, align: "center" });

        // Legend
        g.fillStyle = D.alpha(th.accent, 0.8); g.fillRect(GRID_X + NSYM * CELL_W + 16, GRID_Y, 12, 12);
        D.text(g, "DM-RS", GRID_X + NSYM * CELL_W + 30, GRID_Y + 10, { size: 9, color: th.muted });
        g.fillStyle = D.alpha(dataColor, 0.55); g.fillRect(GRID_X + NSYM * CELL_W + 16, GRID_Y + 20, 12, 12);
        D.text(g, "Data", GRID_X + NSYM * CELL_W + 30, GRID_Y + 30, { size: 9, color: th.muted });
      }

      update(0);
      return { update, draw };
    },
  });
})();
