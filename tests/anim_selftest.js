/* Smoke test for the browser animations, run with Node (no browser needed).
 *
 * Every registered animation is created with a fake canvas whose drawing
 * methods record their arguments. The test plays each animation, sweeps every
 * control to its extremes, presses every button, uses the pointer and steps it.
 * It fails on exceptions, on NaN/Infinity passed to any canvas call (a real
 * canvas silently ignores those, hiding bugs), on "NaN"/"undefined" in
 * captions or stats, and on frames that are too slow.
 *
 *   node tests/anim_selftest.js            -> exit code 0 when all is well
 */
"use strict";
const fs = require("fs");
const path = require("path");
const { performance } = require("perf_hooks");

const dir = path.join(__dirname, "..", "webapp", "static", "anim");
const Anim = require(path.join(dir, "core.js"));
const files = fs.readdirSync(dir).filter((f) => /^a\d\d_.*\.js$/.test(f)).sort();
for (const f of files) require(path.join(dir, f));

const BAD_TEXT = /NaN|undefined|Infinity|\[object/;
const problems = [];
let current = "";
const flag = (msg) => { if (problems.length < 200) problems.push(`${current}: ${msg}`); };

function makeCtx() {
  const target = {
    measureText: (s) => ({ width: String(s).length * 6 }),
    createImageData: (w, h) => ({ width: w, height: h, data: new Uint8ClampedArray(w * h * 4) }),
    getImageData: (x, y, w, h) => ({ width: w, height: h, data: new Uint8ClampedArray(w * h * 4) }),
    createLinearGradient: () => ({ addColorStop() {} }),
    createRadialGradient: () => ({ addColorStop() {} }),
    drawImage: (img, ...nums) => {
      if (!img || typeof img !== "object") flag("drawImage without an image");
      nums.forEach((n) => { if (!Number.isFinite(n)) flag(`drawImage got ${n}`); });
    },
    putImageData: (img) => {
      for (let i = 0; i < img.data.length; i += 997) if (Number.isNaN(img.data[i])) flag("image data contains NaN");
    },
    setLineDash: (a) => { if (!Array.isArray(a) || a.some((v) => !Number.isFinite(v))) flag(`setLineDash(${a})`); },
  };
  return new Proxy(target, {
    get(t, prop) {
      if (prop in t) return t[prop];
      return (...args) => {
        for (const a of args) {
          if (typeof a === "number" && !Number.isFinite(a)) flag(`${String(prop)}(${args.join(", ")}) got ${a}`);
          if (typeof a === "string" && BAD_TEXT.test(a)) flag(`${String(prop)}("${a}")`);
        }
      };
    },
    set(t, prop, value) {
      if (typeof value === "number" && !Number.isFinite(value)) flag(`${String(prop)} = ${value}`);
      if (typeof value === "string" && BAD_TEXT.test(value)) flag(`${String(prop)} = "${value}"`);
      t[prop] = value;
      return true;
    },
  });
}

function makeApi(def) {
  const W = def.width || 800, H = def.height || 450;
  const api = {
    p: Anim.defaults(def), W, H, theme: Anim.defaultTheme,
    rng: Anim.rng, phy: Anim.phy, draw: Anim.draw, U: Anim.U,
    captions: 0, logs: 0,
    caption(text) {
      api.captions++;
      if (typeof text !== "string" || !text.trim()) flag("empty caption");
      else if (BAD_TEXT.test(text)) flag(`caption: ${text.slice(0, 160)}`);
    },
    stats(list) {
      for (const [k, v] of list) if (BAD_TEXT.test(`${k} ${v}`)) flag(`stat "${k}" = "${v}"`);
    },
    log(text) { api.logs++; if (BAD_TEXT.test(text)) flag(`log: ${text}`); },
    set(key, v) { api.p[key] = v; if (inst && inst.onChange) inst.onChange(key, v); },
    makeCanvas(w, h) { const ctx = makeCtx(); return { width: w, height: h, getContext: () => ctx }; },
  };
  let inst = null;
  api._bind = (i) => { inst = i; };
  return api;
}

const report = [];
for (const [id, def] of Object.entries(Anim.registry)) {
  current = id;
  let frames = 0, ms = 0, worst = 0;
  const ctx = makeCtx();
  try {
    const api = makeApi(def);
    let inst = def.create(api);
    api._bind(inst);
    const frame = (dt) => {
      const t0 = performance.now();
      inst.update(dt);
      inst.draw(ctx);
      const d = performance.now() - t0;
      ms += d; frames++; worst = Math.max(worst, d);
    };
    const play = (n, dt) => { for (let i = 0; i < n; i++) frame(dt); };
    if (typeof inst.update !== "function" || typeof inst.draw !== "function") flag("missing update/draw");
    inst.draw(ctx);
    play(600, 1 / 60);            // 10 s at 1x
    play(120, 0.05 * 16);         // long frames at high speed
    for (const c of def.controls || []) {
      if (c.type === "button") { inst.action && inst.action(c.action); play(30, 1 / 30); continue; }
      const values = c.type === "range" ? [c.min, c.max, c.value]
        : c.type === "select" ? c.options.map((o) => o[0]).concat([c.value])
        : [!c.value, c.value];
      for (const v of values) {
        api.p[c.key] = v;
        if (inst.onChange) inst.onChange(c.key, v);
        play(90, 1 / 30);
      }
    }
    // everything at once at the extremes
    for (const pick of ["min", "max"]) {
      for (const c of def.controls || []) {
        if (c.type === "range") api.p[c.key] = c[pick];
        if (c.type === "select") api.p[c.key] = c.options[pick === "min" ? 0 : c.options.length - 1][0];
        if (c.type === "check") api.p[c.key] = pick === "max";
        if (c.key && inst.onChange) inst.onChange(c.key, api.p[c.key]);
      }
      play(150, 1 / 20);
    }
    if (inst.pointerDown) {
      for (const [x, y] of [[10, 10], [200, 200], [400, 225], [700, 300], [790, 440], [-5, 500]]) {
        const grabbed = inst.pointerDown(x, y);
        if (grabbed && inst.pointerMove) { inst.pointerMove(x + 40, y - 30); inst.pointerMove(-100, 900); }
        if (inst.pointerUp) inst.pointerUp();
        if (inst.cursor) inst.cursor(x, y);
        frame(1 / 60);
      }
    }
    if (inst.step) for (let i = 0; i < 25; i++) { inst.step(); inst.draw(ctx); }
    if (inst.clock && BAD_TEXT.test(String(inst.clock()))) flag(`clock: ${inst.clock()}`);
    if (api.captions === 0) flag("never set a caption");
    // A fresh instance must also start cleanly from the defaults again.
    const api2 = makeApi(def);
    inst = def.create(api2);
    api2._bind(inst);
    play(60, 1 / 60);
    const mean = ms / frames;
    report.push(`${id.padEnd(22)} ok  ${String(frames).padStart(5)} frames  mean ${mean.toFixed(2)} ms  worst ${worst.toFixed(1)} ms`);
    if (mean > 12) flag(`average frame took ${mean.toFixed(1)} ms (too slow)`);
  } catch (err) {
    flag(`threw ${err && err.stack ? err.stack.split("\n").slice(0, 3).join(" | ") : err}`);
  }
}

console.log(report.join("\n"));
console.log(`${Object.keys(Anim.registry).length} animations checked from ${files.length} files`);
if (problems.length) {
  console.log(`\n${problems.length} problem(s):\n` + problems.join("\n"));
  process.exit(1);
}
console.log("no problems found");
