/* Advanced A04 – PDCCH: blind decoding and DCI candidates. */
(function () {
  "use strict";
  const { draw: D, U } = Anim;

  const NSYM = 3, NREG = 12; // mini CORESET: 3 symbols × 12 REGs
  const CELL_W = 36, CELL_H = 28;
  const GRID_X = 60, GRID_Y = 50;
  const AL_COLORS = { 1: "#19f5c8", 2: "#2dd4ff", 4: "#b06bff", 8: "#ffd166", 16: "#ff5d7a" };

  Anim.register("22_pdcch", {
    title: "Blind decoding: scanning every hiding spot",
    intro: "The base station **hides the DCI** (scheduling message) somewhere in the CORESET " +
      "grid. The phone **scans every candidate** — trying to decode each one. When the CRC " +
      "checksum passes, it found the right one. This is called **blind decoding**. " +
      "**Aggregation level** controls how many cells are grouped — higher AL = more robust, " +
      "fewer candidates fit.",
    width: 700, height: 360, speeds: [0.5, 1, 2, 4],

    controls: [
      { key: "al", type: "select", label: "Aggregation level", value: 4,
        options: [[1, "AL 1 (1 CCE)"], [2, "AL 2"], [4, "AL 4"], [8, "AL 8"]] },
      { key: "snr", type: "range", label: "SNR", min: -10, max: 20, step: 1, value: 5, unit: "dB" },
    ],

    create(api) {
      const p = api.p;
      const rng = api.rng(3);
      let scanIdx = 0, found = false, foundAt = -1, pt = 0;
      let hiddenAt = 0;
      const SCAN_DUR = 0.35;

      function nCandidates(al) { return Math.max(1, Math.min(NREG / al, 6)); }
      function resetScan() {
        hiddenAt = Math.floor(rng() * Math.max(1, nCandidates(p.al)));
        scanIdx = 0; found = false; foundAt = -1;
      }
      resetScan();

      function update(dt) {
        pt += dt;
        if (pt >= SCAN_DUR) {
          pt -= SCAN_DUR;
          if (!found) {
            const pDet = 1 / (1 + Math.exp(-(p.snr - 2) * 0.4));
            if (scanIdx === hiddenAt && rng() < pDet) {
              found = true; foundAt = scanIdx;
            } else {
              scanIdx++;
              if (scanIdx >= nCandidates(p.al)) { resetScan(); }
            }
          } else {
            resetScan();
          }
        }
        const al = p.al;
        const nc = nCandidates(al);
        if (found) {
          api.caption(`**Found it!** Candidate #${foundAt + 1} passed the CRC check. ` +
            `The DCI was spread across **${al} CCE(s)**. ` +
            `The phone now knows its scheduling grant.`);
        } else {
          api.caption(`Checking candidate **${scanIdx + 1} of ${nc}** (AL=${al}). ` +
            `Each candidate occupies ${al} CCE(s). ` +
            `CRC fails → not mine, keep scanning.`);
        }
        api.stats([
          ["Aggregation level", String(al)],
          ["Candidates to check", String(nc)],
          ["Currently scanning", String(scanIdx + 1)],
          ["Found", found ? "Yes ✓" : "No"],
        ]);
      }

      function draw(g) {
        const th = api.theme;
        const al = p.al;
        const nc = nCandidates(al);
        const col = AL_COLORS[al] || "#19f5c8";

        // Draw CORESET header label
        D.text(g, "CORESET (control region)", GRID_X + NREG * CELL_W / 2, GRID_Y - 18,
          { size: 11, weight: 700, color: th.text, align: "center" });

        // Draw the grid cells
        for (let sym = 0; sym < NSYM; sym++) {
          for (let reg = 0; reg < NREG; reg++) {
            const x = GRID_X + reg * CELL_W;
            const y = GRID_Y + sym * CELL_H;
            g.fillStyle = D.alpha(th.border, 0.1);
            D.rr(g, x + 1, y + 1, CELL_W - 2, CELL_H - 2, 4); g.fill();
          }
        }

        // Draw candidates as coloured blocks spanning al cells
        for (let c = 0; c < nc; c++) {
          const startReg = c * al;
          if (startReg + al > NREG) break;
          const x = GRID_X + startReg * CELL_W;
          const isHidden = c === hiddenAt;
          const isScanning = c === scanIdx && !found;
          const isFnd = found && c === foundAt;
          g.fillStyle = D.alpha(isFnd ? th.good : isScanning ? col : D.alpha(th.border, 0.3),
            isFnd ? 0.5 : isScanning ? 0.4 : 0.15);
          D.rr(g, x + 2, GRID_Y + 2, al * CELL_W - 4, NSYM * CELL_H - 4, 6); g.fill();
          g.strokeStyle = isFnd ? th.good : isScanning ? col : D.alpha(th.border, 0.5);
          g.lineWidth = isFnd || isScanning ? 2 : 1;
          D.rr(g, x + 2, GRID_Y + 2, al * CELL_W - 4, NSYM * CELL_H - 4, 6); g.stroke();
          if (isHidden && !found) {
            D.text(g, "DCI", x + al * CELL_W / 2, GRID_Y + NSYM * CELL_H / 2 + 4,
              { size: 10, weight: 700, color: D.alpha(col, 0.4), align: "center" });
          }
          if (isFnd) {
            D.text(g, "✓ Found!", x + al * CELL_W / 2, GRID_Y + NSYM * CELL_H / 2 + 4,
              { size: 10, weight: 700, color: th.good, align: "center" });
          }
          D.text(g, String(c + 1), x + al * CELL_W / 2, GRID_Y + NSYM * CELL_H + 18,
            { size: 10, color: th.muted, align: "center" });
        }

        // UE icon
        D.phone(g, 36, GRID_Y + NSYM * CELL_H / 2 + 4, 1.2, found ? th.good : th.text);

        // Scan arrow
        if (!found && scanIdx < nc) {
          const sx = GRID_X + scanIdx * al * CELL_W + al * CELL_W / 2;
          const f = Math.min(pt / SCAN_DUR, 1);
          g.strokeStyle = col; g.lineWidth = 2; g.setLineDash([4, 3]);
          g.beginPath(); g.moveTo(36, GRID_Y + NSYM * CELL_H / 2);
          g.lineTo(sx, GRID_Y + NSYM * CELL_H + 10); g.stroke();
          g.setLineDash([]);
        }

        // Legend
        D.text(g, `AL=${al}: ${al} CCE(s) per candidate`, GRID_X + NREG * CELL_W / 2,
          GRID_Y + NSYM * CELL_H + 38, { size: 10, color: col, align: "center", weight: 700 });
      }

      return { update, draw };
    },
  });
})();
