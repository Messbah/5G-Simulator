/* Lesson 4 - path loss: drag a phone away from a base station, watch the link budget. */
(function () {
  "use strict";
  const { draw: D, U, phy } = Anim;

  const MAP = { x: 20, y: 30, w: 500, h: 400 };
  const BS = { x: 55, y: 230 };
  const SCALE = 460 / 2000;               // px per metre (2 km across the map)
  const BUD = { x: 580, y: 42, w: 200, h: 360 };

  Anim.register("04_path_loss", {
    title: "How far does the signal reach?",
    intro: "The base station sends waves that spread out and weaken with distance. The colours show how strong the " +
      "signal is; grey means too weak to use. **Drag the phone** (or let it walk) and watch the link budget on the right.",
    width: 800,
    height: 450,
    draggable: true,
    log: false,
    controls: [
      { key: "f", type: "select", label: "Carrier frequency", value: 3.5, options: [
        [0.7, "0.7 GHz (low band)"], [1.8, "1.8 GHz"], [3.5, "3.5 GHz (mid band)"], [6, "6 GHz"], [28, "28 GHz (mmWave)"]] },
      { key: "env", type: "select", label: "Environment", value: "uma_nlos", options: [
        ["fspl", "Free space (nothing in the way)"], ["uma_los", "City, clear line of sight"],
        ["uma_nlos", "City, behind buildings"]] },
      { key: "tx", type: "range", label: "Transmit power", min: 20, max: 60, step: 1, value: 43, unit: "dBm" },
      { key: "gain", type: "range", label: "Antenna gains", min: 0, max: 40, step: 1, value: 15, unit: "dBi" },
      { key: "bw", type: "select", label: "Bandwidth (sets the noise)", value: 100, options: [
        [20, "20 MHz"], [100, "100 MHz"], [400, "400 MHz"]] },
      { key: "req", type: "range", label: "SNR the phone needs", min: -5, max: 25, step: 1, value: 10, unit: "dB" },
      { key: "walk", type: "check", label: "Phone walks back and forth", value: true },
    ],

    create(api) {
      const p = api.p;
      const heat = api.makeCanvas(MAP.w, MAP.h);
      const phone = { x: 330, y: 230, dir: 1 };
      let dragging = false, waves = [], emit = 0, plShown = 120;
      const rb = api.rng(7);
      const buildings = [];
      while (buildings.length < 34) {
        const b = { x: MAP.x + rb.range(10, MAP.w - 30), y: MAP.y + rb.range(10, MAP.h - 30), w: rb.range(12, 30), h: rb.range(12, 30) };
        if (Math.hypot(b.x - BS.x, b.y - BS.y) > 45 && Math.abs(b.y + b.h / 2 - BS.y) > 22) buildings.push(b);
      }

      const noise = () => phy.noiseDbm(p.bw * 1e6, 7);
      const prx = (d) => p.tx + p.gain - phy.pathLossDb(p.env, d, p.f);
      const distM = () => Math.max(Math.hypot(phone.x - BS.x, phone.y - BS.y) / SCALE, 10);
      let range = 0;

      function rebuild() {
        const g = heat.getContext("2d");
        g.clearRect(0, 0, MAP.w, MAP.h);
        const cx = BS.x - MAP.x, cy = BS.y - MAP.y, n = noise();
        for (let r = 560; r >= 2; r -= 3) {
          const snr = prx(r / SCALE) - n;
          g.fillStyle = snr < p.req ? "rgba(140,140,140,0.22)" : `rgba(${D.ramp(D.RDYLGN, (snr - p.req) / 25).map((v) => v | 0).join(",")},0.6)`;
          g.beginPath();
          g.arc(cx, cy, r, 0, Math.PI * 2);
          g.fill();
        }
        range = phy.maxRangeM(p.tx, n + p.req, p.f, p.env, p.gain);
      }

      function update(dt) {
        emit -= dt;
        if (emit <= 0) { waves.push(0); emit = 0.5; }
        waves = waves.map((r) => r + 140 * dt).filter((r) => r < 560);
        if (p.walk && !dragging) {
          phone.x += phone.dir * 55 * dt;
          if (phone.x > MAP.x + MAP.w - 18) { phone.x = MAP.x + MAP.w - 18; phone.dir = -1; }
          if (phone.x < BS.x + 22) { phone.x = BS.x + 22; phone.dir = 1; }
        }
        plShown = U.ease(plShown, phy.pathLossDb(p.env, distM(), p.f), 10, dt);
        report();
      }

      function report() {
        const d = distM(), pl = phy.pathLossDb(p.env, d, p.f), rx = prx(d), n = noise(), snr = rx - n;
        const more = phy.pathLossDb(p.env, 2 * d, p.f) - pl;
        let s = `The phone is **${d < 1000 ? d.toFixed(0) + " m" : (d / 1000).toFixed(2) + " km"}** away. ` +
          `On the way the signal loses **${pl.toFixed(0)} dB**: it arrives about ${U.sci(Math.pow(10, pl / 10))} times weaker than it left. ` +
          `Received **${U.num(rx, 0)} dBm** against noise of ${U.num(n, 0)} dBm gives SNR **${U.num(snr, 1)} dB**. `;
        if (snr < p.req) {
          s += `That is below the ${p.req} dB needed: **no usable service**. Move closer, raise the power, or use a lower frequency.`;
        } else {
          const cqi = phy.sinrToCqi(snr);
          s += `Enough for CQI ${cqi} (${cqi ? phy.CQI[cqi - 1].mod : "none"}). `;
        }
        s += ` Doubling the distance from here would cost another **${more.toFixed(1)} dB** (in free space it is always 6 dB).`;
        api.caption(s);
        api.stats([
          ["Distance", d < 1000 ? `${d.toFixed(0)} m` : `${(d / 1000).toFixed(2)} km`],
          ["Path loss", `${pl.toFixed(1)} dB`],
          ["Received power", `${U.num(rx, 1)} dBm`],
          ["Noise floor", `${U.num(n, 1)} dBm`],
          ["SNR", `${U.num(snr, 1)} dB`],
          ["Coverage radius", range <= 0 ? "none" : range >= 1e5 ? "more than 100 km" : range < 1000 ? `${range.toFixed(0)} m` : `${(range / 1000).toFixed(2)} km`],
        ]);
      }

      function drawMap(g) {
        const th = api.theme;
        g.save();
        g.beginPath();
        g.rect(MAP.x, MAP.y, MAP.w, MAP.h);
        g.clip();
        g.drawImage(heat, MAP.x, MAP.y, MAP.w, MAP.h);
        if (p.env !== "fspl") {
          g.fillStyle = D.alpha(th.text, 0.16);
          for (const b of buildings) g.fillRect(b.x, b.y, b.w, b.h);
        }
        for (const r of waves) {
          const snr = prx(r / SCALE) - noise();
          g.strokeStyle = D.alpha(th.accent, U.clamp((snr - p.req + 12) / 40, 0.04, 0.75));
          g.lineWidth = 2;
          g.beginPath();
          g.arc(BS.x, BS.y, r, 0, Math.PI * 2);
          g.stroke();
        }
        const rr = range * SCALE;
        if (rr > 0 && rr < 700) {
          g.setLineDash([6, 5]);
          g.strokeStyle = th.text;
          g.lineWidth = 1.5;
          g.beginPath();
          g.arc(BS.x, BS.y, rr, 0, Math.PI * 2);
          g.stroke();
          g.setLineDash([]);
          const lx = BS.x + rr * Math.cos(-0.9), ly = BS.y + rr * Math.sin(-0.9);
          if (lx < MAP.x + MAP.w - 40 && ly > MAP.y + 10) D.label(g, "edge of coverage", lx, ly, { size: 10, color: th.text, bg: th.bg });
        }
        // scale bar
        D.line(g, MAP.x + 12, MAP.y + MAP.h - 14, MAP.x + 12 + 500 * SCALE, MAP.y + MAP.h - 14, th.text, 2);
        D.text(g, "500 m", MAP.x + 12, MAP.y + MAP.h - 20, { size: 10, color: th.text });
        g.restore();
        g.strokeStyle = th.border;
        g.strokeRect(MAP.x, MAP.y, MAP.w, MAP.h);

        // link line + phone
        const d = distM(), snr = prx(d) - noise();
        D.line(g, BS.x, BS.y - 26, phone.x, phone.y, D.alpha(th.text, 0.6), 1.5, [5, 4]);
        D.tower(g, BS.x, BS.y + 14, 1, th.text);
        D.phone(g, phone.x, phone.y, 1.15, snr < p.req ? th.bad : th.text);
        const bars = snr < p.req ? 0 : U.clamp(Math.floor((snr - p.req) / 5) + 1, 1, 5);
        D.rr(g, phone.x + 11, phone.y - 26, 32, 20, 4);
        g.fillStyle = th.bg; g.fill();
        D.bars(g, phone.x + 15, phone.y - 9, bars, bars ? th.good : th.bad, D.alpha(th.muted, 0.35));
        D.label(g, snr < p.req ? "no service" : `${U.num(snr, 0)} dB SNR`, phone.x, phone.y + 24,
          { size: 11, color: snr < p.req ? th.bad : th.text, bg: th.bg });
        D.text(g, `Map: ${p.f} GHz, ${p.env === "fspl" ? "free space" : p.env === "uma_los" ? "city, line of sight" : "city, behind buildings"}`,
          MAP.x, MAP.y - 10, { size: 12, weight: 700, color: th.text });
      }

      function drawBudget(g) {
        const th = api.theme;
        const P = D.plot(BUD, 0, 1, -140, 70);
        D.axes(g, P, th, { yticks: [60, 20, -20, -60, -100, -140], title: "Link budget", ylabel: "dBm" });
        const top = p.tx + p.gain, rx = top - plShown, n = noise();
        const cols = [
          { x: 600, from: 0, to: p.tx, color: th.c[0], label: "transmit", txt: `${p.tx}` },
          { x: 645, from: p.tx, to: top, color: th.good, label: "antennas", txt: `+${p.gain}` },
          { x: 690, from: top, to: rx, color: th.bad, label: "path loss", txt: `\u2212${plShown.toFixed(0)}` },
        ];
        for (const c of cols) {
          const y1 = P.y(Math.max(c.from, c.to)), y2 = P.y(Math.min(c.from, c.to));
          g.fillStyle = D.alpha(c.color, 0.8);
          g.fillRect(c.x - 15, y1, 30, Math.max(y2 - y1, 1));
          D.text(g, c.txt, c.x, y1 - 4, { size: 10.5, weight: 700, color: c.color, align: "center" });
          D.text(g, c.label, c.x, BUD.y + BUD.h + 13, { size: 10, color: th.muted, align: "center" });
        }
        D.line(g, 600, P.y(p.tx), 645, P.y(p.tx), th.muted, 1, [2, 2]);
        D.line(g, 645, P.y(top), 690, P.y(top), th.muted, 1, [2, 2]);
        // received marker
        const yr = P.y(rx);
        D.line(g, 690, yr, 760, yr, th.text, 2);
        D.text(g, `RX ${U.num(rx, 0)}`, 722, yr - 4, { size: 10.5, weight: 700, color: th.text, align: "center" });
        // noise and needed level
        const yn = P.y(n), yq = P.y(n + p.req);
        D.line(g, BUD.x, yn, BUD.x + BUD.w, yn, th.muted, 1.5, [5, 3]);
        D.text(g, `noise ${U.num(n, 0)}`, BUD.x + 4, yn + 12, { size: 10, color: th.muted });
        D.line(g, BUD.x, yq, BUD.x + BUD.w, yq, th.warn, 1.2, [2, 3]);
        D.text(g, "needed", BUD.x + 4, yq - 4, { size: 10, color: th.warn });
        // SNR bracket
        const ok = rx - n >= p.req;
        D.line(g, 772, yr, 772, yn, ok ? th.good : th.bad, 2);
        D.line(g, 767, yr, 777, yr, ok ? th.good : th.bad, 2);
        D.line(g, 767, yn, 777, yn, ok ? th.good : th.bad, 2);
        D.label(g, `SNR ${U.num(rx - n, 0)} dB`, 752, (yr + yn) / 2, { size: 10, color: ok ? th.good : th.bad, bg: th.bg });
      }

      rebuild();
      report();
      return {
        update,
        draw(g) { drawMap(g); drawBudget(g); },
        onChange() { rebuild(); report(); },
        onTheme() { rebuild(); },
        pointerDown(x, y) {
          if (Math.hypot(x - phone.x, y - phone.y) < 26) { dragging = true; return true; }
          if (x > MAP.x && x < MAP.x + MAP.w && y > MAP.y && y < MAP.y + MAP.h) {
            phone.x = x; phone.y = y; dragging = true; report(); return true;
          }
          return false;
        },
        pointerMove(x, y) {
          phone.x = U.clamp(x, BS.x + 15, MAP.x + MAP.w - 12);
          phone.y = U.clamp(y, MAP.y + 15, MAP.y + MAP.h - 15);
          report();
        },
        pointerUp() { dragging = false; },
        cursor: (x, y) => (Math.hypot(x - phone.x, y - phone.y) < 26 ? "grab" : x > MAP.x && x < MAP.x + MAP.w ? "crosshair" : ""),
      };
    },
  });
})();
