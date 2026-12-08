/* Lesson 17 - network slicing: three slices share one pipe over a day. */
(function () {
  "use strict";
  const { draw: D, U, phy } = Anim;

  const CAP = 1000;
  const HOURS_PER_S = 0.4;                 // a day takes 60 s at 1x
  const PIPE = { x: 200, y: 64, w: 360, h: 260 };
  const PX = PIPE.h / CAP;                 // px per Mbit/s
  const SL = [
    { name: "URLLC", key: "urllc", prio: 1, icon: "U", what: "factory robots, remote control" },
    { name: "mMTC", key: "mmtc", prio: 2, icon: "M", what: "sensors and meters" },
    { name: "eMBB", key: "embb", prio: 3, icon: "E", what: "phones: video, browsing" },
  ];
  const COLOR = { URLLC: 3, mMTC: 2, eMBB: 0 };
  const clock = (h) => `${String(Math.floor(h) % 24).padStart(2, "0")}:${String(Math.floor((h % 1) * 60)).padStart(2, "0")}`;

  Anim.register("17_slicing", {
    title: "Sharing one pipe",
    intro: "One 1000 Mbit/s carrier is shared by three **slices** (left). Each slice has a guaranteed share. Watch a day go by: " +
      "in **static** slicing a slice can never use more than its share, even when the others leave theirs idle. " +
      "In **dynamic** slicing idle capacity is lent out (striped), but guarantees still hold.",
    width: 800,
    height: 450,
    speeds: [0.5, 1, 2, 4, 8],
    controls: [
      { key: "mode", type: "select", label: "Slicing", value: "static", options: [
        ["static", "Static: fixed reserved shares"], ["dynamic", "Dynamic: lend what is idle"]] },
      { key: "embb", type: "range", label: "eMBB guaranteed share", min: 0, max: 100, step: 5, value: 45, unit: "%" },
      { key: "urllc", type: "range", label: "URLLC guaranteed share", min: 0, max: 100, step: 5, value: 20, unit: "%" },
      { key: "mmtc", type: "range", label: "mMTC guaranteed share", min: 0, max: 100, step: 5, value: 10, unit: "%" },
      { key: "flash", type: "check", label: "Flash crowd 21:00\u201322:00 (stadium event)", value: true },
      { type: "button", label: "URLLC burst (1 hour)", action: "burst" },
      { type: "button", label: "Jump to 20:30", action: "jump" },
    ],

    create(api) {
      const p = api.p;
      const r = api.rng(5);
      const base = Array.from({ length: 97 }, (_, i) => {
        const h = i / 4;
        return {
          eMBB: 250 + 450 * Math.exp(-((h - 20.5) ** 2) / 8) + 80 * r(),
          URLLC: 70 + 15 * r(),
          mMTC: 30 + 40 * (Math.sin((h * 2 * Math.PI) / 6) > 0.9 ? 1 : 0) + 5 * r(),
        };
      });
      let hour = 7, burstUntil = -1, alloc = null, shown = { URLLC: 0, mMTC: 0, eMBB: 0 }, flow = 0;
      const status = {};
      const particles = SL.map(() => Array.from({ length: 40 }, () => ({ off: r(), y: r() })));

      function demandAt(h) {
        const hh = ((h % 24) + 24) % 24, i = Math.floor(hh * 4), f = hh * 4 - i;
        const d = {};
        for (const s of SL) d[s.name] = base[i][s.name] + (base[i + 1][s.name] - base[i][s.name]) * f;
        if (p.flash && hh >= 21 && hh < 22) d.eMBB = 1400;
        if (h < burstUntil) d.URLLC += 200;
        return d;
      }
      function shares() {
        const raw = { eMBB: p.embb / 100, URLLC: p.urllc / 100, mMTC: p.mmtc / 100 };
        const sum = raw.eMBB + raw.URLLC + raw.mMTC;
        if (sum > 1) for (const k in raw) raw[k] /= sum;
        return { s: raw, sum };
      }

      function compute() {
        const d = demandAt(hour), { s } = shares();
        alloc = phy.allocateSlices(CAP, SL.map((x) => ({ name: x.name, demand: d[x.name], share: s[x.name], priority: x.prio })), p.mode === "dynamic");
        alloc.demand = d;
        alloc.share = s;
      }

      function watch() {
        for (const s of SL) {
          const sat = alloc.sat[s.name];
          const short = sat < 0.99;
          if (status[s.name] !== undefined && short !== status[s.name]) {
            api.log(short ? `${clock(hour)} **${s.name}** demand not fully met (${U.pct(sat, 0)})` : `${clock(hour)} ${s.name} fully served again`,
              short ? (s.name === "URLLC" ? "bad" : "warn") : "good");
          }
          status[s.name] = short;
        }
        const borrowing = p.mode === "dynamic" && alloc.alloc.eMBB > alloc.share.eMBB * CAP + 1;
        if (status.borrow !== undefined && borrowing !== status.borrow && borrowing) api.log(`${clock(hour)} eMBB starts **borrowing** idle capacity`, "good");
        status.borrow = borrowing;
      }

      function update(dt) {
        const before = hour;
        hour += dt * HOURS_PER_S;
        if (p.flash && Math.floor(before % 24) === 20 && Math.floor(hour % 24) === 21) api.log(`21:00 **Flash crowd**: eMBB wants 1400 Mbit/s, more than the whole carrier`, "warn");
        compute();
        watch();
        for (const s of SL) shown[s.name] = U.ease(shown[s.name], alloc.alloc[s.name], 6, dt);
        flow = (flow + dt * 0.35) % 1;
        report();
      }

      function report() {
        const a = alloc.alloc, d = alloc.demand, { sum } = shares();
        let s = `${clock(hour)}. `;
        if (sum > 1) s += `The guaranteed shares add up to ${Math.round(sum * 100)}%, so they are scaled down to fit. `;
        const idle = SL.reduce((acc, x) => acc + Math.max(0, alloc.share[x.name] * CAP - a[x.name]), 0);
        if (p.mode === "static") {
          if (a.eMBB < d.eMBB - 1) {
            s += `eMBB needs **${d.eMBB.toFixed(0)} Mbit/s** but static slicing caps it at its share of **${(alloc.share.eMBB * CAP).toFixed(0)}**, ` +
              `while **${(idle + (1 - alloc.share.eMBB - alloc.share.URLLC - alloc.share.mMTC) * CAP).toFixed(0)} Mbit/s** sits idle. Switch to dynamic to see the difference.`;
          } else s += `Every slice fits inside its own share right now. ${idle.toFixed(0)} Mbit/s of reserved capacity is idle.`;
        } else {
          const borrowed = Math.max(0, a.eMBB - alloc.share.eMBB * CAP);
          s += borrowed > 1
            ? `Dynamic slicing lends idle capacity: eMBB is using **${borrowed.toFixed(0)} Mbit/s** more than its own share. `
            : "Every slice fits inside its own share right now. ";
          s += `URLLC still gets ${U.pct(alloc.sat.URLLC, 0)} of what it asks for: its guarantee and top priority protect it.`;
          if (a.eMBB < d.eMBB - 1) s += ` eMBB wants more than is left (${(d.eMBB - a.eMBB).toFixed(0)} Mbit/s short): no slicing can create capacity.`;
        }
        api.caption(s);
        api.stats([
          ["Time of day", clock(hour)],
          ["Capacity used", U.pct(alloc.util, 0)],
          ["eMBB served / wanted", `${a.eMBB.toFixed(0)} / ${d.eMBB.toFixed(0)} Mbit/s`],
          ["URLLC served / wanted", `${a.URLLC.toFixed(0)} / ${d.URLLC.toFixed(0)} Mbit/s`],
          ["mMTC served / wanted", `${a.mMTC.toFixed(0)} / ${d.mMTC.toFixed(0)} Mbit/s`],
        ]);
      }

      function stripes(g, x, y, w, h, color) {
        g.save();
        g.beginPath();
        g.rect(x, y, w, h);
        g.clip();
        g.strokeStyle = color;
        g.lineWidth = 2;
        for (let i = -h; i < w; i += 8) { g.beginPath(); g.moveTo(x + i, y + h); g.lineTo(x + i + h, y); g.stroke(); }
        g.restore();
      }

      function drawPipe(g) {
        const th = api.theme, a = alloc;
        D.text(g, "The carrier: 1000 Mbit/s", PIPE.x, PIPE.y - 22, { size: 12, weight: 700, color: th.text });
        D.rr(g, PIPE.x, PIPE.y, PIPE.w, PIPE.h, 14);
        g.fillStyle = D.alpha(th.muted, 0.1);
        g.fill();
        g.save();
        D.rr(g, PIPE.x, PIPE.y, PIPE.w, PIPE.h, 14);
        g.clip();
        let y = PIPE.y;
        const bands = {};
        for (const s of SL) {
          const c = th.c[COLOR[s.name]], own = a.share[s.name] * CAP, used = shown[s.name];
          if (p.mode === "static") {
            const hOwn = own * PX, hUsed = Math.min(used, own) * PX;
            g.fillStyle = D.alpha(c, 0.75);
            g.fillRect(PIPE.x, y, PIPE.w, hUsed);
            if (hOwn - hUsed > 0.5) {
              g.fillStyle = D.alpha(c, 0.08);
              g.fillRect(PIPE.x, y + hUsed, PIPE.w, hOwn - hUsed);
              stripes(g, PIPE.x, y + hUsed, PIPE.w, hOwn - hUsed, D.alpha(th.muted, 0.25));
              if (hOwn - hUsed > 14) D.text(g, "reserved, idle", PIPE.x + PIPE.w - 8, y + hUsed + (hOwn - hUsed) / 2 + 4, { size: 10, color: th.muted, align: "right" });
            }
            bands[s.name] = { y, h: hUsed };
            D.line(g, PIPE.x, y + hOwn, PIPE.x + PIPE.w, y + hOwn, D.alpha(c, 0.9), 1.5, [5, 4]);
            y += hOwn;
          } else {
            const hUsed = used * PX, hOwn = Math.min(used, own) * PX;
            g.fillStyle = D.alpha(c, 0.75);
            g.fillRect(PIPE.x, y, PIPE.w, hOwn);
            if (hUsed - hOwn > 0.5) {
              g.fillStyle = D.alpha(c, 0.45);
              g.fillRect(PIPE.x, y + hOwn, PIPE.w, hUsed - hOwn);
              stripes(g, PIPE.x, y + hOwn, PIPE.w, hUsed - hOwn, D.alpha("#ffffff", 0.55));
              if (hUsed - hOwn > 14) D.text(g, "borrowed", PIPE.x + PIPE.w - 8, y + hOwn + (hUsed - hOwn) / 2 + 4, { size: 10, weight: 700, color: "#fff", align: "right" });
            }
            bands[s.name] = { y, h: hUsed };
            y += hUsed;
          }
        }
        if (PIPE.y + PIPE.h - y > 14) D.text(g, p.mode === "static" ? "not reserved by anyone" : "free", PIPE.x + PIPE.w / 2, (y + PIPE.y + PIPE.h) / 2 + 4, { size: 11, color: th.muted, align: "center" });
        // flowing particles
        SL.forEach((s, si) => {
          const b = bands[s.name];
          if (!b || b.h < 2) return;
          const n = Math.round(U.clamp(b.h / 6, 2, 40));
          for (let i = 0; i < n; i++) {
            const q = particles[si][i];
            D.circle(g, PIPE.x + ((q.off + flow) % 1) * PIPE.w, b.y + 2 + q.y * (b.h - 4), 2, "rgba(255,255,255,0.85)");
          }
          if (b.h > 14) D.text(g, `${s.name} ${shown[s.name].toFixed(0)}`, PIPE.x + 8, b.y + Math.min(b.h, 40) / 2 + 4, { size: 11, weight: 700, color: "#fff" });
        });
        g.restore();
        // guarantee ruler
        let ry = PIPE.y;
        for (const s of SL) {
          const hh = a.share[s.name] * CAP * PX;
          g.fillStyle = th.c[COLOR[s.name]];
          g.fillRect(PIPE.x - 8, ry, 4, Math.max(hh - 1, 0));
          ry += hh;
        }
        D.text(g, "guarantees", PIPE.x - 6, PIPE.y + PIPE.h + 14, { size: 10, color: th.muted, align: "center" });
        // sources on the left, with unmet demand
        SL.forEach((s, i) => {
          const y0 = 98 + i * 86, c = th.c[COLOR[s.name]], dem = alloc.demand[s.name], unmet = Math.max(0, dem - alloc.alloc[s.name]);
          D.circle(g, 26, y0, 13, c);
          D.text(g, s.icon, 26, y0 + 4.5, { size: 13, weight: 700, color: "#fff", align: "center" });
          D.text(g, s.name, 46, y0 - 2, { size: 12, weight: 700, color: c });
          D.text(g, `wants ${dem.toFixed(0)} Mbit/s`, 46, y0 + 12, { size: 10.5, color: th.text });
          D.text(g, s.what, 12, y0 + 30, { size: 9.5, color: th.muted });
          const b = bands[s.name];
          const ty = b && b.h > 1 ? b.y + b.h / 2 : PIPE.y + 10;
          D.arrow(g, 160, y0, PIPE.x - 12, U.clamp(ty, PIPE.y + 4, PIPE.y + PIPE.h - 4), D.alpha(c, 0.8), 2, 7);
          if (unmet > 1) {
            const hq = U.clamp(unmet * PX, 3, 60);
            g.fillStyle = D.alpha(th.bad, 0.75);
            g.fillRect(150, y0 - hq - 6, 9, hq);
            D.label(g, `\u2212${unmet.toFixed(0)} waiting`, 155, y0 - hq - 16, { size: 10, color: "#fff", bg: th.bad });
          }
        });
      }

      function drawPanel(g) {
        const th = api.theme, x0 = 596;
        D.text(g, clock(hour), 786, 40, { size: 26, weight: 700, color: th.text, align: "right" });
        const hh = ((hour % 24) + 24) % 24;
        D.text(g, hh >= 21 && hh < 22 && p.flash ? "stadium event!" : hh < 6 ? "night" : hh < 17 ? "day" : "evening", 786, 58, { size: 11, color: th.muted, align: "right" });
        D.text(g, "Demand served", x0, 92, { size: 12, weight: 700, color: th.text });
        SL.forEach((s, i) => {
          const y = 104 + i * 34, sat = alloc.sat[s.name], c = th.c[COLOR[s.name]];
          D.text(g, s.name, x0, y + 11, { size: 11, weight: 700, color: c });
          g.fillStyle = D.alpha(th.muted, 0.2);
          g.fillRect(x0 + 52, y + 1, 110, 13);
          g.fillStyle = sat < 0.99 ? th.bad : c;
          g.fillRect(x0 + 52, y + 1, 110 * sat, 13);
          D.text(g, U.pct(sat, 0), 790, y + 12, { size: 11, color: th.text, align: "right" });
        });
        const y = 220;
        D.text(g, "Capacity used", x0, y, { size: 12, weight: 700, color: th.text });
        g.fillStyle = D.alpha(th.muted, 0.2);
        g.fillRect(x0, y + 10, 160, 16);
        g.fillStyle = th.accent;
        g.fillRect(x0, y + 10, 160 * alloc.util, 16);
        D.text(g, U.pct(alloc.util, 0), 790, y + 23, { size: 11, color: th.text, align: "right" });
        D.text(g, p.mode === "static" ? "Static: each slice stays in its own lane" : "Dynamic: idle capacity is lent out", x0, y + 52, { size: 10.5, weight: 700, color: th.text });
        D.text(g, "dashed lines / left ruler = guarantees", x0, y + 68, { size: 10, color: th.muted });
      }

      function drawDay(g) {
        const th = api.theme;
        const P = D.plot({ x: 52, y: 360, w: 734, h: 70 }, 0, 24, 0, 1600);
        D.axes(g, P, th, { yticks: [0, 1000], xticks: [0, 3, 6, 9, 12, 15, 18, 21, 24], xfmt: (v) => `${v}:00`,
          title: "Demand over the day (Mbit/s)", ylabel: "red line = carrier capacity" });
        D.line(g, P.r.x, P.y(CAP), P.r.x + P.r.w, P.y(CAP), th.bad, 1.2);
        for (const s of SL) {
          g.beginPath();
          for (let i = 0; i <= 192; i++) {
            const h = i / 8, x = P.x(h), yv = P.y(demandAt(Math.floor(hour / 24) * 24 + h)[s.name]);
            if (i) g.lineTo(x, yv); else g.moveTo(x, yv);
          }
          g.strokeStyle = th.c[COLOR[s.name]];
          g.lineWidth = 1.6;
          g.stroke();
        }
        const xc = P.x(((hour % 24) + 24) % 24);
        D.line(g, xc, P.r.y, xc, P.r.y + P.r.h, th.text, 2);
      }

      compute();
      watch();
      for (const s of SL) shown[s.name] = alloc.alloc[s.name];
      report();
      return {
        update,
        draw(g) { drawPipe(g); drawPanel(g); drawDay(g); },
        onChange(key) {
          compute();
          if (key === "mode") api.log(p.mode === "dynamic" ? "Switched to **dynamic** slicing: idle capacity can be lent" : "Switched to **static** slicing: no lending", "warn");
          report();
        },
        action(name) {
          if (name === "burst") { burstUntil = hour + 1; api.log(`${clock(hour)} **URLLC burst**: +200 Mbit/s for one hour`, "warn"); }
          if (name === "jump") { hour = Math.floor(hour / 24) * 24 + 20.5; api.log("Jumped to 20:30"); }
          compute();
          report();
        },
        clock: () => `${clock(hour)} \u00b7 a day takes ${Math.round(24 / HOURS_PER_S)} s at 1\u00d7`,
      };
    },
  });
})();
