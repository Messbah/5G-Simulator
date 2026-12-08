/* Advanced A03 – Reference signals: painting pilots into the resource grid. */
(function () {
  "use strict";
  const { draw: D, U } = Anim;

  const NSYM = 14, NSUB = 12; // one PRB, one slot
  const CELL_W = 32, CELL_H = 20;
  const GRID_X = 60, GRID_Y = 30;

  // RE types
  const T_DATA = 0, T_DMRS = 1, T_CSI = 2, T_PTRS = 3, T_SSB = 4;
  const TYPE_COLOR = ["#2d3748", "#19f5c8", "#b06bff", "#ffd166", "#ff5d7a"];
  const TYPE_LABEL = ["Data", "DM-RS", "CSI-RS", "PT-RS", "SSB"];

  Anim.register("21_refsig", {
    title: "Known notes in the grid: reference signals",
    intro: "The resource grid is painted one column (OFDM symbol) at a time. " +
      "**Grey** = data, **cyan** = DM-RS (channel estimation), **violet** = CSI-RS, " +
      "**yellow** = PT-RS (phase tracking at high freq). " +
      "Reference signals are like tuning forks — both sides know them, so the receiver " +
      "can measure and correct the channel.",
    width: 700, height: 360, speeds: [0.5, 1, 2, 4],

    controls: [
      { key: "dmrs_map", type: "select", label: "DM-RS mapping", value: 0,
        options: [[0, "Type A (symbol 2)"], [1, "Type B (symbol 0)"]] },
      { key: "ptrs", type: "check", label: "Show PT-RS (FR2 high freq)", value: false },
    ],

    create(api) {
      const p = api.p;
      let reveal = 3; // start with a few columns already painted
      let pt = 0;
      const DUR_COL = 0.28;

      function buildGrid() {
        const g = Array.from({ length: NSYM }, () => Array(NSUB).fill(T_DATA));
        const dmrs_sym = p.dmrs_map === 0 ? 2 : 0;
        // DM-RS: all subcarriers at dmrs_sym
        for (let sc = 0; sc < NSUB; sc += 2) g[dmrs_sym][sc] = T_DMRS;
        // CSI-RS: density 1 — one RE per PRB at symbol 4
        g[4][6] = T_CSI;
        // PT-RS: one RE at symbol 2 (if on)
        if (p.ptrs) g[7][0] = T_PTRS;
        // SSB occupies symbols 0-3 of a notional burst — show as overlay at top right
        return g;
      }

      function update(dt) {
        pt += dt;
        if (pt >= DUR_COL) { pt -= DUR_COL; reveal = (reveal + 1) % (NSYM + 8); }
        const grid = buildGrid();
        const nData = grid.flat().filter(t => t === T_DATA).length;
        const nDmrs = grid.flat().filter(t => t === T_DMRS).length;
        const nCsi = grid.flat().filter(t => t === T_CSI).length;
        const pct = (100 * (nDmrs + nCsi) / (NSYM * NSUB)).toFixed(1);
        const captions = [
          "The slot starts empty. 14 OFDM symbols × 12 subcarriers = 168 resource elements per PRB.",
          `**DM-RS** appears at symbol ${p.dmrs_map === 0 ? 2 : 0}. These known pilot symbols let the receiver estimate the channel.`,
          "**CSI-RS** (violet dot) is transmitted so the phone can measure and report channel quality.",
          p.ptrs ? "**PT-RS** (yellow) corrects oscillator phase drift at mm-wave frequencies." : "Data REs fill the rest of the grid.",
          "All pilots in place. The receiver uses them to decode the grey data REs accurately.",
        ];
        const ci = Math.min(Math.floor(reveal / 3), captions.length - 1);
        api.caption(captions[ci]);
        api.stats([
          ["DM-RS REs", String(nDmrs)], ["CSI-RS REs", String(nCsi)],
          ["PT-RS REs", p.ptrs ? "1" : "0"],
          ["Data REs", String(nData)], ["Pilot overhead", pct + "%"],
        ]);
      }

      function draw(g) {
        const th = api.theme;
        const grid = buildGrid();
        const nReveal = Math.min(reveal, NSYM);

        for (let sym = 0; sym < NSYM; sym++) {
          for (let sc = 0; sc < NSUB; sc++) {
            const x = GRID_X + sym * CELL_W;
            const y = GRID_Y + sc * CELL_H;
            if (sym > nReveal) {
              g.fillStyle = D.alpha(th.border, 0.08);
            } else {
              const t = grid[sym][sc];
              g.fillStyle = D.alpha(TYPE_COLOR[t], t === T_DATA ? 0.18 : 0.75);
            }
            g.fillRect(x + 1, y + 1, CELL_W - 2, CELL_H - 2);
            g.strokeStyle = D.alpha(th.border, 0.3); g.lineWidth = 0.5;
            g.strokeRect(x, y, CELL_W, CELL_H);
          }
        }

        // Axis labels
        D.text(g, "← OFDM symbols (time) →", GRID_X + NSYM * CELL_W / 2, GRID_Y + NSUB * CELL_H + 18,
          { size: 10, color: th.muted, align: "center" });
        D.text(g, "Subcarriers", GRID_X - 42, GRID_Y + NSUB * CELL_H / 2,
          { size: 10, color: th.muted, align: "center" });

        // Legend
        const LX = GRID_X + NSYM * CELL_W + 18, LY = GRID_Y;
        for (let i = 0; i < TYPE_LABEL.length - 1; i++) {
          g.fillStyle = D.alpha(TYPE_COLOR[i], i === 0 ? 0.3 : 0.75);
          g.fillRect(LX, LY + i * 26, 14, 14);
          D.text(g, TYPE_LABEL[i], LX + 18, LY + i * 26 + 11, { size: 10, color: th.text });
        }
      }

      update(0);   // set initial caption and stats before first frame
      return { update, draw };
    },
  });
})();
