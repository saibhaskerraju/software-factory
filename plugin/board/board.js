"use strict";
// The live board: crates move along the factory floor as job files change.
// Everything here only shows state; the buttons ask factoryctl's job functions.

const SVG_NS = "http://www.w3.org/2000/svg";
const token = new URLSearchParams(location.search).get("token") || "";
const query = "?token=" + encodeURIComponent(token);
const $ = (id) => document.getElementById(id);
const where = new Map();   // job id -> the place its crate is at or walking to
const walks = new Map();   // job id -> timer of the crate's next step
const RECENT_MS = 120000;  // an activity bubble shows for two minutes
const STEP_MS = 600;
const DONE = {
  resume: (id) => `Answer recorded. If /factory:run is waiting it carries on; otherwise run /factory:run ${id}.`,
  revise: () => "Plan sent back. The planner makes your changes, then you read it again.",
  note: () => "Note recorded. The next agent's brief will include it.",
  abandon: () => "Job abandoned. Its branch and commits stay as they are.",
};
let layout = null;
let live = null;
let under = null;
let over = null;
let jobs = [];
let selected = null;

function svg(tag, attrs) {
  const node = document.createElementNS(SVG_NS, tag);
  for (const [key, value] of Object.entries(attrs)) node.setAttribute(key, value);
  return node;
}

function current() {
  return jobs.find((job) => job.id === selected) || null;
}

async function start() {
  const [floor, places] = await Promise.all([
    fetch("floor.svg" + query).then((r) => r.text()),
    fetch("api/layout" + query).then((r) => r.json()),
  ]);
  layout = places;
  $("floor").innerHTML = floor; // the server's own drawing, never job text
  live = $("floor").querySelector("#live");
  under = $("floor").querySelector("#under");
  over = $("floor").querySelector("#over");
  const events = new EventSource("api/events" + query);
  events.onopen = () => setLink(true);
  events.onerror = () => setLink(false); // EventSource reconnects by itself
  events.onmessage = (message) => render(JSON.parse(message.data));
  setInterval(() => jobs.length && render({ app: $("app").textContent, jobs }), 30000);
}

function setLink(on) {
  $("link").textContent = on ? "live" : "reconnecting…";
  $("link").classList.toggle("live", on);
}

function render(data) {
  jobs = data.jobs;
  $("app").textContent = data.app;
  if (!current()) selected = jobs.length ? jobs[0].id : null;
  renderList();
  renderFloor();
  renderDetail();
}

// ------------------------------------------------------------------ floor

function placeOf(job) {
  if (job.status === "done") return "done";
  return layout.places[job.stage] ? job.stage : "spec";
}

function pathTo(from, to) {
  const route = layout.route;
  const a = route.indexOf(from);
  const b = route.indexOf(to);
  return a >= 0 && b > a ? route.slice(a + 1, b + 1) : [to];
}

function makeCrate(job) {
  const crate = svg("g", { class: "crate", "data-job": job.id, tabindex: "0" });
  crate.append(svg("ellipse", { class: "ring", cx: 0, cy: -10, rx: 28, ry: 17 }));
  for (const face of layout.crate) {
    const points = face.points.map((p) => p.join(",")).join(" ");
    crate.append(svg("polygon", { points, fill: face.fill, stroke: "#0f172a", "stroke-opacity": 0.3 }));
  }
  const label = svg("text", { x: 0, y: -36, "text-anchor": "middle" });
  label.textContent = job.id.split("-")[0];
  crate.append(label);
  crate.addEventListener("click", () => select(job.id));
  const [x, y] = layout.places.spec;
  crate.style.transform = `translate(${x}px, ${y}px)`;
  where.set(job.id, "spec");
  return crate;
}

function walk(job, crate) {
  const target = placeOf(job);
  const from = where.get(job.id);
  if (target === from) return;
  where.set(job.id, target);
  clearTimeout(walks.get(job.id));
  const steps = pathTo(from, target);
  const step = (i) => {
    const [x, y] = layout.places[steps[i]];
    crate.style.transform = `translate(${x}px, ${y}px)`;
    if (i + 1 < steps.length) walks.set(job.id, setTimeout(() => step(i + 1), STEP_MS));
  };
  step(0);
}

function renderFloor() {
  const ids = new Set(jobs.map((job) => job.id));
  for (const crate of live.querySelectorAll(".crate")) {
    if (!ids.has(crate.dataset.job)) crate.remove();
  }
  for (const node of live.querySelectorAll(".fx")) node.remove();
  under.replaceChildren();
  over.replaceChildren();
  for (const job of jobs) {
    let crate = live.querySelector(`[data-job="${CSS.escape(job.id)}"]`);
    if (!crate) live.append((crate = makeCrate(job)));
    crate.setAttribute("class", `crate ${job.status}${job.id === selected ? " selected" : ""}`);
    walk(job, crate);
  }
  const job = current();
  if (job) effects(job);
}

function effects(job) {
  const [x, y] = layout.places[placeOf(job)];
  if (job.status === "running") {
    under.append(svg("ellipse", { class: "halo", cx: x, cy: y, rx: 52, ry: 30 }));
  }
  if (job.status === "blocked") {
    const [bx, by] = layout.places.you;
    over.append(svg("circle", { class: "beacon", cx: bx, cy: by - 18, r: 10 }));
  }
  lamps(job);
  const last = job.activity[job.activity.length - 1];
  if (last && Date.now() - Date.parse(last.at) < RECENT_MS && job.status === "running") {
    const [ax, ay] = last.denied ? layout.places.guard : [x, y];
    const words = `${last.agent} · ${last.tool} ${shorten(last.target, 44)}`;
    over.append(bubble(ax, ay, last.denied ? `guard denied ${last.agent}` : words, !!last.denied));
  }
}

function lamps(job) {
  const atGate = job.stage === "gate" && job.status === "running";
  const lastGate = [...job.events].reverse().find((e) => e.event.startsWith("gate-"));
  for (const name of ["fail", "pass"]) {
    const [x, y] = layout.lamps[name];
    let kind = null;
    if (atGate) kind = "lamp-blink";
    else if (lastGate && lastGate.event === `gate-${name === "fail" ? "failed" : "passed"}`) kind = `lamp-${name}`;
    if (kind) live.append(svg("circle", { class: `${kind} fx`, cx: x, cy: y, r: 7 }));
  }
}

function bubble(x, y, words, denied) {
  const width = words.length * 7.3 + 20;
  const group = svg("g", { class: `bubble${denied ? " denied" : ""}` });
  group.append(svg("rect", { x: x - width / 2, y: y - 82, width, height: 26, rx: 7 }));
  const line = svg("text", { x: x - width / 2 + 10, y: y - 64 });
  line.textContent = words;
  group.append(line);
  return group;
}

function shorten(words, size) {
  return words.length > size ? words.slice(0, size - 1) + "…" : words;
}

// ------------------------------------------------------------------ panel

function select(id) {
  selected = id;
  $("said").textContent = "";
  render({ app: $("app").textContent, jobs });
}

function since(at) {
  const minutes = Math.max(0, Math.round((Date.now() - Date.parse(at)) / 60000));
  return minutes < 60 ? `${minutes} min` : `${Math.floor(minutes / 60)} h ${minutes % 60} min`;
}

function renderList() {
  const list = $("jobs");
  list.replaceChildren();
  $("no-jobs").hidden = jobs.length > 0;
  for (const job of jobs) {
    const item = document.createElement("li");
    item.tabIndex = 0;
    item.setAttribute("aria-selected", String(job.id === selected));
    const title = document.createElement("strong");
    title.textContent = job.title;
    const pill = document.createElement("span");
    pill.className = `pill ${job.status}`;
    pill.textContent = job.status;
    const meta = document.createElement("div");
    meta.className = "meta";
    meta.textContent = `${job.id} · ${job.stage} · started ${since(job.events[0].at)} ago`;
    item.append(title, pill, meta);
    item.addEventListener("click", () => select(job.id));
    item.addEventListener("keydown", (e) => e.key === "Enter" && select(job.id));
    list.append(item);
  }
}

function nowLine(job) {
  const entered = [...job.events].reverse().find((e) => e.event === "entered") || job.events[0];
  const counts = `gate failures ${job.gate_failures}/${job.limits.gate} · review round ${job.review_round}/${job.limits.review}`;
  if (job.status !== "running") return `${job.status} at ${job.stage} · ${counts}`;
  return `Now: ${job.stage}, for ${since(entered.at)} · ${counts}`;
}

function fill(list, items, line) {
  list.replaceChildren();
  for (const item of items) {
    const [at, words, bad] = line(item);
    const row = document.createElement("li");
    const time = document.createElement("time");
    time.dateTime = at;
    time.textContent = new Date(at).toLocaleTimeString();
    const text = document.createElement("span");
    text.textContent = words;
    if (bad) text.className = "denied";
    row.append(time, text);
    list.append(row);
  }
}

function renderDetail() {
  const job = current();
  $("detail").hidden = !job;
  if (!job) return;
  $("detail-title").textContent = `${job.id} · ${job.title}`;
  $("now").textContent = nowLine(job);
  const next = ["running", "blocked"].includes(job.status) ? job.queue : [];
  $("next").replaceChildren(...next.map((stage) => Object.assign(document.createElement("li"), { textContent: stage })));
  $("ask").hidden = job.status !== "blocked";
  const planWaits = job.status === "blocked" && job.plan_review === "waiting";
  $("revise").hidden = !planWaits;
  const changeWaits = job.status === "blocked" && Boolean(job.change_review?.length);
  $("resume").textContent = planWaits ? "Approve the plan" : changeWaits ? "Approve the change" : "Resume with this answer";
  $("tell").hidden = job.status !== "running";
  $("reason").textContent = job.blocked_reason || "";
  fill($("activity"), job.activity.slice().reverse().slice(0, 30), (a) => [
    a.at,
    `${a.agent} · ${a.tool} ${a.target}${a.denied ? ` · denied: ${a.denied}` : ""}`,
    Boolean(a.denied),
  ]);
  fill($("events"), job.events.slice().reverse(), (e) => [
    e.at,
    `${e.stage} · ${e.event}${e.detail ? `: ${e.detail}` : ""}`,
    ["blocked", "gate-failed", "abandoned"].includes(e.event),
  ]);
  $("gate").hidden = !job.gate_log;
  if (job.gate_log) {
    $("gate-path").textContent = job.gate_log.path;
    $("gate-lines").textContent = job.gate_log.lines.join("\n");
  }
}

async function send(action, field) {
  const job = current();
  if (!job) return;
  if (action === "abandon" && !confirm(`Abandon job ${job.id}? It stops for good.`)) return;
  const response = await fetch(`api/jobs/${encodeURIComponent(job.id)}/${action}`, {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-Factory-Token": token },
    body: JSON.stringify({ text: $(field).value }),
  });
  const result = await response.json();
  $("said").textContent = result.error ? `Refused: ${result.error}` : DONE[action](job.id);
  if (!result.error) $(field).value = "";
}

$("resume").addEventListener("click", () => send("resume", "answer"));
$("revise").addEventListener("click", () => send("revise", "answer"));
$("abandon").addEventListener("click", () => send("abandon", "answer"));
$("send-note").addEventListener("click", () => send("note", "note"));
$("stop").addEventListener("click", () => send("abandon", "note"));
start();
