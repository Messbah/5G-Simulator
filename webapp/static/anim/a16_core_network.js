/* Lesson 16 - the 5G core: message flows between network functions, and the data path. */
(function () {
  "use strict";
  const { draw: D, U, phy } = Anim;

  const NODES = ["UE", "gNB", "AMF", "AUSF", "UDM", "SMF", "PCF", "UPF"];
  const LABEL = { UE: "Phone", gNB: "Base station", AMF: "AMF", AUSF: "AUSF", UDM: "UDM", SMF: "SMF", PCF: "PCF", UPF: "UPF" };
  const JOB = { UE: "you", gNB: "radio", AMF: "front desk", AUSF: "checks SIM", UDM: "subscriber data", SMF: "sessions", PCF: "rules (QoS)", UPF: "data router" };
  const PROC = {
    registration: { title: "Registration: \u201clet me in\u201d", steps: [
      ["UE", "gNB", "Registration request"], ["gNB", "AMF", "Registration request"], ["AMF", "AUSF", "Authenticate this phone"],
      ["AUSF", "UDM", "Get the keys"], ["UDM", "AUSF", "Keys"], ["AUSF", "AMF", "Challenge"], ["AMF", "gNB", "Challenge"],
      ["gNB", "UE", "Challenge"], ["UE", "gNB", "Answer"], ["gNB", "AMF", "Answer"], ["AMF", "AUSF", "Check the answer"],
      ["AUSF", "AMF", "OK, genuine"], ["AMF", "UDM", "Get the subscription"], ["UDM", "AMF", "Subscription"],
      ["AMF", "gNB", "Registration accept"], ["gNB", "UE", "Registration accept"]] },
    pdu_session: { title: "Data session: \u201cconnect me to the internet\u201d", steps: [
      ["UE", "gNB", "Session request"], ["gNB", "AMF", "Session request"], ["AMF", "SMF", "Create a session"],
      ["SMF", "PCF", "Which rules?"], ["PCF", "SMF", "Rules (QoS)"], ["SMF", "UPF", "Set up the data path"],
      ["UPF", "SMF", "Path ready"], ["SMF", "AMF", "Session ready"], ["AMF", "gNB", "Set up radio for the session"],
      ["gNB", "UE", "Session accept"]] },
    service_request: { title: "Waking up: \u201cI have data again\u201d", steps: [
      ["UE", "gNB", "I have data again"], ["gNB", "AMF", "Service request"], ["AMF", "SMF", "Wake the session"],
      ["SMF", "UPF", "Resume the data path"], ["UPF", "SMF", "OK"], ["SMF", "AMF", "OK"],
      ["AMF", "gNB", "Restore the radio"], ["gNB", "UE", "Service accept"]] },
  };
  const COL_X = (i) => 46 + i * 101;
  const TOP = 50, ROW = 17.5;
  const REAL_PER_MSG = 0.9;    // seconds each message takes on screen at 1x

  Anim.register("16_core_network", {
    title: "Inside the core network",
    intro: "Each column is one part of the network. Watch the **messages** (arrows) needed before your phone can use " +
      "the internet. Messages between the base station and the core cross the fibre (dashed), so their time depends on " +
      "how far away the core is. At the end, the **data** takes a shorter path: phone \u2192 base station \u2192 UPF.",
    width: 800,
    height: 450,
    speeds: [0.5, 1, 2, 4, 8],
    controls: [
      { key: "proc", type: "select", label: "Procedure", value: "registration", options: [
        ["registration", "Registration (switch-on)"], ["pdu_session", "Data session setup"], ["service_request", "Waking up from idle"]] },
      { key: "coreKm", type: "range", label: "Distance to the core data centre", min: 0, max: 1500, step: 50, value: 300, unit: "km" },
      { key: "upf", type: "select", label: "Where your data goes (UPF + server)", value: 600, options: [
        [5, "Edge, next to the base station (5 km)"], [100, "Regional data centre (100 km)"], [600, "National data centre (600 km)"], [1500, "Another country (1500 km)"]] },
      { key: "radio", type: "range", label: "One radio message", min: 0.5, max: 10, step: 0.5, value: 2, unit: "ms" },
      { type: "button", label: "Run the whole switch-on", action: "all" },
    ],

    create(api) {
      const p = api.p;
      let queue = [], idx = 0, f = 0, clockMs = 0, done = false, chain = false, pings = [], pingT = 0;

      function start(name, keepChain) {
        queue = PROC[name].steps.map(([a, b, m]) => ({ a, b, m, ms: phy.coreHopMs(a, b, p.coreKm, p.radio, 1) }));
        idx = 0; f = 0; clockMs = 0; done = false; pings = []; pingT = 0;
        if (!keepChain) chain = false;
        api.log(`Start: **${PROC[name].title}** (${queue.length} messages)`);
      }

      function update(dt) {
        if (!done) {
          f += dt / REAL_PER_MSG;
          while (f >= 1 && !done) {
            f -= 1;
            clockMs += queue[idx].ms;
            idx++;
            if (idx >= queue.length) {
              done = true;
              api.log(`${PROC[p.proc].title.split(":")[0]} finished after **${clockMs.toFixed(1)} ms**`, "good");
              if (chain && p.proc !== "pdu_session") { chain = false; api.set("proc", "pdu_session"); chain = false; }
            }
          }
        } else {
          pingT += dt;
          if (pingT > 0.9) { pingT = 0; pings.push(0); }
          pings = pings.map((x) => x + dt * 0.6).filter((x) => x < 1);
        }
        report();
      }

      const total = () => queue.reduce((s, q) => s + q.ms, 0);

      function report() {
        let s;
        if (!done) {
          const q = queue[idx];
          const kind = q.a === "UE" || q.b === "UE" ? "over the radio" : q.a === "gNB" || q.b === "gNB" ? `over ${p.coreKm} km of fibre` : "inside the core data centre";
          s = `Message ${idx + 1} of ${queue.length}: **${LABEL[q.a]} \u2192 ${LABEL[q.b]}**: \u201c${q.m}\u201d. It travels ${kind} and takes **${q.ms.toFixed(1)} ms**.`;
          if (q.b === "AUSF" || q.a === "AUSF") s += " The AUSF makes sure your SIM is real before anything else happens.";
          if (q.b === "PCF") s += " The PCF decides your quality of service (for example the 5QI of a video call).";
          if (q.b === "UPF" && q.a === "SMF") s += " The UPF will carry your actual data from now on.";
        } else {
          const rtt = phy.userPlaneRttMs(p.upf);
          s = `Done in **${total().toFixed(1)} ms**. Now the **data** flows on the short path phone \u2192 base station \u2192 UPF \u2192 server, ` +
            `with no AMF or other functions in the way. One round trip takes **${rtt.toFixed(1)} ms** with the server ${p.upf} km away.`;
          if (p.upf > 5) s += ` At the edge it would be ${phy.userPlaneRttMs(5).toFixed(1)} ms.`;
        }
        api.caption(s);
        const radio = queue.filter((q) => q.a === "UE" || q.b === "UE").length;
        const fibre = queue.filter((q) => (q.a === "gNB" || q.b === "gNB") && q.a !== "UE" && q.b !== "UE").length;
        api.stats([
          ["Messages", `${Math.min(idx, queue.length)} of ${queue.length}`],
          ["Time so far", `${clockMs.toFixed(1)} ms of ${total().toFixed(1)} ms`],
          ["Radio / fibre / inside the core", `${radio} / ${fibre} / ${queue.length - radio - fibre} messages`],
          ["Data round trip (ping)", `${phy.userPlaneRttMs(p.upf).toFixed(1)} ms`],
          ["Same ping with an edge UPF", `${phy.userPlaneRttMs(5).toFixed(1)} ms`],
        ]);
      }

      function drawColumns(g) {
        const th = api.theme;
        // radio access vs core shading
        g.fillStyle = D.alpha(th.c[0], 0.07); g.fillRect(COL_X(0) - 44, 4, COL_X(1) - COL_X(0) + 88, 300);
        g.fillStyle = D.alpha(th.c[4], 0.07); g.fillRect(COL_X(2) - 46, 4, COL_X(7) - COL_X(2) + 92, 300);
        D.text(g, "radio network", (COL_X(0) + COL_X(1)) / 2, 14, { size: 10, weight: 700, color: th.c[0], align: "center" });
        D.text(g, `core network (${p.coreKm} km away)`, (COL_X(2) + COL_X(7)) / 2, 14, { size: 10, weight: 700, color: th.c[4], align: "center" });
        NODES.forEach((n, i) => {
          const x = COL_X(i), active = !done && queue[idx] && (queue[idx].a === n || queue[idx].b === n);
          D.rr(g, x - 42, 20, 84, 26, 6);
          g.fillStyle = active ? th.accent : th.code; g.fill();
          g.strokeStyle = th.border; g.lineWidth = 1; g.stroke();
          D.text(g, LABEL[n], x, 32, { size: 10.5, weight: 700, color: active ? "#fff" : th.text, align: "center" });
          D.text(g, JOB[n], x, 42, { size: 8.5, color: active ? "#fff" : th.muted, align: "center" });
          D.line(g, x, TOP, x, 300, D.alpha(th.muted, 0.35), 1, [3, 3]);
        });
      }

      function drawMessages(g) {
        const th = api.theme;
        const first = Math.max(0, idx - 13);
        for (let i = first; i <= Math.min(idx, queue.length - 1); i++) {
          const q = queue[i], xa = COL_X(NODES.indexOf(q.a)), xb = COL_X(NODES.indexOf(q.b));
          const y = TOP + 8 + (i - first) * ROW, cur = i === idx && !done;
          const fibre = (q.a === "gNB" || q.b === "gNB") && q.a !== "UE" && q.b !== "UE";
          const xe = cur ? U.lerp(xa, xb, U.clamp(f, 0, 1)) : xb;
          const c = q.a === "UE" || q.b === "UE" ? th.c[0] : fibre ? th.c[1] : th.c[4];
          if (fibre) D.line(g, xa, y, xe, y, c, cur ? 2.5 : 1.5, [6, 3]);
          else D.line(g, xa, y, xe, y, c, cur ? 2.5 : 1.5);
          if (!cur || f > 0.9) D.arrow(g, xb - Math.sign(xb - xa) * 10, y, xb, y, c, cur ? 2.5 : 1.5, 7);
          const mid = (xa + xb) / 2;
          D.label(g, `${i + 1}. ${q.m}`, mid, y - 0.5, { size: 9, color: cur ? "#fff" : th.text, bg: cur ? c : D.alpha(th.bg, 0.92) });
        }
      }

      function drawBottom(g) {
        const th = api.theme, y0 = 318;
        // time bar
        D.text(g, `${PROC[p.proc].title}: time spent`, 14, y0, { size: 12, weight: 700, color: th.text });
        const w = 772, tot = Math.max(total(), 1e-9);
        let x = 14;
        queue.forEach((q, i) => {
          const ww = (q.ms / tot) * w, kind = q.a === "UE" || q.b === "UE" ? 0 : (q.a === "gNB" || q.b === "gNB") ? 1 : 4;
          g.fillStyle = D.alpha(th.c[kind], i < idx ? 0.85 : 0.2);
          g.fillRect(x, y0 + 8, Math.max(ww - 1, 0.5), 16);
          x += ww;
        });
        D.text(g, `${clockMs.toFixed(1)} / ${tot.toFixed(1)} ms`, 786, y0, { size: 11, weight: 700, color: th.text, align: "right" });
        D.text(g, "blue = radio   orange = fibre to the core   purple = inside the core", 14, y0 + 38, { size: 10, color: th.muted });
        // data path
        const y1 = 380;
        D.text(g, "The data path (user plane), after setup", 14, y1, { size: 12, weight: 700, color: th.text });
        const pts = [[40, "Phone"], [200, "Base station"], [520, `UPF ${p.upf} km`], [720, "Server"]];
        D.line(g, 40, y1 + 34, 720, y1 + 34, done ? th.good : D.alpha(th.muted, 0.4), 4);
        pts.forEach(([px, lab]) => {
          D.circle(g, px, y1 + 34, 8, done ? th.good : th.muted);
          D.text(g, lab, px, y1 + 58, { size: 10, weight: 700, color: th.text, align: "center" });
        });
        D.text(g, "radio", 120, y1 + 26, { size: 9.5, color: th.muted, align: "center" });
        D.text(g, `fibre ${p.upf} km`, 360, y1 + 26, { size: 9.5, color: th.muted, align: "center" });
        if (done) for (const s of pings) {
          const tt = s < 0.5 ? s * 2 : 2 - s * 2;
          D.circle(g, U.lerp(40, 720, tt), y1 + 34, 5, th.accent);
        }
        D.text(g, done ? `ping ${phy.userPlaneRttMs(p.upf).toFixed(1)} ms` : "not set up yet", 786, y1, { size: 11, weight: 700, color: done ? th.good : th.muted, align: "right" });
      }

      start(p.proc);
      for (let i = 0; i < 45; i++) update(0.1);   // start a few messages in so the first frame shows a flow
      report();
      return {
        update,
        step() { if (!done) { f = 1; update(0); } },
        draw(g) { drawColumns(g); drawMessages(g); drawBottom(g); },
        onChange(key) { if (key !== "upf") start(p.proc, chain); report(); },
        action(name) {
          if (name === "all") {
            chain = true;
            if (p.proc !== "registration") api.set("proc", "registration"); else start("registration", true);
          }
          report();
        },
        clock: () => `${clockMs.toFixed(1)} ms of network time \u00b7 slowed down so you can read each message`,
      };
    },
  });
})();
