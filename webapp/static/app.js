"use strict";

// ---------------------------------------------------------------- helpers
const $ = (sel) => document.querySelector(sel);

/** Flip dark/light, remember the choice, and tell the running animation to recolour.
 *  Dark is the native (neon) theme, so no attribute means dark. */
function toggleTheme() {
  const root = document.documentElement;
  const current = root.getAttribute("data-theme") || "dark";
  const next = current === "dark" ? "light" : "dark";
  root.setAttribute("data-theme", next);
  try { localStorage.setItem("theme", next); } catch (_) { /* private mode */ }
  if (state.player) state.player.refreshTheme();
}

function el(tag, attrs = {}, text) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v === false || v == null) continue;
    node.setAttribute(k, v === true ? "" : v);
  }
  if (text !== undefined) node.textContent = text;
  return node;
}

async function api(path, options) {
  const res = await fetch(path, options);
  if (!res.ok) {
    let msg = `Request failed (${res.status})`;
    try {
      const body = await res.json();
      if (typeof body.detail === "string") msg = body.detail;
    } catch (_) { /* keep generic message */ }
    const err = new Error(msg);
    err.status = res.status;
    throw err;
  }
  return res.json();
}

function formatValue(param, value) {
  if (param.kind === "select") {
    const opt = param.options.find((o) => Number(o.value) === Number(value));
    return opt ? opt.label : String(value);
  }
  const n = Number(value);
  const text = Number.isInteger(n) ? n.toLocaleString("en") : String(Math.round(n * 1000) / 1000);
  return param.unit ? `${text} ${param.unit}` : text;
}

// ------------------------------------------------------------------ state
const state = {
  lessons: [],
  lessonId: null,
  spec: null,
  player: null,       // Anim.Player for the current lesson ("Watch it work")
  chartsRun: false,   // has the server simulation run for this lesson yet?
  values: {},
  controller: null,   // AbortController of the in-flight run
  timer: null,        // debounce timer
  runToken: 0,        // ignores results of superseded runs
};

// --------------------------------------------------------------- lessons
async function loadLessonList() {
  state.lessons = await api("/api/lessons");
  const list = $("#lesson-list");
  list.replaceChildren();
  const sections = ["Foundations", "Advanced"];
  for (const section of sections) {
    const inSection = state.lessons.filter((l) => (l.section || "Foundations") === section);
    const header = el("li", { class: "nav-section" });
    header.append(el("span", {}, section));
    if (section === "Advanced") header.append(el("span", { class: "nav-tag" }, "for professionals"));
    list.append(header);
    if (!inSection.length) continue;   // section is empty — no placeholder needed
    inSection.forEach((lesson, idx) => {
      const badge = lesson.section === "Advanced" ? `A${idx + 1}` : String(lesson.number);
      const a = el("a", { href: `#/${lesson.id}`, "data-id": lesson.id });
      a.append(el("span", { class: "num" }, badge),
               el("span", {}, lesson.title),
               el("span", { class: "lvl" }, lesson.level));
      const li = el("li");
      li.append(a);
      list.append(li);
    });
  }
}

function markCurrent(id) {
  document.querySelectorAll("#lesson-list a").forEach((a) => {
    if (a.dataset.id === id) a.setAttribute("aria-current", "page");
    else a.removeAttribute("aria-current");
  });
}

async function showLesson(id) {
  cancelRun();
  destroyPlayer();
  state.lessonId = id;
  markCurrent(id);
  closeMenu();

  const article = $("#lesson");
  let lesson;
  try {
    lesson = await api(`/api/lessons/${encodeURIComponent(id)}`);
  } catch (err) {
    article.replaceChildren(el("p", { class: "muted" }, `Could not load the lesson: ${err.message}`));
    hideSimPanel();
    return;
  }
  if (state.lessonId !== id) return;           // user already navigated elsewhere

  // The lesson HTML comes from this project's own markdown files (trusted).
  article.innerHTML = lesson.html;
  article.append(buildPager(lesson));
  document.title = `${lesson.title} - 5G Simulator`;
  window.scrollTo({ top: 0 });
  article.focus({ preventScroll: true });

  if (lesson.has_sim || hasAnimation(id)) await setupSimulation(id);
  else hideSimPanel();
}

function buildPager(lesson) {
  const nav = el("nav", { class: "pager", "aria-label": "Lesson navigation" });
  const find = (id) => state.lessons.find((l) => l.id === id);
  const prev = lesson.prev && find(lesson.prev);
  const next = lesson.next && find(lesson.next);
  nav.append(prev ? el("a", { href: `#/${prev.id}`, rel: "prev" }, `\u2190 ${prev.number}. ${prev.title}`) : el("span"));
  nav.append(next ? el("a", { href: `#/${next.id}`, rel: "next" }, `${next.number}. ${next.title} \u2192`) : el("span"));
  return nav;
}

// ------------------------------------------------------------ simulation
/** Convert a lesson ID to its animation registry key.
 *  Advanced lesson IDs are prefixed "x" (e.g. "x19_prach") but animations
 *  register without the prefix ("19_prach"), so strip it here. */
const animKey = (id) => id.startsWith("x") ? id.slice(1) : id;
const hasAnimation = (id) => typeof window.Anim !== "undefined" && !!window.Anim.registry[animKey(id)];

function hideSimPanel() {
  destroyPlayer();
  $("#sim-panel").hidden = true;
  $(".content").classList.remove("has-sim");
}

function destroyPlayer() {
  if (state.player) {
    state.player.destroy();
    state.player = null;
  }
}

async function setupSimulation(id) {
  destroyPlayer();
  let spec;
  try {
    spec = await api(`/api/sims/${encodeURIComponent(id)}`);
  } catch (err) {
    spec = null;
  }
  if (state.lessonId !== id) return;
  if (!spec && !hasAnimation(id)) { hideSimPanel(); return; }

  state.spec = spec;
  state.chartsRun = false;
  $("#error").hidden = true;
  $("#results").hidden = true;
  if (spec) {
    state.values = Object.fromEntries(spec.params.map((p) => [p.key, p.default]));
    $("#sim-blurb").textContent = spec.blurb || "";
    $("#seed-btn").hidden = !spec.params.some((p) => p.key === "seed");
    buildControls();
  }
  $("#sim-title").textContent = `Try it: ${spec ? spec.title : window.Anim.registry[animKey(id)].title}`;
  $("#tab-charts").hidden = !spec;
  $("#sim-panel").hidden = false;
  $(".content").classList.add("has-sim");

  if (hasAnimation(id)) {
    $("#tab-anim").hidden = false;
    try {
      state.player = new window.Anim.Player($("#pane-anim"), animKey(id));
    } catch (err) {
      console.error(err);
      $("#pane-anim").replaceChildren(el("p", { class: "muted" }, `The animation could not start: ${err.message}`));
    }
    selectTab("anim", false);
  } else {
    $("#tab-anim").hidden = true;
    selectTab("charts", false);
  }
}

/** Show one of the two views. The server simulation only runs once its tab is opened. */
function selectTab(which, focus) {
  const anim = which === "anim";
  $("#tab-anim").setAttribute("aria-selected", String(anim));
  $("#tab-charts").setAttribute("aria-selected", String(!anim));
  $("#tab-anim").tabIndex = anim ? 0 : -1;
  $("#tab-charts").tabIndex = anim ? -1 : 0;
  $("#pane-anim").hidden = !anim;
  $("#pane-charts").hidden = anim;
  if (state.player) state.player.setActive(anim);
  if (!anim && state.spec && !state.chartsRun) {
    state.chartsRun = true;
    runSimulation();
  }
  if (focus) $(anim ? "#tab-anim" : "#tab-charts").focus();
}

function setWide(on) {
  $(".content").classList.toggle("wide", on);
  $("#wide-btn").setAttribute("aria-pressed", String(on));
  $("#wide-btn").textContent = on ? "Side by side" : "Wide view";
  try { localStorage.setItem("wideView", on ? "1" : "0"); } catch (_) { /* private mode */ }
}

function buildControls() {
  const form = $("#controls");
  form.replaceChildren();
  for (const p of state.spec.params) {
    const id = `ctl-${p.key}`;
    const field = el("div", { class: "field" });
    const row = el("div", { class: "row" });
    const label = el("label", { for: id }, p.label);
    const out = el("output", { for: id, id: `${id}-out` }, formatValue(p, state.values[p.key]));
    row.append(label, out);

    let input;
    if (p.kind === "select") {
      input = el("select", { id, name: p.key });
      for (const o of p.options) {
        const opt = el("option", { value: String(o.value) }, o.label);
        if (Number(o.value) === Number(state.values[p.key])) opt.selected = true;
        input.append(opt);
      }
    } else {
      input = el("input", { id, name: p.key, type: "range", min: p.min, max: p.max, step: p.step,
                            value: state.values[p.key] });
      input.setAttribute("aria-valuetext", formatValue(p, state.values[p.key]));
    }
    const onChange = () => {
      const v = Number(input.value);
      state.values[p.key] = v;
      out.textContent = formatValue(p, v);
      if (p.kind !== "select") input.setAttribute("aria-valuetext", formatValue(p, v));
      if ($("#auto").checked) scheduleRun(p.kind === "select" ? 0 : 350);
    };
    input.addEventListener(p.kind === "select" ? "change" : "input", onChange);

    field.append(row, input);
    if (p.help) field.append(el("small", {}, p.help));
    form.append(field);
  }
}

function scheduleRun(delay) {
  clearTimeout(state.timer);
  state.timer = setTimeout(runSimulation, delay);
}

function cancelRun() {
  clearTimeout(state.timer);
  if (state.controller) state.controller.abort();
  state.controller = null;
}

async function runSimulation() {
  if (!state.spec) return;
  cancelRun();
  const token = ++state.runToken;
  const controller = new AbortController();
  state.controller = controller;
  const simId = state.spec.id;

  const status = $("#status");
  status.textContent = "Running simulation\u2026";
  status.classList.add("busy");
  $("#run-btn").disabled = true;
  $("#results").classList.add("stale");
  $("#error").hidden = true;

  try {
    const data = await api(`/api/sims/${encodeURIComponent(simId)}/run`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ params: state.values }),
      signal: controller.signal,
    });
    if (token !== state.runToken) return;
    renderResults(data);
    status.textContent = "Updated.";
  } catch (err) {
    if (err.name === "AbortError" || token !== state.runToken) return;
    const box = $("#error");
    box.textContent = err.message;
    box.hidden = false;
    status.textContent = "";
  } finally {
    if (token === state.runToken) {
      status.classList.remove("busy");
      $("#run-btn").disabled = false;
      $("#results").classList.remove("stale");
    }
  }
}

function renderResults(data) {
  const plot = $("#plot");
  plot.src = data.image;
  plot.alt = `Plot for the ${state.spec.title} simulation with the current settings. ` +
    data.metrics.slice(0, 4).map((m) => `${m.label}: ${m.value}.`).join(" ");

  const dl = $("#metrics");
  dl.replaceChildren();
  for (const m of data.metrics) {
    dl.append(el("dt", {}, m.label), el("dd", {}, m.value));
  }

  const tables = $("#tables");
  tables.replaceChildren();
  for (const t of data.tables) {
    tables.append(el("h3", {}, t.title));
    const table = el("table");
    const head = el("tr");
    t.columns.forEach((c) => head.append(el("th", { scope: "col" }, c)));
    const thead = el("thead");
    thead.append(head);
    table.append(thead);
    const body = el("tbody");
    for (const row of t.rows) {
      const tr = el("tr");
      row.forEach((cell) => tr.append(el("td", {}, String(cell))));
      body.append(tr);
    }
    table.append(body);
    tables.append(table);
  }
  $("#results").hidden = false;
}

// ----------------------------------------------------------------- wiring
function closeMenu() {
  $("#nav").classList.remove("open");
  $("#menu-btn").setAttribute("aria-expanded", "false");
}

// Old lesson ids still work after the course grew (10 -> 15 -> 18 lessons).
// Maps every historical id to the current one.
const OLD_IDS = {
  // the 10-lesson era
  "02_path_loss": "04_path_loss", "03_fading": "05_fading", "04_link_adaptation": "07_link_adaptation",
  "05_network": "09_network", "06_mimo_beamforming": "10_mimo_beamforming", "07_scheduling": "12_scheduling",
  "08_handover": "13_handover", "09_slicing": "17_slicing", "10_latency_urllc": "18_latency_urllc",
  // the 15-lesson era (ids that have since moved again)
  "06_link_adaptation": "07_link_adaptation", "07_harq": "14_harq", "08_network": "09_network",
  "09_mimo_beamforming": "10_mimo_beamforming", "10_initial_access": "11_initial_access",
  "11_scheduling": "12_scheduling", "12_handover": "13_handover", "13_core_network": "16_core_network",
  "14_slicing": "17_slicing", "15_latency_urllc": "18_latency_urllc",
};

function route() {
  const match = location.hash.match(/^#\/([\w-]+)$/);
  let id = match ? match[1] : state.lessons[0] && state.lessons[0].id;
  if (id && !state.lessons.some((l) => l.id === id) && OLD_IDS[id]) {
    id = OLD_IDS[id];
    history.replaceState(null, "", `#/${id}`);
  }
  if (id) showLesson(id);
}

async function init() {
  $("#run-btn").addEventListener("click", runSimulation);
  $("#reset-btn").addEventListener("click", () => {
    if (!state.spec) return;
    state.values = Object.fromEntries(state.spec.params.map((p) => [p.key, p.default]));
    buildControls();
    runSimulation();
  });
  $("#seed-btn").addEventListener("click", () => {
    state.values.seed = Math.floor(Math.random() * 10000);
    buildControls();
    runSimulation();
  });
  $("#menu-btn").addEventListener("click", () => {
    const open = $("#nav").classList.toggle("open");
    $("#menu-btn").setAttribute("aria-expanded", String(open));
  });
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") closeMenu(); });
  window.addEventListener("hashchange", route);

  $("#tab-anim").addEventListener("click", () => selectTab("anim", false));
  $("#tab-charts").addEventListener("click", () => selectTab("charts", false));
  $(".tabs").addEventListener("keydown", (e) => {
    if (!["ArrowLeft", "ArrowRight", "Home", "End"].includes(e.key)) return;
    const visible = ["anim", "charts"].filter((t) => !$(`#tab-${t}`).hidden);
    if (visible.length < 2) return;
    e.preventDefault();
    const now = $("#tab-anim").getAttribute("aria-selected") === "true" ? "anim" : "charts";
    selectTab(e.key === "Home" ? "anim" : e.key === "End" ? "charts" : now === "anim" ? "charts" : "anim", true);
  });
  $("#wide-btn").addEventListener("click", () => setWide(!$(".content").classList.contains("wide")));
  try { if (localStorage.getItem("wideView") === "1") setWide(true); } catch (_) { /* private mode */ }

  $("#theme-btn").addEventListener("click", toggleTheme);

  try {
    await loadLessonList();
  } catch (err) {
    $("#lesson").replaceChildren(el("p", { class: "muted" }, `Could not load lessons: ${err.message}`));
    return;
  }
  route();
}

init();
