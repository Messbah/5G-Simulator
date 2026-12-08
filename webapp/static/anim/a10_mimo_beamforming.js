/* Lesson 10 - beamforming and MIMO: a live wave field from an antenna array. */
(function () {
  "use strict";
  const { draw: D, U } = Anim;

  const LAM = 20;                 // px per wavelength
  const CELL = 4;                 // px per field sample
  const GW = 150, GH = 113;       // field samples (600 x 452 px)
  const AX = 36, AY = 225;        // array centre (px)
  const PANEL = 612;

  // tiny complex helpers on [re, im] pairs
  const cmul = (a, b) => [a[0] * b[0] - a[1] * b[1], a[0] * b[1] + a[1] * b[0]];
  const conj = (a) => [a[0], -a[1]];

  Anim.register("10_mimo_beamforming", {
    title: "Steering energy with many antennas",
    intro: "Each antenna on the left sends the same signal with its own **delay (phase)**, shown by the little dials. " +
      "The waves add up where they are in step and cancel where they are not, so the energy forms a **beam** " +
      "towards the user. **Drag the users** to move them.",
    width: 800,
    height: 450,
    draggable: true,
    log: false,
    controls: [
      { key: "n", type: "range", label: "Antennas", min: 1, max: 32, step: 1, value: 8 },
      { key: "d", type: "select", label: "Antenna spacing", value: 0.5, options: [
        [0.5, "\u00bd wavelength (normal)"], [1, "1 wavelength"], [2, "2 wavelengths"]] },
      { key: "users", type: "select", label: "Users", value: 1, options: [[1, "One user"], [2, "Two users at the same time"]] },
      { key: "pre", type: "select", label: "Beam design (two users)", value: "mrt", options: [
        ["mrt", "Point a beam at each user"], ["zf", "Zero forcing: also aim a null at the other user"]] },
      { key: "view", type: "select", label: "Show", value: "waves", options: [
        ["waves", "Waves (moving wave fronts)"], ["energy", "Energy (average power)"]] },
      { key: "move", type: "check", label: "Users move", value: true },
    ],

    create(api) {
      const p = api.p;
      const img = api.makeCanvas(GW, GH);
      const ig = img.getContext("2d");
      const imageData = ig.createImageData(GW, GH);
      let basis = [], elemY = [], fields = [], weights = [], scale = 1, phase = 0, t = 0;
      let drag = -1, zfFallback = false, gains = [], sirs = [];
      const users = [{ x: 450, y: 140, a0: 0.33 }, { x: 450, y: 320, a0: -0.33 }];

      function buildBasis() {
        const n = p.n;
        elemY = Array.from({ length: n }, (_, k) => AY + (k - (n - 1) / 2) * p.d * LAM);
        basis = elemY.map((ey) => {
          const re = new Float32Array(GW * GH), im = new Float32Array(GW * GH);
          for (let j = 0; j < GH; j++) {
            for (let i = 0; i < GW; i++) {
              const r = Math.hypot((i + 0.5) * CELL - AX, (j + 0.5) * CELL - ey) / LAM;
              const a = 1 / Math.sqrt(r + 0.5), ph = -2 * Math.PI * r;
              re[j * GW + i] = a * Math.cos(ph);
              im[j * GW + i] = a * Math.sin(ph);
            }
          }
          return { re, im };
        });
      }

      /** Channel from each antenna to a point (same propagation model as the field). */
      const channel = (x, y) => elemY.map((ey) => {
        const r = Math.hypot(x - AX, y - ey) / LAM, a = 1 / Math.sqrt(r + 0.5);
        return [a * Math.cos(-2 * Math.PI * r), a * Math.sin(-2 * Math.PI * r)];
      });
      const norm = (v) => Math.sqrt(v.reduce((s, c) => s + c[0] * c[0] + c[1] * c[1], 0));
      const dot = (h, w) => h.reduce((s, c, k) => { const m = cmul(c, w[k]); return [s[0] + m[0], s[1] + m[1]]; }, [0, 0]);

      function computeWeights() {
        const U2 = p.users;
        const H = users.slice(0, U2).map((u) => channel(u.x, u.y));
        zfFallback = false;
        if (U2 === 2 && p.pre === "zf") {
          const g = (a, b) => H[a].reduce((s, c, k) => { const m = cmul(c, conj(H[b][k])); return [s[0] + m[0], s[1] + m[1]]; }, [0, 0]);
          const G = [[g(0, 0), g(0, 1)], [g(1, 0), g(1, 1)]];
          const det = [G[0][0][0] * G[1][1][0] - G[0][0][1] * G[1][1][1] - (G[0][1][0] * G[1][0][0] - G[0][1][1] * G[1][0][1]),
                       G[0][0][0] * G[1][1][1] + G[0][0][1] * G[1][1][0] - (G[0][1][0] * G[1][0][1] + G[0][1][1] * G[1][0][0])];
          const dm = det[0] * det[0] + det[1] * det[1];
          const scaleG = Math.abs(G[0][0][0] * G[1][1][0]);
          if (p.n >= 2 && dm > 1e-6 * scaleG * scaleG) {
            const inv = (a) => [a[0] * det[0] / dm + a[1] * det[1] / dm, a[1] * det[0] / dm - a[0] * det[1] / dm]; // a / det
            const Gi = [[inv(G[1][1]), inv([-G[0][1][0], -G[0][1][1]])], [inv([-G[1][0][0], -G[1][0][1]]), inv(G[0][0])]];
            weights = [0, 1].map((u) => {
              const w = H[0].map((_, k) => {
                const a = cmul(conj(H[0][k]), Gi[0][u]), b = cmul(conj(H[1][k]), Gi[1][u]);
                return [a[0] + b[0], a[1] + b[1]];
              });
              const nn = norm(w);
              return w.map((c) => [c[0] / nn, c[1] / nn]);
            });
          } else zfFallback = true;
        }
        if (!(U2 === 2 && p.pre === "zf") || zfFallback) {
          weights = H.map((h) => { const nn = norm(h); return h.map((c) => [c[0] / nn, -c[1] / nn]); });
        }
        // what each user receives
        gains = []; sirs = [];
        users.slice(0, U2).forEach((u, v) => {
          const own = dot(H[v], weights[v]), ownP = own[0] ** 2 + own[1] ** 2;
          const rc = Math.hypot(u.x - AX, u.y - AY) / LAM, ref = 1 / (rc + 0.5);
          gains.push(10 * Math.log10(ownP / ref));
          if (U2 === 2) {
            const x = dot(H[v], weights[1 - v]), xP = x[0] ** 2 + x[1] ** 2;
            sirs.push(10 * Math.log10(ownP / Math.max(xP, ownP * 1e-6)));
          }
        });
      }

      function computeFields() {
        computeWeights();
        fields = weights.map((w) => {
          const re = new Float32Array(GW * GH), im = new Float32Array(GW * GH);
          w.forEach((c, k) => {
            const b = basis[k];
            for (let i = 0; i < re.length; i++) {
              re[i] += c[0] * b.re[i] - c[1] * b.im[i];
              im[i] += c[0] * b.im[i] + c[1] * b.re[i];
            }
          });
          return { re, im };
        });
        const sample = [];
        for (let i = 0; i < GW * GH; i += 7) {
          let re = 0, im = 0;
          for (const f of fields) { re += f.re[i]; im += f.im[i]; }
          if ((i % GW) * CELL > AX + 40) sample.push(Math.hypot(re, im));
        }
        sample.sort((a, b) => a - b);
        scale = Math.max(sample[Math.floor(sample.length * 0.97)] || 1, 1e-9);
      }

      function bgRgb() {
        const m = /^#([0-9a-f]{6})$/i.exec(api.theme.bg);
        const n = m ? parseInt(m[1], 16) : 0xffffff;
        return [n >> 16, (n >> 8) & 255, n & 255];
      }
      function hexRgb(hex) { const n = parseInt(hex.slice(1), 16); return [n >> 16, (n >> 8) & 255, n & 255]; }

      function paint() {
        const d = imageData.data, bg = bgRgb();
        const pos = [215, 48, 39], neg = [33, 102, 172];
        const cols = users.map((_, i) => hexRgb(api.theme.c[i === 0 ? 0 : 1]));
        const c = Math.cos(phase), s = Math.sin(phase);
        for (let i = 0; i < GW * GH; i++) {
          let r = bg[0], g = bg[1], b = bg[2];
          if (p.view === "waves") {
            let re = 0, im = 0;
            for (const f of fields) { re += f.re[i]; im += f.im[i]; }
            const v = U.clamp((re * c - im * s) / scale, -1, 1), tgt = v > 0 ? pos : neg, a = Math.abs(v);
            r += (tgt[0] - r) * a; g += (tgt[1] - g) * a; b += (tgt[2] - b) * a;
          } else {
            fields.forEach((f, u) => {
              const pw = (f.re[i] ** 2 + f.im[i] ** 2) / (scale * scale);
              const a = U.clamp((10 * Math.log10(Math.max(pw, 1e-9)) + 24) / 24, 0, 1);
              r += (cols[u][0] - bg[0]) * a; g += (cols[u][1] - bg[1]) * a; b += (cols[u][2] - bg[2]) * a;
            });
          }
          d[i * 4] = U.clamp(r, 0, 255); d[i * 4 + 1] = U.clamp(g, 0, 255); d[i * 4 + 2] = U.clamp(b, 0, 255); d[i * 4 + 3] = 255;
        }
        ig.putImageData(imageData, 0, 0);
      }

      function update(dt) {
        t += dt;
        phase -= dt * 2 * Math.PI * 1.1;
        if (p.move) {
          users.forEach((u, i) => {
            if (i === drag) return;
            const a = u.a0 + 0.36 * Math.sin(0.22 * t + i * 2.2);
            u.x = AX + 420 * Math.cos(a);
            u.y = AY - 420 * Math.sin(a);
          });
          computeFields();
        }
        report();
      }

      function report() {
        const n = p.n;
        let s;
        if (n === 1) s = "One antenna sends the same power in **every direction**: only a small part of it reaches the user. Add antennas to form a beam.";
        else {
          s = `The ${n} antennas send copies with carefully chosen delays. Towards the user they arrive **in step** and add up: ` +
            `**${U.signed(gains[0], 1)} dB** (${Math.pow(10, gains[0] / 10).toFixed(1)}\u00d7 the power) compared with a single antenna. ` +
            `Elsewhere they cancel. The beam is about **${(50.8 / (n * p.d)).toFixed(1)}\u00b0** wide straight ahead.`;
          if (p.d > 0.5) s += ` With ${p.d} wavelength spacing, extra copies of the beam (**grating lobes**) point in wrong directions and waste energy.`;
        }
        if (p.users === 2) {
          if (p.pre === "zf" && zfFallback) s += " Zero forcing needs at least as many antennas as users (and users at different angles), so plain beams are used.";
          else if (p.pre === "zf") s += ` **Zero forcing** shapes each beam so it has a **null** on the other user: interference is ${U.num(sirs[0], 0)} dB below the wanted signal.`;
          else s += ` Two beams share the air. With plain steering each user also hears part of the other user's beam: wanted signal only ${U.num(sirs[0], 1)} dB above the interference. Try zero forcing.`;
        }
        api.caption(s);
        const st = [["Beam gain at user 1", `${U.signed(gains[0], 1)} dB`]];
        if (p.users === 2) {
          st.push(["Beam gain at user 2", `${U.signed(gains[1], 1)} dB`]);
          st.push(["Signal vs interference, user 1 / 2", `${U.num(sirs[0], 1)} / ${U.num(sirs[1], 1)} dB`]);
        }
        st.push(["Beam width (straight ahead)", n > 1 ? `${(50.8 / (n * p.d)).toFixed(1)}\u00b0` : "no beam (all directions)"]);
        st.push(["Array size", `${((n - 1) * p.d).toFixed(1)} wavelengths`]);
        api.stats(st);
      }

      function drawPattern(g) {
        const th = api.theme, cx = PANEL + 16, cy = 140, R = 112;
        D.text(g, "Beam pattern", PANEL, 20, { size: 12, weight: 700, color: th.text });
        D.text(g, "(seen from far away)", PANEL, 33, { size: 10, color: th.muted });
        for (const db of [0, -10, -20]) {
          const r = ((db + 30) / 30) * R;
          g.beginPath(); g.arc(cx, cy, r, -Math.PI / 2, Math.PI / 2); g.strokeStyle = D.alpha(th.muted, 0.35); g.lineWidth = 1; g.stroke();
          D.text(g, `${U.num(db, 0)} dB`, cx + 2, cy - r - 2, { size: 9, color: th.muted });
        }
        D.line(g, cx, cy - R, cx, cy + R, D.alpha(th.muted, 0.4), 1);
        const yl = elemY.map((y) => (y - AY) / LAM);
        weights.forEach((w, u) => {
          const pts = [];
          let mx = 1e-12;
          for (let i = 0; i <= 180; i++) {
            const th0 = ((i - 90) * Math.PI) / 180;
            let re = 0, im = 0;
            w.forEach((c, k) => {
              const ph = -2 * Math.PI * yl[k] * Math.sin(th0);
              re += c[0] * Math.cos(ph) - c[1] * Math.sin(ph);
              im += c[0] * Math.sin(ph) + c[1] * Math.cos(ph);
            });
            const pw = re * re + im * im;
            mx = Math.max(mx, pw);
            pts.push([th0, pw]);
          }
          g.beginPath();
          pts.forEach(([a, pw], i) => {
            const r = (U.clamp(10 * Math.log10(pw / mx), -30, 0) + 30) / 30 * R;
            const x = cx + r * Math.cos(a), y = cy - r * Math.sin(a);
            if (i) g.lineTo(x, y); else g.moveTo(x, y);
          });
          g.strokeStyle = th.c[u]; g.lineWidth = 2; g.stroke();
        });
        users.slice(0, p.users).forEach((u, i) => {
          const a = Math.atan2(AY - u.y, u.x - AX);
          D.circle(g, cx + (R + 8) * Math.cos(a), cy - (R + 8) * Math.sin(a), 4, th.c[i]);
        });
        D.text(g, "dots = user directions", PANEL, 272, { size: 10, color: th.muted });
      }

      function drawBars(g) {
        const th = api.theme;
        let y = 300;
        D.text(g, "Power at each user", PANEL, y, { size: 12, weight: 700, color: th.text });
        D.text(g, "compared with one antenna", PANEL, y + 13, { size: 10, color: th.muted });
        y += 10;
        users.slice(0, p.users).forEach((u, i) => {
          y += 22;
          D.text(g, `user ${i + 1}`, PANEL, y + 9, { size: 10.5, weight: 700, color: th.c[i] });
          g.fillStyle = D.alpha(th.c[i], 0.85);
          g.fillRect(PANEL + 48, y, U.clamp(gains[i] + 10, 0, 30) / 30 * 120, 11);
          D.text(g, `${U.signed(gains[i], 1)} dB`, PANEL + 175, y + 9, { size: 10, color: th.text, align: "right" });
          if (p.users === 2) {
            y += 16;
            D.text(g, `interference ${U.num(-sirs[i], 0)} dB below`, PANEL + 48, y + 8, { size: 10, color: sirs[i] > 15 ? th.good : th.bad });
          }
        });
      }

      function drawField(g) {
        const th = api.theme;
        paint();
        g.imageSmoothingEnabled = true;
        g.drawImage(img, 0, 0, GW * CELL, GH * CELL);
        g.fillStyle = D.alpha(th.bg, 0.9);
        g.fillRect(0, 0, 26, 450);
        // antennas and phase dials (dials show user 1's beam)
        const w0 = weights[0] || [];
        elemY.forEach((y, k) => {
          if (y < -10 || y > 460) return;
          g.fillStyle = th.text;
          g.fillRect(AX - 3, y - 3, 6, 6);
          if (p.n <= 16 && w0[k]) {
            const a = Math.atan2(w0[k][1], w0[k][0]);
            D.circle(g, 13, y, 4.5, th.bg, th.muted, 1);
            D.line(g, 13, y, 13 + 4.5 * Math.cos(a), y - 4.5 * Math.sin(a), th.accent, 1.5);
          }
        });
        users.slice(0, p.users).forEach((u, i) => {
          D.circle(g, u.x, u.y, 15, D.alpha(th.bg, 0.85), th.c[i], 2.5);
          D.phone(g, u.x, u.y, 0.8, th.c[i]);
          D.label(g, `user ${i + 1}: ${U.signed(gains[i], 0)} dB`, u.x, u.y + 25, { size: 10, color: th.c[i], bg: th.bg });
        });
        D.label(g, p.view === "waves" ? "red/blue = wave crests and troughs" : "brightness = average power",
          300, 438, { size: 10, color: th.muted, bg: th.bg });
        D.line(g, 600, 0, 600, 450, th.border, 1);
      }

      buildBasis();
      computeFields();
      report();
      return {
        update,
        draw(g) { drawField(g); drawPattern(g); drawBars(g); },
        onChange(key) { if (key === "n" || key === "d") buildBasis(); computeFields(); report(); },
        pointerDown(x, y) {
          drag = users.slice(0, p.users).findIndex((u) => Math.hypot(u.x - x, u.y - y) < 24);
          if (drag < 0) return false;
          if (p.move) api.set("move", false);
          return true;
        },
        pointerMove(x, y) {
          if (drag < 0) return;
          users[drag].x = U.clamp(x, AX + 60, 590);
          users[drag].y = U.clamp(y, 12, 440);
          computeFields();
          report();
        },
        pointerUp() { drag = -1; },
        cursor: (x, y) => (users.slice(0, p.users).some((u) => Math.hypot(u.x - x, u.y - y) < 24) ? "grab" : ""),
      };
    },
  });
})();
