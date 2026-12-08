/* Advanced A02 – Baseband chain: data flowing through the production line. */
(function () {
  "use strict";
  const { draw: D, U } = Anim;

  const STAGES = ["Data", "CRC", "LDPC", "Rate\nMatch", "Scramble", "QAM\nMap", "OFDM\n+CP", "Air"];
  const COLORS = ["#19f5c8", "#2dd4ff", "#b06bff", "#ffd166", "#ff5d7a", "#a3e635", "#fb923c", "#94a3b8"];
  const STAGE_W = 72, STAGE_H = 44, GAP = 14;
  const START_X = 24, ROW_Y = 110;

  Anim.register("20_baseband", {
    title: "The 7-stage production line",
    intro: "Watch a data packet (coloured block) travel through each processing stage. " +
      "Each box has one job. The packet changes size and shape at each stage — getting bigger " +
      "(redundancy added) then smaller again (rate matching selects only what fits). " +
      "At the end it becomes an OFDM symbol on the air.",
    width: 700, height: 360, speeds: [0.5, 1, 2, 4],

    controls: [
      { key: "code_rate", type: "select", label: "Code rate", value: 1,
        options: [[0, "Low (0.3) — many repair bits"], [1, "Medium (0.5)"], [2, "High (0.75)"], [3, "Very high (0.93)"]] },
      { key: "qm", type: "select", label: "Modulation", value: 6,
        options: [[2, "QPSK (2 bits/sym)"], [4, "16QAM (4)"], [6, "64QAM (6)"], [8, "256QAM (8)"]] },
    ],

    create(api) {
      const p = api.p;
      let pktX = -STAGE_W, pktStage = -1, pt = 0;
      const PKT_DUR = 0.55;

      const rateLabels = ["0.30", "0.50", "0.75", "0.93"];
      const qmNames = { 2: "QPSK", 4: "16QAM", 6: "64QAM", 8: "256QAM" };

      // Sizes at each stage (relative to TB = 100)
      function sizes() {
        const cr = [0.30, 0.50, 0.75, 0.93][p.code_rate];
        const qm = p.qm;
        return [100, 102, Math.round(102 / cr), Math.round(102 / cr * 0.7),
          Math.round(102 / cr * 0.7), Math.round(102 / cr * 0.7 / qm * 2),
          Math.round(102 / cr * 0.7 / qm * 2), 0];
      }

      function update(dt) {
        pt += dt;
        if (pt >= PKT_DUR) {
          pt = 0;
          pktStage = (pktStage + 1) % STAGES.length;
        }
        const stageNames = ["Payload", "CRC check bits appended",
          "LDPC: redundancy added", "Rate matching: pick bits that fit",
          "Scrambling: XOR with pseudorandom seq", "QAM: group bits into symbols",
          "OFDM IFFT + cyclic prefix added", "Transmitted over the air ✓"];
        api.caption(`**${STAGES[pktStage >= 0 ? pktStage : 0].replace("\n", " ")}**: ${stageNames[pktStage >= 0 ? pktStage : 0]}`);
        const sz = sizes();
        api.stats([
          ["Code rate", rateLabels[p.code_rate]],
          ["Modulation", qmNames[p.qm]],
          ["After LDPC (relative)", `${sz[2]} bits`],
          ["Bits/slot", `${sz[3]} (rate-matched)`],
        ]);
      }

      function draw(g) {
        const th = api.theme;
        const W = api.W;
        const sz = sizes();

        for (let i = 0; i < STAGES.length; i++) {
          const x = START_X + i * (STAGE_W + GAP);
          const active = pktStage === i;
          g.fillStyle = active ? D.alpha(COLORS[i], 0.25) : D.alpha(th.border, 0.08);
          g.strokeStyle = active ? COLORS[i] : D.alpha(th.border, 0.6);
          g.lineWidth = active ? 2 : 1;
          D.rr(g, x, ROW_Y, STAGE_W, STAGE_H, 8); g.fill(); g.stroke();

          // Label (handle newline)
          const lines = STAGES[i].split("\n");
          if (lines.length === 1) {
            D.text(g, lines[0], x + STAGE_W / 2, ROW_Y + STAGE_H / 2 + 4,
              { size: 10, weight: 700, color: active ? COLORS[i] : th.muted, align: "center" });
          } else {
            D.text(g, lines[0], x + STAGE_W / 2, ROW_Y + STAGE_H / 2 - 3,
              { size: 10, weight: 700, color: active ? COLORS[i] : th.muted, align: "center" });
            D.text(g, lines[1], x + STAGE_W / 2, ROW_Y + STAGE_H / 2 + 11,
              { size: 10, weight: 700, color: active ? COLORS[i] : th.muted, align: "center" });
          }

          // Arrow
          if (i < STAGES.length - 1) {
            const ax = x + STAGE_W + 2, ay = ROW_Y + STAGE_H / 2;
            g.fillStyle = D.alpha(th.muted, 0.5);
            g.beginPath(); g.moveTo(ax + 2, ay); g.lineTo(ax + GAP - 4, ay);
            g.lineTo(ax + GAP - 4, ay - 3); g.lineTo(ax + GAP, ay);
            g.lineTo(ax + GAP - 4, ay + 3); g.lineTo(ax + GAP - 4, ay);
            g.closePath(); g.fill();
          }

          // Size bar below
          const maxSz = sz[2];
          const barH = Math.round(Math.min(sz[i] || 1, maxSz) / maxSz * 36);
          g.fillStyle = D.alpha(COLORS[i], 0.6);
          g.fillRect(x + 10, ROW_Y + STAGE_H + 10 + (36 - barH), STAGE_W - 20, barH);
          if (sz[i] > 0) {
            D.text(g, String(sz[i]), x + STAGE_W / 2, ROW_Y + STAGE_H + 54,
              { size: 9, color: th.muted, align: "center" });
          }
        }

        D.text(g, "Relative size ↓", START_X, ROW_Y + STAGE_H + 4, { size: 9, color: D.alpha(th.muted, 0.7) });

        // Moving packet
        if (pktStage >= 0 && pktStage < STAGES.length) {
          const targetX = START_X + pktStage * (STAGE_W + GAP) + STAGE_W / 2;
          const f = Math.min(pt / PKT_DUR, 1);
          const prevX = pktStage > 0 ? START_X + (pktStage - 1) * (STAGE_W + GAP) + STAGE_W / 2 : -STAGE_W;
          const cx = U.lerp(prevX, targetX, f);
          g.beginPath(); g.arc(cx, ROW_Y - 20, 9, 0, Math.PI * 2);
          g.fillStyle = COLORS[pktStage]; g.fill();
        }
      }

      update(0);
      return { update, draw };
    },
  });
})();
