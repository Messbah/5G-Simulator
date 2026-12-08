/* Advanced A01 – PRACH: random access preamble and RACH procedure. */
(function () {
  "use strict";
  const { draw: D, U } = Anim;

  const BS = { x: 100, y: 150 }, UE = { x: 580, y: 150 };
  const PHASES = ["idle", "preamble", "detect", "rar", "msg3", "msg4", "done"];
  const DUR = { idle: 1.2, preamble: 1.2, detect: 0.8, rar: 1.0, msg3: 0.9, msg4: 0.9, done: 0.9 };

  Anim.register("19_prach", {
    title: "Random access: knocking on the tower's door",
    intro: "The phone picks a **preamble** (a coded knock) and fires it at the tower. " +
      "The tower runs a cross-correlation to detect it and estimates how far the phone is. " +
      "Four messages later the phone is connected. " +
      "The **correlation bar** at the bottom shows the peak growing as the preamble arrives.",
    width: 700, height: 380, speeds: [0.5, 1, 2, 4],

    controls: [
      { key: "snr", type: "range", label: "Signal quality (SNR)", min: -10, max: 20, step: 1, value: 5, unit: "dB" },
      { key: "ncs", type: "select", label: "Cyclic shift Ncs", value: 13,
        options: [[13, "13 — small cell (64 preambles)"], [38, "38 — medium (22)"], [76, "76 — large (11)"], [419, "419 — rural (2)"]] },
    ],

    create(api) {
      const p = api.p;
      const rng = api.rng(7);
      let phase = "idle", pt = 0, attempt = 0, detected = false, xcorr = 0;

      function cap(ncs) { return Math.floor(839 / ncs); }

      function startAttempt() {
        attempt++;
        const snr = p.snr;
        const snrLin = Math.pow(10, snr / 10);
        const noiseVar = 1 / (2 * snrLin);
        const noise = noiseVar * (rng.gauss() ** 2 + rng.gauss() ** 2);
        const signal = 839 * 839; // xcorr peak power for matched case
        xcorr = signal / (1 + noise * 200);
        detected = rng() < (1 / (1 + Math.exp(-(snr - 0) * 0.6)));
        phase = "preamble"; pt = 0;
      }

      function caption() {
        const captions = {
          idle: `The phone wants to connect. It will pick one of **${cap(p.ncs)}** preambles (Ncs=${p.ncs}) and transmit it on the PRACH occasion.`,
          preamble: "**Msg 1**: The phone fires the preamble — a Zadoff-Chu sequence — at the tower. The sequence travels across the air.",
          detect: detected
            ? `The tower runs a cross-correlation. The **peak rises above the threshold** — preamble detected! Timing advance estimated from peak position.`
            : `Cross-correlation peak did not reach the threshold (SNR=${p.snr} dB). The phone will wait and retry.`,
          rar: "**Msg 2** (RAR): The tower replies with the timing advance command and an uplink grant so the phone can speak on schedule.",
          msg3: "**Msg 3**: The phone sends its first real uplink message — an RRC connection request — using the granted resource.",
          msg4: "**Msg 4**: Contention resolution. The tower confirms the phone's identity. Random access complete!",
          done: "✓ Connected. The phone can now send and receive data normally.",
        };
        api.caption(captions[phase] || "");
      }

      function update(dt) {
        pt += dt;
        if (pt >= DUR[phase]) {
          pt = 0;
          const idx = PHASES.indexOf(phase);
          if (phase === "detect" && !detected) { phase = "idle"; }
          else { phase = PHASES[Math.min(idx + 1, PHASES.length - 1)]; }
          if (phase === "idle") attempt = 0;
          if (phase === "preamble") startAttempt();
        }
        if (phase === "idle" && attempt === 0) startAttempt();
        caption();
        const nPreambles = cap(p.ncs);
        api.stats([
          ["Phase", phase.toUpperCase()],
          ["Attempt", String(attempt)],
          ["Preambles available", String(nPreambles)],
          ["Detected", detected ? "Yes ✓" : "No ✗"],
        ]);
      }

      function draw(g) {
        const th = api.theme;
        const W = api.W, H = api.H;

        // Background grid suggestion
        g.strokeStyle = D.alpha(th.border, 0.3);
        g.lineWidth = 1;
        for (let x = 0; x < W; x += 50) { g.beginPath(); g.moveTo(x, 0); g.lineTo(x, H); g.stroke(); }

        // Tower
        D.tower(g, BS.x, BS.y, 1.4, th.text, "gNB");
        // Phone — changes colour when connected
        const phoneCol = phase === "done" ? th.good : th.text;
        D.phone(g, UE.x, UE.y, 1.6, phoneCol);
        D.text(g, "UE", UE.x, UE.y + 36, { size: 11, weight: 700, color: phoneCol, align: "center" });

        // Distance markers
        D.line(g, BS.x + 20, 190, UE.x - 30, 190, D.alpha(th.muted, 0.3), 1, [4, 4]);

        const f = Math.min(pt / DUR[phase], 1);

        if (phase === "preamble") {
          const x = U.lerp(BS.x + 30, UE.x - 40, f);
          g.beginPath(); g.arc(x, 150, 10, 0, Math.PI * 2);
          g.fillStyle = th.accent; g.fill();
          D.text(g, "Preamble", x, 134, { size: 10, color: th.accent, align: "center" });
        }
        if (phase === "detect") {
          // Correlation bar
          const barW = Math.round(U.lerp(0, 300, f));
          const threshold = 160;
          const barColor = detected ? th.good : th.bad;
          g.fillStyle = D.alpha(barColor, 0.3);
          g.fillRect(200, 240, barW, 22);
          g.fillStyle = barColor; g.fillRect(200, 240, barW, 22);
          g.strokeStyle = th.accent; g.lineWidth = 1.5;
          g.strokeRect(200, 240, 300, 22);
          g.fillStyle = D.alpha(th.accent, 0.6); g.fillRect(200 + threshold, 237, 2, 28);
          D.text(g, "Threshold", 200 + threshold + 2, 235, { size: 9, color: th.muted });
          D.text(g, "Correlation peak", 200 + barW / 2, 253, { size: 9, color: "#fff", align: "center" });
        }
        if (phase === "rar") {
          const x = U.lerp(BS.x + 30, UE.x - 40, f);
          D.label(g, "RAR (Msg2)", x, 130, { size: 10, color: "#fff", bg: th.c[1] });
        }
        if (phase === "msg3") {
          const x = U.lerp(UE.x - 40, BS.x + 30, f);
          D.label(g, "Msg3 →", x, 130, { size: 10, color: "#fff", bg: th.c[2] });
        }
        if (phase === "msg4") {
          const x = U.lerp(BS.x + 30, UE.x - 40, f);
          D.label(g, "Msg4 (CR)", x, 130, { size: 10, color: "#fff", bg: th.c[0] });
        }
        if (phase === "done") {
          g.strokeStyle = th.good; g.lineWidth = 2;
          g.setLineDash([]); g.beginPath();
          g.moveTo(BS.x + 20, 150); g.lineTo(UE.x - 30, 150); g.stroke();
          D.text(g, "✓ Connected", (BS.x + UE.x) / 2, 140, { size: 13, weight: 700, color: th.good, align: "center" });
        }

        // PRACH preamble capacity label
        D.text(g, `${Math.floor(839 / p.ncs)} preambles available (Ncs=${p.ncs})`,
          W / 2, H - 20, { size: 11, color: th.muted, align: "center" });
      }

      update(0);
      return { update, draw };
    },
  });
})();
