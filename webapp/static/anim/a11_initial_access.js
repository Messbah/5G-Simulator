/* Lesson 11 - initial access: SSB beam sweep, then random access with collisions and power ramping. */
(function () {
  "use strict";
  const { draw: D, U, phy } = Anim;

  const BS = { x: 56, y: 205 };
  const MS_PER_S = 2;            // 20 ms SSB period takes 10 s at 1x
  const SSB_PERIOD = 20, RACH_PERIOD = 10, RACH_OFFSET = 5, RESP_MS = 4, MAX_TRIES = 10;

  Anim.register("11_initial_access", {
    title: "Finding the cell and getting in",
    intro: "Every 20 ms the base station **sweeps** its SSB beams, one direction at a time. A phone that has just " +
      "switched on listens to one sweep and picks its **best beam** (it takes that beam's colour). Then, at the next " +
      "random-access occasion, it sends a random **code** (preamble). Two phones with the same code **collide** and " +
      "must try again later, a bit louder.",
    width: 800,
    height: 450,
    speeds: [0.25, 0.5, 1, 2, 4],
    controls: [
      { key: "n", type: "range", label: "Phones", min: 2, max: 40, step: 1, value: 14 },
      { key: "beams", type: "select", label: "SSB beams", value: 8, options: [[4, "4"], [8, "8"], [16, "16"]] },
      { key: "codes", type: "select", label: "Preamble codes to pick from", value: 16, options: [[4, "4"], [16, "16"], [64, "64 (real 5G)"]],
        help: "Fewer codes make collisions easier to see." },
      { key: "margin", type: "range", label: "Loudness of the first try", min: -6, max: 6, step: 1, value: -1, unit: "dB" },
      { key: "ramp", type: "range", label: "Power ramp per try", min: 0, max: 6, step: 1, value: 2, unit: "dB" },
      { type: "button", label: "Switch all phones on again", action: "restart" },
      { type: "button", label: "Stadium: 40 phones at once", action: "stadium" },
    ],

    create(api) {
      const p = api.p;
      const rnd = api.rng(10);
      let t = 0, phones = [], lastOcc = null, collisions = 0, tries = 0, flash = [], lastBurst = -1, lastOccIdx = -1;

      function place() {
        const list = [];
        for (let i = 0; i < p.n; i++) {
          const ang = rnd.range(-55, 55), r = rnd.range(130, 360);
          const a = (ang * Math.PI) / 180;
          list.push({ ang, x: BS.x + r * Math.cos(a), y: BS.y - r * Math.sin(a) * 0.95, near: 1 - (r - 130) / 230,
            state: "listen", onAt: t + rnd.range(0, 6), best: -1, attempt: 0, nextOcc: 0, code: null, doneAt: 0, connectedAt: 0 });
        }
        return list;
      }
      function powerOn(msg) {
        phones = place(); lastOcc = null; collisions = 0; tries = 0; flash = [];
        if (msg) api.log(msg, "warn");
      }

      function sweepLen() { return Math.ceil(p.beams / 2) * 0.5; }          // ms, two SSBs per 0.5 ms slot
      function beamNow() { const f = (t % SSB_PERIOD) / sweepLen(); return f < 1 ? Math.floor(f * p.beams) : -1; }

      function endOfBurst(k) {
        const start = k * SSB_PERIOD;
        let n = 0;
        for (const ph of phones) {
          if (ph.state !== "listen" || ph.onAt > start) continue;
          const g = phy.ssbGainsDb(ph.ang, p.beams);
          ph.best = g.indexOf(Math.max(...g));
          ph.bestGain = g[ph.best];
          ph.state = "synced";
          ph.attempt = 1;
          ph.nextOcc = Math.ceil((start + sweepLen() - RACH_OFFSET) / RACH_PERIOD);
          n++;
        }
        if (n) api.log(`${t.toFixed(1)} ms: ${n} phone${n > 1 ? "s" : ""} heard the beam sweep and picked a beam`);
      }

      function occasion(j) {
        const sending = phones.filter((ph) => (ph.state === "synced" || ph.state === "backoff") && ph.nextOcc <= j);
        if (!sending.length) return;
        for (const ph of sending) ph.code = 1 + rnd.int(p.codes);
        const count = {};
        for (const ph of sending) count[ph.code] = (count[ph.code] || 0) + 1;
        const result = { j, at: t, rows: {}, ok: 0, coll: 0, quiet: 0 };
        for (const ph of sending) {
          tries++;
          const margin = p.margin + (ph.near - 0.5) * 3 + p.ramp * (ph.attempt - 1);
          const heard = rnd() < phy.detectProb(margin), unique = count[ph.code] === 1;
          const row = result.rows[ph.code] || (result.rows[ph.code] = { phones: [], status: "" });
          row.phones.push(ph);
          flash.push({ ph, until: t + 6, ok: unique && heard, coll: !unique });
          if (unique && heard) { ph.state = "connecting"; ph.doneAt = t + RESP_MS; row.status = "ok"; result.ok++; }
          else {
            if (!unique) { collisions++; result.coll++; row.status = "collision"; }
            else { result.quiet++; row.status = "quiet"; }
            ph.attempt++;
            ph.nextOcc = j + 1 + rnd.int(4);
            ph.state = ph.attempt > MAX_TRIES ? "failed" : "backoff";
          }
        }
        lastOcc = result;
        const parts = [`${sending.length} sent`];
        if (result.ok) parts.push(`${result.ok} got in`);
        if (result.coll) parts.push(`**${result.coll} collided**`);
        if (result.quiet) parts.push(`${result.quiet} too quiet`);
        api.log(`${t.toFixed(0)} ms, occasion ${j}: ${parts.join(", ")}`, result.coll ? "bad" : result.ok ? "good" : "warn");
      }

      function update(dt) {
        const t1 = t + dt * MS_PER_S;
        // process events in time order
        for (;;) {
          const nb = (lastBurst + 1) * SSB_PERIOD + sweepLen(), no = (lastOccIdx + 1) * RACH_PERIOD + RACH_OFFSET;
          const next = Math.min(nb, no);
          if (next > t1) break;
          t = next;
          if (next === nb) { lastBurst++; endOfBurst(lastBurst); } else { lastOccIdx++; occasion(lastOccIdx); }
        }
        t = t1;
        for (const ph of phones) if (ph.state === "connecting" && t >= ph.doneAt) { ph.state = "connected"; ph.connectedAt = t; }
        flash = flash.filter((f) => f.until > t);
        report();
      }

      function count(s) { return phones.filter((ph) => ph.state === s).length; }

      function report() {
        const b = beamNow(), conn = count("connected"), listening = count("listen");
        let s;
        if (b >= 0) s = `The base station is **sweeping**: now sending the SSB in **beam ${b + 1} of ${p.beams}**. Phones that are listening measure each beam.`;
        else if (lastOcc && t - lastOcc.at < 4) {
          s = `Random-access occasion ${lastOcc.j}: **${lastOcc.ok}** phone(s) got through.`;
          if (lastOcc.coll) s += ` **${lastOcc.coll}** picked the same code as someone else and **collided**; they wait a random time and try again louder.`;
          if (lastOcc.quiet) s += ` ${lastOcc.quiet} were too quiet to be heard and will ramp up their power.`;
        } else if (listening === phones.length) s = "The phones have just switched on. They wait for the next beam sweep (one every 20 ms).";
        else if (conn === phones.length) s = `All ${phones.length} phones are **connected**. Press "Switch all phones on again" or "Stadium" to repeat.`;
        else s = `Between events. ${conn} of ${phones.length} phones are connected; the others wait for the next random-access occasion (every ${RACH_PERIOD} ms).`;
        api.caption(s);
        const done = phones.filter((ph) => ph.state === "connected");
        const avgT = done.length ? done.reduce((a, ph) => a + ph.connectedAt - ph.onAt, 0) / done.length : NaN;
        api.stats([
          ["Connected", `${conn} of ${phones.length}`],
          ["Collisions so far", `${collisions} of ${tries} tries`],
          ["Average time from switch-on to connected", Number.isFinite(avgT) ? U.ms(avgT) : "\u2013"],
          ["Chance of a unique code (all trying at once)", U.pct(phy.uniquePreambleProb(phones.length, p.codes), 0)],
          ["Gave up (10 tries)", String(count("failed"))],
        ]);
      }

      function drawCell(g) {
        const th = api.theme, dirs = phy.beamDirections(p.beams), b = beamNow();
        D.text(g, "The cell (120\u00b0 sector)", 14, 22, { size: 12, weight: 700, color: th.text });
        // faint outlines of all beams + the active one filled
        dirs.forEach((d, i) => {
          const pts = [];
          for (let a = -62; a <= 62; a += 2) {
            const gdb = 10 * Math.log10(Math.max(phy.arrayGain(p.beams, a, d), 1e-6)), r = Math.max(0, (gdb + 12) / (10 * Math.log10(p.beams) + 12)) * 380;
            const ar = (a * Math.PI) / 180;
            pts.push([BS.x + r * Math.cos(ar), BS.y - r * Math.sin(ar) * 0.95]);
          }
          g.beginPath();
          g.moveTo(BS.x, BS.y);
          pts.forEach(([x, y]) => g.lineTo(x, y));
          g.closePath();
          const c = th.c[i % th.c.length];
          if (i === b) { g.fillStyle = D.alpha(c, 0.35); g.fill(); }
          g.strokeStyle = D.alpha(c, i === b ? 0.9 : 0.18);
          g.lineWidth = i === b ? 2 : 1;
          g.stroke();
        });
        D.tower(g, BS.x, BS.y + 18, 1.1, th.text);
        for (const f of flash) {
          const fr = (f.until - t) / 6;
          D.line(g, f.ph.x, f.ph.y, BS.x, BS.y - 20, D.alpha(f.ok ? th.good : f.coll ? th.bad : th.muted, 0.3 + 0.6 * fr), 2, [5, 4]);
        }
        for (const ph of phones) {
          const col = ph.state === "connected" ? th.good : ph.state === "failed" ? th.bad : ph.best >= 0 ? th.c[ph.best % th.c.length] : th.muted;
          D.phone(g, ph.x, ph.y, 0.8, col);
          const tag = ph.state === "listen" ? "\u2026" : ph.state === "connected" ? "\u2713" : ph.state === "connecting" ? "\u21c4"
            : ph.state === "failed" ? "\u2717" : ph.code && ph.state === "backoff" ? `try ${ph.attempt}` : `beam ${ph.best + 1}`;
          D.text(g, tag, ph.x, ph.y - 13, { size: 9, weight: 700, color: col, align: "center" });
          const fl = flash.find((f) => f.ph === ph);
          if (fl && ph.code) D.label(g, `#${ph.code}`, ph.x + 14, ph.y + 10, { size: 9, color: "#fff", bg: fl.ok ? th.good : fl.coll ? th.bad : th.muted });
        }
      }

      function drawTimeline(g) {
        const th = api.theme, x0 = 470, w = 316, y = 40, span = 40, sx = (ms) => x0 + ((ms - (t - span * 0.6)) / span) * w;
        D.text(g, "Timeline (ms)", x0, 22, { size: 12, weight: 700, color: th.text });
        g.fillStyle = D.alpha(th.muted, 0.1); g.fillRect(x0, y, w, 34);
        g.save(); g.beginPath(); g.rect(x0, y, w, 34); g.clip();
        for (let k = Math.floor((t - span) / SSB_PERIOD); k <= Math.ceil((t + span) / SSB_PERIOD); k++) {
          const a = sx(k * SSB_PERIOD), b = sx(k * SSB_PERIOD + sweepLen());
          g.fillStyle = D.alpha(th.c[0], 0.75); g.fillRect(a, y + 2, Math.max(b - a, 3), 14);
        }
        for (let j = Math.floor((t - span) / RACH_PERIOD); j <= Math.ceil((t + span) / RACH_PERIOD); j++) {
          const a = sx(j * RACH_PERIOD + RACH_OFFSET);
          g.fillStyle = D.alpha(th.c[1], 0.85); g.fillRect(a - 2, y + 18, 5, 14);
        }
        g.restore();
        D.line(g, sx(t), y - 4, sx(t), y + 38, th.text, 2);
        D.text(g, "blue = SSB beam sweep (every 20 ms)", x0, y + 48, { size: 9.5, color: th.c[0] });
        D.text(g, "orange = random-access occasion (every 10 ms)", x0, y + 60, { size: 9.5, color: th.c[1] });
      }

      function drawOccasion(g) {
        const th = api.theme, x0 = 470, y0 = 140;
        D.text(g, lastOcc ? `Last random-access occasion (#${lastOcc.j})` : "Last random-access occasion", x0, y0, { size: 12, weight: 700, color: th.text });
        if (!lastOcc) { D.text(g, "none yet", x0, y0 + 18, { size: 10.5, color: th.muted }); return; }
        const rows = Object.entries(lastOcc.rows).sort((a, b) => Number(a[0]) - Number(b[0])).slice(0, 9);
        rows.forEach(([code, r], i) => {
          const y = y0 + 12 + i * 19, c = r.status === "ok" ? th.good : r.status === "collision" ? th.bad : th.muted;
          D.rr(g, x0, y, 40, 16, 4); g.fillStyle = c; g.fill();
          D.text(g, `#${code}`, x0 + 20, y + 12, { size: 10, weight: 700, color: "#fff", align: "center" });
          D.text(g, `${r.phones.length} phone${r.phones.length > 1 ? "s" : ""} \u2192 ${r.status === "ok" ? "got in" : r.status === "collision" ? "collision!" : "not heard"}`,
            x0 + 48, y + 12, { size: 10.5, color: c });
        });
        if (Object.keys(lastOcc.rows).length > 9) D.text(g, "\u2026", x0, y0 + 12 + 9 * 19 + 10, { size: 11, color: th.muted });
      }

      function drawStates(g) {
        const th = api.theme, x0 = 470, y0 = 352, w = 316, n = Math.max(phones.length, 1);
        D.text(g, "Phones by state", x0, y0, { size: 12, weight: 700, color: th.text });
        const parts = [["listen", "listening", th.muted], ["synced", "beam found", th.c[0]], ["backoff", "trying again", th.warn],
          ["connecting", "handshake", th.c[4]], ["connected", "connected", th.good], ["failed", "gave up", th.bad]];
        let x = x0;
        for (const [s, , c] of parts) { const v = count(s) / n; g.fillStyle = c; g.fillRect(x, y0 + 10, w * v, 18); x += w * v; }
        parts.forEach(([s, lab, c], i) => {
          const xx = x0 + (i % 3) * 106, yy = y0 + 46 + Math.floor(i / 3) * 16;
          g.fillStyle = c; g.fillRect(xx, yy - 9, 9, 9);
          D.text(g, `${lab} ${count(s)}`, xx + 13, yy, { size: 10, color: th.text });
        });
      }

      powerOn();
      for (let i = 0; i < 12; i++) update(0.05);
      report();
      return {
        update,
        draw(g) { drawCell(g); drawTimeline(g); drawOccasion(g); drawStates(g); },
        onChange(key) { if (key === "n" || key === "beams") powerOn(`Phones switched on again (${p.n} phones, ${p.beams} beams)`); report(); },
        action(name) {
          if (name === "restart") powerOn("All phones switched on again");
          if (name === "stadium") { if (p.n !== 40) api.set("n", 40); else powerOn(); api.log("**Stadium:** 40 phones switch on at the same moment", "warn"); }
          report();
        },
        clock: () => `t = ${t.toFixed(1)} ms \u00b7 slow motion: 1 s shows ${MS_PER_S} ms`,
      };
    },
  });
})();
