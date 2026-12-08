/* Lesson 1 - numerology: the same packets on four slot clocks. */
(function () {
  "use strict";
  const { draw: D, U } = Anim;

  const SPAN = 3.2;            // ms of time visible in the lanes
  const NOW_FRAC = 0.62;       // where "now" sits in the window
  const X0 = 160, X1 = 786;
  const PX = (X1 - X0) / SPAN; // px per ms
  const LANE_Y = 46, LANE_H = 46, LANE_GAP = 62;
  const MS_PER_S = 0.4;        // simulated ms per real second at 1x
  const MUS = [0, 1, 2, 3];

  Anim.register("01_numerology", {
    title: "Slots on the clock",
    intro: "Four numerologies run side by side. The **same packets** arrive on all four lanes at the same moment " +
      "(the triangles). A lane can only start sending at its next slot boundary, so watch how long each packet " +
      "waits (dotted line) before it is sent (coloured block).",
    width: 800,
    height: 450,
    controls: [
      { key: "traffic", type: "range", label: "Packets arriving", min: 0.2, max: 4, step: 0.1, value: 1, unit: "per ms" },
      { key: "mini", type: "check", label: "Mini-slots: may start every 2 symbols", value: false },
      { key: "focus", type: "select", label: "Look closer at", value: 1, options: [
        [0, "mu 0 \u00b7 15 kHz"], [1, "mu 1 \u00b7 30 kHz"], [2, "mu 2 \u00b7 60 kHz"], [3, "mu 3 \u00b7 120 kHz"]] },
    ],

    create(api) {
      const p = api.p;
      const rnd = api.rng(11);
      let t = 0, nextArrival = 0.3, nextId = 1;
      let packets = [];
      let sums, counts, last = null;
      const resetStats = () => { sums = [0, 0, 0, 0]; counts = [0, 0, 0, 0]; };
      resetStats();

      const slotMs = (mu) => 1 / 2 ** mu;
      const unitMs = (mu) => (p.mini ? (slotMs(mu) * 2) / 14 : slotMs(mu));
      const xOf = (time) => X0 + (time - (t - NOW_FRAC * SPAN)) * PX;

      function arrive(ta) {
        const pk = { id: nextId++, ta, color: api.theme.c[(nextId - 2) % api.theme.c.length], lanes: [] };
        for (const mu of MUS) {
          const u = unitMs(mu);
          let start = Math.ceil(ta / u - 1e-9) * u;
          if (start < ta) start += u;
          const end = start + u;
          const row = packets.filter((q) => Math.abs(q.lanes[mu].start - start) < 1e-9).length % 3;
          pk.lanes.push({ start, end, row });
          sums[mu] += end - ta;
          counts[mu] += 1;
        }
        packets.push(pk);
        last = pk;
        const waits = pk.lanes.map((l) => (l.start - ta).toFixed(2)).join(" / ");
        api.log(`Packet #${pk.id} waits ${waits} ms (15 / 30 / 60 / 120 kHz)`);
      }

      function update(dt) {
        t += dt * MS_PER_S;
        while (nextArrival <= t) {
          arrive(nextArrival);
          nextArrival += rnd.exp(1 / p.traffic);
        }
        const oldest = t - NOW_FRAC * SPAN - 0.2;
        packets = packets.filter((q) => q.lanes.some((l) => l.end > oldest));
        report();
      }

      function report() {
        if (!last) {
          api.caption("Waiting for the first packet\u2026");
        } else {
          const a = last.lanes[0], b = last.lanes[3];
          let s = `Packet **#${last.id}** arrived at ${last.ta.toFixed(2)} ms. ` +
            `With 15 kHz it waits **${(a.start - last.ta).toFixed(2)} ms** for the next slot and is delivered after ` +
            `**${(a.end - last.ta).toFixed(2)} ms**. With 120 kHz it waits only **${(b.start - last.ta).toFixed(3)} ms** ` +
            `and is delivered after **${(b.end - last.ta).toFixed(3)} ms**.`;
          s += p.mini
            ? " Mini-slots of 2 symbols give 7 start times per slot, so the waits shrink about 7\u00d7."
            : " Shorter slots mean less waiting and a shorter send: that is how 5G cuts latency.";
          api.caption(s);
        }
        const st = MUS.map((mu) => [`${15 * 2 ** mu} kHz: average delay`,
          counts[mu] ? U.ms(sums[mu] / counts[mu]) : "\u2013"]);
        const u = unitMs(p.focus);
        st.push([`Theory for ${15 * 2 ** p.focus} kHz (wait \u00bd + send 1 unit)`, U.ms(1.5 * u)]);
        st.push(["Packets so far", String(counts[0])]);
        api.stats(st);
      }

      function drawLanes(g) {
        const th = api.theme;
        const tL = t - NOW_FRAC * SPAN, tR = tL + SPAN;
        // time ruler
        for (let v = Math.ceil(tL / 0.5) * 0.5; v <= tR; v += 0.5) {
          const x = xOf(v);
          D.line(g, x, 30, x, 34, th.muted, 1);
          D.text(g, `${v.toFixed(1)} ms`, x, 26, { size: 10, color: th.muted, align: "center" });
        }
        for (const mu of MUS) {
          const y = LANE_Y + mu * LANE_GAP;
          const slot = slotMs(mu), u = unitMs(mu);
          if (mu === p.focus) {
            D.rr(g, 6, y - 6, X1 - 2, LANE_H + 12, 8);
            g.fillStyle = D.alpha(th.accent, 0.08);
            g.fill();
          }
          D.text(g, `${15 * 2 ** mu} kHz`, 14, y + 15, { size: 13, weight: 700, color: th.c[mu] });
          D.text(g, `mu ${mu} \u00b7 slot ${slot} ms`, 14, y + 30, { size: 11, color: th.muted });
          if (last) {
            D.text(g, `last: ${(last.lanes[mu].end - last.ta).toFixed(2)} ms`, 14, y + 44,
              { size: 11, color: th.text });
          }
          g.save();
          g.beginPath();
          g.rect(X0, y, X1 - X0, LANE_H);
          g.clip();
          const k0 = Math.floor(tL / slot), k1 = Math.ceil(tR / slot);
          for (let k = k0; k <= k1; k++) {
            const xs = xOf(k * slot), w = slot * PX;
            g.fillStyle = k % 2 ? th.code : D.alpha(th.muted, 0.06);
            g.fillRect(xs, y, w, LANE_H);
            const symW = (slot / 14) * PX;
            if (symW >= 3) {
              for (let s = 1; s < 14; s++) {
                const strong = p.mini && s % 2 === 0;
                D.line(g, xs + s * symW, y + (strong ? 0 : LANE_H * 0.6), xs + s * symW, y + LANE_H,
                  D.alpha(th.muted, strong ? 0.6 : 0.3), strong ? 1.2 : 1);
              }
            }
            D.line(g, xs, y, xs, y + LANE_H, th.muted, 1.2);
          }
          const xNow = xOf(t);
          const rowH = LANE_H / 3;
          for (const q of packets) {
            const l = q.lanes[mu];
            const xs = xOf(l.start), xe = xOf(l.end), yy = y + l.row * rowH + 2;
            g.fillStyle = D.alpha(q.color, 0.22);
            g.fillRect(xs, yy, xe - xs, rowH - 4);
            g.setLineDash([3, 3]);
            g.strokeStyle = q.color;
            g.lineWidth = 1;
            g.strokeRect(xs, yy, xe - xs, rowH - 4);
            g.setLineDash([]);
            if (xNow > xs) {
              g.fillStyle = q.color;
              g.fillRect(xs, yy, Math.min(xe, xNow) - xs, rowH - 4);
            }
            const xa = xOf(q.ta);
            if (xs - xa > 1) D.line(g, xa, yy + rowH / 2 - 2, xs, yy + rowH / 2 - 2, q.color, 1.5, [2, 3]);
          }
          g.restore();
          for (const q of packets) {
            const xa = xOf(q.ta);
            if (xa < X0 || xa > X1) continue;
            g.beginPath();
            g.moveTo(xa - 5, y - 7); g.lineTo(xa + 5, y - 7); g.lineTo(xa, y);
            g.closePath();
            g.fillStyle = q.color;
            g.fill();
          }
        }
        const xNow = xOf(t);
        D.line(g, xNow, 36, xNow, LANE_Y + 3 * LANE_GAP + LANE_H + 4, th.text, 1.5);
        D.label(g, "now", xNow, LANE_Y + 3 * LANE_GAP + LANE_H + 12, { size: 10, color: th.text, bg: th.bg });
      }

      function drawGrid(g) {
        const th = api.theme;
        const ox = 40, oy = 432, sx = 170, sy = 78 / 1440;
        D.text(g, "One resource block for one slot", 20, 318, { size: 12, weight: 700, color: th.text });
        D.text(g, "12 subcarriers \u00d7 14 symbols = 168 resource elements, in every numerology",
          20, 333, { size: 10.5, color: th.muted });
        D.arrow(g, ox, oy, ox + 230, oy, th.muted, 1, 6);
        D.arrow(g, ox, oy, ox, oy - 86, th.muted, 1, 6);
        D.text(g, "time \u2192", ox + 230, oy + 13, { size: 10, color: th.muted, align: "right" });
        D.text(g, "\u2191 frequency", ox + 4, oy - 80, { size: 10, color: th.muted });
        for (const mu of MUS) {
          const w = slotMs(mu) * sx, hgt = 12 * 15 * 2 ** mu * sy, sel = mu === p.focus;
          if (sel) {
            g.fillStyle = D.alpha(th.c[mu], 0.25);
            g.fillRect(ox, oy - hgt, w, hgt);
            const cw = w / 14, ch = hgt / 12;
            if (cw >= 2.5) for (let i = 1; i < 14; i++) D.line(g, ox + i * cw, oy - hgt, ox + i * cw, oy, D.alpha(th.c[mu], 0.6), 0.7);
            if (ch >= 2.5) for (let j = 1; j < 12; j++) D.line(g, ox, oy - j * ch, ox + w, oy - j * ch, D.alpha(th.c[mu], 0.6), 0.7);
          }
          g.strokeStyle = th.c[mu];
          g.lineWidth = sel ? 2.5 : 1.5;
          g.strokeRect(ox, oy - hgt, w, hgt);
          D.text(g, `${15 * 2 ** mu} kHz`, ox + w + 4, oy - hgt + 10, { size: 10.5, weight: sel ? 700 : 400, color: th.c[mu] });
        }
      }

      function drawSubcarriers(g) {
        const th = api.theme;
        const mu = p.focus, scs = 15 * 2 ** mu;
        const L = 430, R = 786, base = 432, top = 360, span = 720;
        const fx = (f) => L + (f / span) * (R - L);
        D.text(g, "Wider subcarriers \u21d4 shorter symbols", L, 318, { size: 12, weight: 700, color: th.text });
        const symUs = 1000 / scs;
        D.text(g, `SCS ${scs} kHz \u2192 symbol 1/SCS = ${symUs.toFixed(1)} \u00b5s (+ cyclic prefix \u2248 ${(1000 / (14 * 2 ** mu)).toFixed(1)} \u00b5s)`,
          L, 333, { size: 10.5, color: th.muted });
        D.line(g, L, base, R, base, th.muted, 1);
        D.text(g, "frequency (kHz)", R, base + 13, { size: 10, color: th.muted, align: "right" });
        D.text(g, "0", L, base + 13, { size: 10, color: th.muted });
        g.save();
        g.beginPath();
        g.rect(L, top - 8, R - L, base - top + 9);
        g.clip();
        const n = Math.floor(span / scs);
        const mid = Math.floor(n / 2);
        for (let k = 0; k <= n; k++) {
          const fc = k * scs;
          g.beginPath();
          for (let i = 0; i <= 60; i++) {
            const f = fc + (i / 60 - 0.5) * 5 * scs;
            const x = (f - fc) / scs;
            const v = x === 0 ? 1 : Math.abs(Math.sin(Math.PI * x) / (Math.PI * x));
            const px = fx(f), py = base - v * (base - top);
            if (i === 0) g.moveTo(px, py); else g.lineTo(px, py);
          }
          g.strokeStyle = k === mid ? th.c[mu] : D.alpha(th.muted, 0.45);
          g.lineWidth = k === mid ? 2.2 : 1;
          g.stroke();
        }
        g.restore();
        D.text(g, "each peak sits on the zeros of its neighbours (orthogonal)", L, 352, { size: 10, color: th.muted });
      }

      report();
      return {
        update,
        draw(g) { drawLanes(g); drawGrid(g); drawSubcarriers(g); },
        onChange(key) {
          if (key === "mini") {
            resetStats();
            api.log(p.mini ? "Mini-slots switched on: averages restarted" : "Full slots again: averages restarted", "warn");
          }
          report();
        },
        clock: () => `t = ${t.toFixed(2)} ms \u00b7 slow motion: 1 s shows 0.4 ms`,
      };
    },
  });
})();
