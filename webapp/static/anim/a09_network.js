/* Lesson 9 - cellular network: users, serving cells and interference. */
(function () {
  "use strict";
  const { draw: D, U, phy } = Anim;

  const CX = 282, CY = 225, PXU = 150;        // map centre, px per inter-site distance
  const GRID = 6, GW = 94, GH = 75;           // heat-map cells (6 px)
  const AREA = 205;                            // users wander inside this radius (px)
  const NAMES = "ABCDEFG";
  const TX = 46 + 15;                          // dBm incl. antenna gain
  const NOISE = phy.noiseDbm(100e6, 7);

  Anim.register("09_network", {
    title: "Who serves whom",
    intro: "Seven base stations reuse the same frequency. Each phone connects to the **strongest** cell (dot colour). " +
      "Every other cell that is transmitting is **interference** for it: the red dashed lines show it for the " +
      "selected phone. **Click a phone** to select it. (No shadowing here, so cell borders are clean.)",
    width: 800,
    height: 450,
    draggable: false,
    log: false,
    controls: [
      { key: "users", type: "range", label: "Phones", min: 5, max: 80, step: 1, value: 30 },
      { key: "isd", type: "range", label: "Distance between base stations", min: 200, max: 1500, step: 50, value: 500, unit: "m" },
      { key: "f", type: "select", label: "Carrier frequency", value: 3.5, options: [[0.7, "0.7 GHz"], [3.5, "3.5 GHz"], [28, "28 GHz"]] },
      { key: "map", type: "select", label: "Background shows", value: "sinr", options: [
        ["sinr", "SINR at each spot"], ["serving", "Which cell serves each spot"], ["none", "Nothing"]] },
      { key: "full", type: "check", label: "Neighbour cells always transmitting (full load)", value: true },
      { key: "move", type: "check", label: "Phones move", value: true },
    ],

    create(api) {
      const p = api.p;
      const rnd = api.rng(9);
      const sites = [[0, 0]];
      for (let i = 0; i < 6; i++) sites.push([Math.cos((i * Math.PI) / 3), Math.sin((i * Math.PI) / 3)]);
      const sx = sites.map((s) => CX + s[0] * PXU), sy = sites.map((s) => CY - s[1] * PXU);
      const heat = api.makeCanvas(GW, GH);
      let users = [], load = new Array(7).fill(0), sel = 0, heatKey = "";

      function randomPoint() {
        const r = AREA * Math.sqrt(rnd()), a = rnd() * 2 * Math.PI;
        return [CX + r * Math.cos(a), CY + r * Math.sin(a)];
      }
      function setUsers() {
        while (users.length < p.users) {
          const [x, y] = randomPoint(), [tx, ty] = randomPoint();
          users.push({ x, y, tx, ty, v: rnd.range(10, 26) });
        }
        users.length = p.users;
        sel = Math.min(sel, users.length - 1);
      }

      const pxPerM = () => PXU / p.isd;
      function rxFrom(x, y) {
        const out = new Array(7);
        for (let c = 0; c < 7; c++) {
          const d = Math.hypot(x - sx[c], y - sy[c]) / pxPerM();
          out[c] = TX - phy.umaPathLossDb(d, p.f, false);
        }
        return out;
      }
      /** Serving cell, SINR and the interference list at one spot. */
      function evaluate(x, y, active) {
        const rx = rxFrom(x, y);
        let s = 0;
        for (let c = 1; c < 7; c++) if (rx[c] > rx[s]) s = c;
        let interf = 0;
        const parts = [];
        for (let c = 0; c < 7; c++) {
          if (c === s || !active[c]) continue;
          const lin = phy.dbToLin(rx[c]);
          interf += lin;
          parts.push({ c, dbm: rx[c], lin });
        }
        const sinr = phy.linToDb(phy.dbToLin(rx[s]) / (interf + phy.dbToLin(NOISE)));
        return { s, rx, sinr, interf, parts };
      }
      const activeCells = () => (p.full ? new Array(7).fill(true) : load.map((n) => n > 0));

      function rebuildHeat() {
        const g = heat.getContext("2d");
        const img = g.createImageData(GW, GH);
        const act = activeCells();
        for (let j = 0; j < GH; j++) {
          for (let i = 0; i < GW; i++) {
            const e = evaluate(i * GRID + GRID / 2, j * GRID + GRID / 2, act);
            let c;
            if (p.map === "serving") {
              const hex = api.theme.c[e.s].slice(1);
              const n = parseInt(hex, 16);
              const shade = U.clamp((e.sinr + 5) / 30, 0.25, 1);
              c = [(n >> 16) * shade + 255 * (1 - shade) * 0.6, ((n >> 8) & 255) * shade + 255 * (1 - shade) * 0.6, (n & 255) * shade + 255 * (1 - shade) * 0.6];
            } else {
              c = e.sinr < -6.7 ? [150, 150, 150] : D.ramp(D.RDYLGN, (e.sinr + 5) / 30);
            }
            const o = (j * GW + i) * 4;
            img.data[o] = c[0]; img.data[o + 1] = c[1]; img.data[o + 2] = c[2]; img.data[o + 3] = 170;
          }
        }
        g.putImageData(img, 0, 0);
      }

      let res = [];
      function compute() {
        const act = activeCells();
        res = users.map((u) => evaluate(u.x, u.y, act));
        const newLoad = new Array(7).fill(0);
        for (const r of res) newLoad[r.s]++;
        load = newLoad;
        res.forEach((r) => { r.rate = phy.rateMbps(r.sinr, 1, 100); r.share = r.rate / load[r.s]; });
        const key = `${p.isd}|${p.f}|${p.map}|${p.full ? "full" : act.join("")}`;
        if (key !== heatKey && p.map !== "none") { heatKey = key; rebuildHeat(); }
      }

      function update(dt) {
        if (p.move) {
          for (const u of users) {
            const dx = u.tx - u.x, dy = u.ty - u.y, d = Math.hypot(dx, dy);
            if (d < 3) { [u.tx, u.ty] = randomPoint(); continue; }
            const step = Math.min(d, u.v * dt);
            u.x += (dx / d) * step;
            u.y += (dy / d) * step;
          }
        }
        compute();
        report();
      }

      function report() {
        if (!res.length) return;
        const r = res[sel];
        let s = `Phone **#${sel + 1}** is served by **cell ${NAMES[r.s]}**, its strongest signal (${U.num(r.rx[r.s], 0)} dBm). `;
        const strongest = r.parts.slice().sort((a, b) => b.lin - a.lin)[0];
        if (strongest) s += `The loudest interferer is cell ${NAMES[strongest.c]} at ${U.num(strongest.dbm, 0)} dBm. `;
        if (r.sinr < -6.7) s += `SINR **${U.num(r.sinr, 1)} dB** is too low even for the most robust modulation: **no service**.`;
        else {
          s += `SINR **${U.num(r.sinr, 1)} dB** allows ${r.rate.toFixed(0)} Mbit/s, but the cell is shared by ` +
            `**${load[r.s]}** phone${load[r.s] > 1 ? "s" : ""}, so this one gets **${r.share.toFixed(1)} Mbit/s**.`;
          if (r.sinr < 3) s += " It is near a cell edge, where a neighbour is almost as strong as its own cell.";
        }
        if (!p.full) s += " Cells with no phones are silent and cause no interference.";
        api.caption(s);
        const sinrs = res.map((x) => x.sinr), shares = res.map((x) => x.share);
        const busiest = load.indexOf(Math.max(...load));
        api.stats([
          ["Median SINR", `${U.num(U.percentile(sinrs, 0.5), 1)} dB`],
          ["Phones without service", U.pct(res.filter((x) => x.sinr < -6.7).length / res.length, 0)],
          ["Median throughput per phone", `${U.percentile(shares, 0.5).toFixed(1)} Mbit/s`],
          ["Cell edge (worst 5%)", `${U.percentile(shares, 0.05).toFixed(2)} Mbit/s`],
          ["Busiest cell", `${NAMES[busiest]} with ${load[busiest]} phones`],
        ]);
      }

      function drawMap(g) {
        const th = api.theme;
        g.save();
        g.beginPath();
        g.rect(0, 0, 562, 450);
        g.clip();
        if (p.map !== "none") {
          g.imageSmoothingEnabled = true;
          g.drawImage(heat, 0, 0, GW * GRID, GH * GRID);
        }
        const R = PXU / Math.sqrt(3);
        for (let c = 0; c < 7; c++) {
          g.beginPath();
          for (let i = 0; i < 6; i++) {
            const a = (i * Math.PI) / 3 + Math.PI / 6;
            const x = sx[c] + R * Math.cos(a), y = sy[c] + R * Math.sin(a);
            if (i) g.lineTo(x, y); else g.moveTo(x, y);
          }
          g.closePath();
          g.strokeStyle = D.alpha(th.text, 0.18);
          g.lineWidth = 1;
          g.stroke();
        }
        res.forEach((r, i) => D.line(g, users[i].x, users[i].y, sx[r.s], sy[r.s] - 26, D.alpha(th.c[r.s], 0.35), 1));
        const r = res[sel];
        if (r) {
          const maxI = Math.max(...r.parts.map((q) => q.lin), 1e-30);
          for (const q of r.parts) {
            D.line(g, sx[q.c], sy[q.c] - 26, users[sel].x, users[sel].y, D.alpha(th.bad, 0.85), 0.8 + 3.5 * (q.lin / maxI), [5, 4]);
          }
          D.line(g, sx[r.s], sy[r.s] - 26, users[sel].x, users[sel].y, th.c[r.s], 3.5);
        }
        for (let c = 0; c < 7; c++) {
          D.circle(g, sx[c], sy[c] + 4, 10, D.alpha(th.c[c], 0.3));
          D.tower(g, sx[c], sy[c] + 4, 0.75, th.c[c]);
          D.label(g, NAMES[c], sx[c] + 15, sy[c] - 18, { size: 11, color: th.c[c], bg: th.bg });
        }
        res.forEach((q, i) => {
          const u = users[i];
          D.circle(g, u.x, u.y, i === sel ? 7 : 4.5, th.c[q.s], q.sinr < -6.7 ? th.bad : "#ffffff", i === sel ? 2.5 : 1.2);
        });
        if (users[sel]) D.circle(g, users[sel].x, users[sel].y, 12, null, th.text, 2);
        g.restore();
        D.line(g, 14, 438, 14 + PXU * (100 / p.isd) * 2, 438, th.text, 2);
        D.text(g, "200 m", 14, 432, { size: 10, color: th.text });
      }

      function drawPanel(g) {
        const th = api.theme, r = res[sel];
        if (!r) return;
        const x0 = 578, w = 205;
        D.text(g, `Phone #${sel + 1}: what it hears`, x0, 22, { size: 12, weight: 700, color: th.text });
        const sc = (dbm) => U.clamp((dbm + 130) / 100, 0, 1) * w;
        const rows = [{ label: `Cell ${NAMES[r.s]} (serving)`, dbm: r.rx[r.s], color: th.good }];
        for (const q of r.parts.slice().sort((a, b) => b.lin - a.lin).slice(0, 4)) rows.push({ label: `Cell ${NAMES[q.c]}`, dbm: q.dbm, color: th.bad });
        if (r.parts.length) rows.push({ label: "All interference", dbm: phy.linToDb(r.interf), color: th.bad });
        rows.push({ label: "Noise", dbm: NOISE, color: th.muted });
        rows.forEach((row, i) => {
          const y = 38 + i * 26;
          D.text(g, row.label, x0, y + 9, { size: 10, color: th.text });
          D.text(g, `${U.num(row.dbm, 0)} dBm`, x0 + w, y + 9, { size: 10, color: th.muted, align: "right" });
          g.fillStyle = D.alpha(row.color, 0.85);
          g.fillRect(x0, y + 12, sc(row.dbm), 8);
        });
        let y = 38 + rows.length * 26 + 14;
        D.text(g, `SINR = ${U.num(r.sinr, 1)} dB`, x0, y, { size: 11, weight: 700, color: r.sinr < -6.7 ? th.bad : th.text });
        D.text(g, "signal vs (interference + noise)", x0, y + 13, { size: 9.5, color: th.muted });
        y += 32;
        D.text(g, "Phones per cell", x0, y, { size: 12, weight: 700, color: th.text });
        const maxLoad = Math.max(...load, 1);
        for (let c = 0; c < 7; c++) {
          const yy = y + 10 + c * 18;
          D.text(g, NAMES[c], x0, yy + 10, { size: 11, weight: 700, color: th.c[c] });
          g.fillStyle = D.alpha(th.c[c], 0.8);
          g.fillRect(x0 + 16, yy + 2, (load[c] / maxLoad) * 140, 10);
          D.text(g, String(load[c]), x0 + 162, yy + 11, { size: 10, color: th.text });
        }
      }

      setUsers();
      compute();
      report();
      return {
        update,
        draw(g) { drawMap(g); drawPanel(g); },
        onChange(key) { if (key === "users") setUsers(); if (key === "map" || key === "f" || key === "isd") heatKey = ""; compute(); report(); },
        onTheme() { heatKey = ""; compute(); },
        pointerDown(x, y) {
          let best = -1, bd = 26;
          users.forEach((u, i) => { const d = Math.hypot(u.x - x, u.y - y); if (d < bd) { bd = d; best = i; } });
          if (best >= 0) { sel = best; report(); }
          return false;
        },
        cursor(x, y) { return users.some((u) => Math.hypot(u.x - x, u.y - y) < 26) ? "pointer" : ""; },
      };
    },
  });
})();
