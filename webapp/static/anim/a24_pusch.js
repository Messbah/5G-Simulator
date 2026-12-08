/* Advanced A06 – PUSCH: waveform PAPR and uplink power control. */
(function () {
  "use strict";
  const { draw: D, U } = Anim;

  Anim.register("24_pusch", {
    title: "Uplink: PAPR and power control",
    intro: "The phone (left) sends data to the tower (right). " +
      "The **waveform envelope** shows the signal amplitude over time — " +
      "CP-OFDM has tall spikes (high PAPR) that waste battery, " +
      "DFT-s-OFDM is smoother. The **battery bar** drains slower with the smoother waveform. " +
      "Move the **distance slider** to see power control raise or lower the transmit power.",
    width: 700, height: 360, speeds: [0.5, 1, 2, 4],

    controls: [
      { key: "waveform", type: "select", label: "Waveform", value: 0,
        options: [[0, "CP-OFDM (~11 dB PAPR)"], [1, "DFT-s-OFDM (~7 dB PAPR)"]] },
      { key: "distance", type: "range", label: "Distance (cell edge = right)", min: 0, max: 100, step: 1, value: 40 },
    ],

    create(api) {
      const p = api.p;
      let pt = 0, battery = 100;
      const W = 700, H = 360;
      const UE_X = 60, BS_X = 620;
      const WAVE_Y = 230, WAVE_W = 260, WAVE_H = 60;

      function txPower(dist) {
        const pl = 70 + dist; // simplified path loss in dB
        const p0 = -80, pmax = 23;
        return Math.min(pmax, p0 + 10 * Math.log10(25) + pl);
      }

      function update(dt) {
        pt += dt;
        const wf = p.waveform;
        const papr = wf === 0 ? 11 : 7;
        const ptx = txPower(p.distance);
        // Battery drain proportional to Tx power and PAPR back-off
        const drain = (ptx + papr) / 3400;
        battery = Math.max(0, battery - drain * dt);
        if (battery < 2) battery = 100; // recharge animation

        const ptxStr = ptx.toFixed(1);
        api.caption(wf === 0
          ? `**CP-OFDM**: PAPR ≈ 11 dB. The PA must back off to avoid clipping the peaks. Tx power = **${ptxStr} dBm**.`
          : `**DFT-s-OFDM**: PAPR ≈ 7 dB. Smoother envelope → 4 dB less back-off → better battery life. Tx power = **${ptxStr} dBm**.`);
        api.stats([
          ["Waveform", wf === 0 ? "CP-OFDM" : "DFT-s-OFDM"],
          ["PAPR", (wf === 0 ? 11 : 7) + " dB"],
          ["Tx power", ptxStr + " dBm"],
          ["Battery", battery.toFixed(0) + "%"],
        ]);
      }

      function waveformEnv(x0, w, h, cy, spiky, t, g, col) {
        const nSamples = 80;
        g.beginPath();
        for (let i = 0; i <= nSamples; i++) {
          const frac = i / nSamples;
          const base = Math.sin(2 * Math.PI * (frac * 8 + t));
          const env = spiky
            ? Math.abs(Math.sin(2 * Math.PI * (frac * 2.3 + t * 0.7)) * base)
            : Math.abs(base) * 0.55 + 0.45;
          const amp = env * h * 0.9;
          const px = x0 + frac * w;
          if (i === 0) g.moveTo(px, cy - amp / 2);
          else g.lineTo(px, cy - amp / 2);
        }
        for (let i = nSamples; i >= 0; i--) {
          const frac = i / nSamples;
          const base = Math.sin(2 * Math.PI * (frac * 8 + t));
          const env = spiky
            ? Math.abs(Math.sin(2 * Math.PI * (frac * 2.3 + t * 0.7)) * base)
            : Math.abs(base) * 0.55 + 0.45;
          const amp = env * h * 0.9;
          g.lineTo(x0 + frac * w, cy + amp / 2);
        }
        g.closePath();
        g.fillStyle = D.alpha(col, 0.25); g.fill();
        g.strokeStyle = col; g.lineWidth = 1.5; g.stroke();
      }

      function draw(g) {
        const th = api.theme;
        const wf = p.waveform;

        D.tower(g, BS_X, 120, 1.4, th.text, "gNB");
        D.phone(g, UE_X, 120, 1.4, th.text, "UE");

        // Channel line
        const dist = p.distance;
        const lineW = UE_X + 36 + (BS_X - UE_X - 70) * dist / 100;
        g.strokeStyle = D.alpha(th.accent, 0.4); g.lineWidth = 2;
        g.setLineDash([6, 4]); g.beginPath();
        g.moveTo(UE_X + 36, 120); g.lineTo(lineW, 120);
        g.stroke(); g.setLineDash([]);
        // Signal packet travelling
        const px = UE_X + 36 + (lineW - UE_X - 36) * ((pt % 1.5) / 1.5);
        g.beginPath(); g.arc(px, 120, 7, 0, Math.PI * 2);
        g.fillStyle = wf === 0 ? th.c[2] : th.accent; g.fill();

        // Waveform
        const spiky = wf === 0;
        const waveColor = spiky ? "#b06bff" : "#19f5c8";
        waveformEnv(220, WAVE_W, WAVE_H, WAVE_Y, spiky, pt * 2, g, waveColor);
        D.text(g, spiky ? "CP-OFDM: spiky" : "DFT-s-OFDM: smooth",
          220 + WAVE_W / 2, WAVE_Y + WAVE_H / 2 + 36, { size: 11, weight: 700, color: waveColor, align: "center" });

        // P_max line
        const pmaxY = WAVE_Y - WAVE_H * 0.9 / 2;
        g.strokeStyle = D.alpha(th.bad, 0.7); g.lineWidth = 1; g.setLineDash([3, 3]);
        g.beginPath(); g.moveTo(220, pmaxY); g.lineTo(220 + WAVE_W, pmaxY); g.stroke();
        g.setLineDash([]);
        D.text(g, "PA limit", 220 + WAVE_W + 4, pmaxY + 4, { size: 9, color: th.bad });

        // Battery bar
        const BAT_X = UE_X - 18, BAT_Y = 170, BAT_H = 80, BAT_W = 14;
        g.strokeStyle = th.border; g.lineWidth = 1;
        g.strokeRect(BAT_X, BAT_Y, BAT_W, BAT_H);
        const fillH = battery / 100 * BAT_H;
        g.fillStyle = battery > 30 ? "#19f5c8" : "#ff5d7a";
        g.fillRect(BAT_X, BAT_Y + BAT_H - fillH, BAT_W, fillH);
        D.text(g, battery.toFixed(0) + "%", BAT_X + BAT_W / 2, BAT_Y + BAT_H + 14,
          { size: 9, color: th.muted, align: "center" });

        // Power label
        const ptx = txPower(dist);
        D.text(g, `Tx: ${ptx.toFixed(0)} dBm`, UE_X, 190,
          { size: 10, color: th.accent, align: "center", weight: 700 });
      }

      update(0);
      return { update, draw };
    },
  });
})();
