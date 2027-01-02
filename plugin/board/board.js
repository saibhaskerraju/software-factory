"use strict";
// The live board: shows the factory's current job and sends your answers to it.
// The factory decides every step; this page only draws what /api/events says.

const params = new URLSearchParams(location.search);
const token = params.get("token") || "";
const $ = (id) => document.getElementById(id);
const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
const ASKS = {
  plan: { title: "Read the plan, then decide", label: "Notes, or what to change", yes: "Approve" },
  change: { title: "Approve this change?", label: "Notes for the next agent", yes: "Approve" },
  answer: { title: "The job needs your answer", label: "Your answer", yes: "Send answer" },
};
// What an empty box means. An answer and a plan sent back need words.
const DEFAULTS = { resume: "Approved on the board.", abandon: "Abandoned on the board." };
const DONE = {
  resume: (id) =>
    `Sent. If /factory:run is waiting it carries on; otherwise run /factory:run ${id}.`,
  revise: () => "Sent back. The planner changes the plan, then you read it again.",
  abandon: () => "Abandoned. The job's branch and commits stay as they are.",
};
const IDLE = { title: "", status: "", at: "", layers: [], reviewers: [], criteria: 0, steps: [] };
const BESIDE = {
  fix: [-0.15, 12.5],
  review: [0.3, 17],
  gate: [0.85, 12.5],
  approve: [-0.5, 12.5],
  done: [-0.5, 13.5],
};

let track = ""; // whose steps and job the page shows
let showing = params.get("view") === "guide" ? "guide" : "board";
let latest = null; // what the server said last
let events = null;
let job = null;
let view = null;
let hall = null;
let built = "";
let following = true;
let turned = false; // the person moved the view
let fresh = true; // something was drawn anew
let gliding = false; // the view itself is moving
let asked = "";
let saying = 0; // timer that takes the last confirmation away

// ------------------------------------------------------------------ the panel

const show = (id, words) => {
  $(id).hidden = !words;
  if ($(id).textContent !== words) $(id).textContent = words;
};
const kind = (who) => ({ you: "you", "factory code": "code" })[who] || "agent";
const nowAt = () => job.steps.find((step) => step.id === job.at);

function nowLine() {
  if (job.status === "done")
    return "Done. Once the run has opened the pull request, review and merge it on GitHub.";
  const step = nowAt();
  if (job.status === "abandoned") return `Abandoned at: ${step.name}.`;
  return job.question ? `${step.name}: waiting for you` : `${step.name}: ${step.who}`;
}

function render(state) {
  latest = state;
  job = state.job;
  document.title = `${job?.question ? "Waiting for you: " : ""}${state.app || "New app"} factory`;
  $("tab-board").textContent = job?.question ? "Live board: needs you" : "Live board";
  renderGuide(state.guide);
  $("steps").hidden = !job;
  $("follow").hidden = !job || !view;
  $("title").textContent = job ? job.title : "No job yet";
  show("now", job ? nowLine() : "Start one with /factory:run docs/specs/<id>/spec.md");
  const { failures, limit } = job ? job.gate : { failures: 0 };
  show("failures", failures ? `Gate failures: ${failures} of ${limit}` : "");
  renderAsk();
  if (job) renderSteps();
  if (view) renderHall();
}

function renderAsk() {
  const question = job?.question;
  $("ask").hidden = !question;
  const key = question ? JSON.stringify([job.id, question]) : "";
  if (key === asked) return; // keep what the person is typing
  asked = key;
  if (!question) return;
  show("said", "");
  const ask = ASKS[question.kind];
  $("question").textContent = ask.title;
  $("reason").textContent = question.text.charAt(0).toUpperCase() + question.text.slice(1);
  $("answer-label").textContent = ask.label;
  $("resume").textContent = ask.yes;
  $("revise").hidden = question.kind !== "plan";
  $("answer").value = "";
  show("refused", "");
}

function renderSteps() {
  const at = job.status === "done" ? job.steps.length : job.steps.indexOf(nowAt());
  const items = job.steps.map((step, i) => {
    const item = document.createElement("li");
    item.textContent = step.name;
    item.className = kind(step.who);
    if (i < at) item.classList.add("past");
    if (i === at) item.setAttribute("aria-current", "step");
    if (i === at && job.status === "running") item.classList.add("live");
    return item;
  });
  $("steps").replaceChildren(...items);
  const here = items[Math.min(at, items.length - 1)];
  $("steps").scrollLeft = here.offsetLeft - $("steps").clientWidth / 2;
}

async function send(action) {
  const words = $("answer").value.trim();
  const free = action === "abandon" || (action === "resume" && job.question.kind !== "answer");
  if (!words && !free) {
    show(
      "refused",
      action === "revise" ? "Write what to change first." : "Write your answer first.",
    );
    $("answer").focus();
    return;
  }
  const id = job.id;
  if (action === "abandon" && !confirm(`Abandon "${job.title}"? It stops for good.`)) return;
  for (const button of document.querySelectorAll(".buttons button")) button.disabled = true;
  const error = await post(
    `api/jobs/${encodeURIComponent(id)}/${action}`,
    words || DEFAULTS[action],
  );
  for (const button of document.querySelectorAll(".buttons button")) button.disabled = false;
  show("refused", error);
  if (error) return;
  show("said", DONE[action](id));
  clearTimeout(saying);
  saying = setTimeout(() => show("said", ""), 20000);
}

// Sends one answer; returns why it was refused, or nothing.
async function post(path, text) {
  try {
    const response = await fetch(path, {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-Factory-Token": token },
      body: JSON.stringify({ text, track }),
    });
    return (await response.json()).error || "";
  } catch {
    return "Not sent: the board's server did not answer. Is it still running?";
  }
}

// ------------------------------------------------------------------ the hall

function renderHall() {
  const shown = job || IDLE;
  const key = JSON.stringify([shown.id, shown.title, shown.layers, shown.criteria]);
  const jump = key !== built;
  if (jump) {
    built = key;
    hall = new Hall(shown);
    view.show(hall);
    renderLabels();
  }
  if (job) hall.update(job, jump || calm);
  for (const label of $("labels").children)
    label.classList.toggle("now", spotOf(label.dataset.step) === hall.at && Boolean(job));
  if (jump) glide(0, true);
  wake();
}

// One name over each station of this job's way; the reviewers have one each.
function renderLabels() {
  const names = (job?.steps || [])
    .filter((step) => !step.id.startsWith("fix"))
    .flatMap((step) =>
      step.id === "review" ? job.reviewers.map(reviewerLabel) : [stationLabel(step)],
    );
  if (job) names.push({ step: "fix", name: "Fix", who: "agent", at: [0, 0] });
  if (job) names.push({ step: "done", name: "You merge", who: "you", at: [1.7, 0] });
  const labels = names.map(({ step, name, who, at }) => {
    const label = document.createElement("div");
    label.dataset.step = step;
    label.className = who;
    label.append(Object.assign(document.createElement("span"), { textContent: name }));
    label.place = V(SPOT[step][0] + at[0], step === "review" ? 3.9 : 4.5, SPOT[step][1] + at[1]);
    return label;
  });
  $("labels").replaceChildren(...labels);
}

const stationLabel = (step) => ({
  step: step.id,
  name: step.name,
  who: kind(step.who),
  at: [0, 0],
});
const reviewerLabel = (id) => ({
  step: "review",
  name:
    { "code-reviewer": "Code review", "security-reviewer": "Security review" }[id] || "UI review",
  who: "agent",
  at: { "code-reviewer": [-2.7, -2], "security-reviewer": [0, -2] }[id] || [2.7, -2],
});

function placeLabels() {
  for (const label of $("labels").children) {
    const [x, y, depth] = view.point(label.place);
    const wanted = !following || label.classList.contains("now");
    label.hidden = !wanted || depth >= 1;
    label.style.transform = `translate(${x.toFixed(1)}px, ${y.toFixed(1)}px)`;
  }
}

// Where the view wants to be: beside the job, or back at the whole line.
function aim() {
  if (!following || !job) return turned ? null : view.home();
  const [az, d] = BESIDE[hall.at] || [0.42, 12.5];
  const narrow = Math.max(1, Math.min(1.9, (1.5 * view.ch) / view.cw));
  return { az, el: 0.47, d: d * narrow, t: hall.job.position.clone().setY(1.75) };
}

function glide(dt, jump) {
  const to = aim();
  if (!to) return false;
  const from = view.pose;
  const gap =
    Math.abs(from.az - to.az) +
    Math.abs(from.el - to.el) +
    Math.abs(from.d - to.d) * 0.05 +
    from.t.distanceTo(to.t) * 0.1;
  if (gap < 0.0015) return false;
  const k = jump || calm ? 1 : 1 - Math.exp(-dt * 2.1);
  view.pose = {
    az: mix(from.az, to.az, k),
    el: mix(from.el, to.el, k),
    d: mix(from.d, to.d, k),
    t: from.t.clone().lerp(to.t, k),
  };
  return true;
}

function animate(dt) {
  const redraw = fresh;
  fresh = false;
  const moved = hall.tick(calm ? 0 : dt);
  gliding = glide(dt);
  return gliding || (moved && !calm) || redraw;
}

const wake = () => {
  fresh = true;
  view.wake();
};

function turn(change) {
  if (!view?.d) return;
  turned = true;
  setFollowing(false);
  view.pose = { ...view.pose, ...change(view.pose) };
  wake();
}
const orbit = (x, y) =>
  turn((p) => ({ az: p.az - x, el: Math.max(0.06, Math.min(1.35, p.el + y)) }));
const zoom = (by) => turn((p) => ({ d: Math.max(6, Math.min(150, p.d * by)) }));

function setFollowing(on) {
  following = on;
  $("follow").setAttribute("aria-pressed", on);
}

function startHall() {
  try {
    view = new View($("hall"));
  } catch {
    $("flat").hidden = false;
    $("hall").hidden = true;
    return;
  }
  const size = () => view.size(innerWidth, innerHeight);
  view.resting = () => showing !== "board"; // nothing is drawn for a view nobody sees
  view.animate = animate;
  view.easy = () => !hall.travelling && !fresh && !gliding;
  view.onframe = () => {
    $("hall").classList.add("on");
    placeLabels();
  };
  size();
  addEventListener("resize", size);
  $("hall").addEventListener("webglcontextrestored", () => location.reload());
  listenToHands();
}

// Drag to turn, pinch or scroll to zoom, arrow keys for both hands off the mouse.
function listenToHands() {
  const canvas = $("hall");
  const fingers = new Map();
  let apart = 0;
  canvas.addEventListener("pointerdown", (e) => {
    canvas.setPointerCapture(e.pointerId);
    fingers.set(e.pointerId, e);
    apart = 0;
  });
  for (const end of ["pointerup", "pointercancel"])
    canvas.addEventListener(end, (e) => {
      fingers.delete(e.pointerId);
      apart = 0;
    });
  canvas.addEventListener("pointermove", (e) => {
    const last = fingers.get(e.pointerId);
    if (!last) return;
    fingers.set(e.pointerId, e);
    if (fingers.size === 1) {
      orbit((e.clientX - last.clientX) * 0.006, (e.clientY - last.clientY) * 0.005);
      return;
    }
    const [a, b] = [...fingers.values()];
    const gap = Math.hypot(a.clientX - b.clientX, a.clientY - b.clientY);
    if (apart) zoom(apart / gap);
    apart = gap;
  });
  canvas.addEventListener(
    "wheel",
    (e) => {
      e.preventDefault();
      zoom(Math.exp(Math.max(-60, Math.min(60, e.deltaY)) * 0.0016));
    },
    { passive: false },
  );
  const keys = {
    ArrowLeft: () => orbit(0.1, 0),
    ArrowRight: () => orbit(-0.1, 0),
    ArrowUp: () => orbit(0, 0.07),
    ArrowDown: () => orbit(0, -0.07),
    "+": () => zoom(0.9),
    "=": () => zoom(0.9),
    "-": () => zoom(1.1),
  };
  canvas.addEventListener("keydown", (e) => {
    if (!keys[e.key]) return;
    e.preventDefault();
    keys[e.key]();
  });
}

// ------------------------------------------------------------------ start

for (const action of ["resume", "revise", "abandon"])
  $(action).addEventListener("click", () => send(action));
$("follow").addEventListener("click", () => {
  setFollowing(!following);
  turned = false;
  wake();
});
for (const name of ["guide", "board"])
  $(`tab-${name}`).addEventListener("click", () => showView(name));

// The hall is built when it is first looked at: it takes far more memory than the steps.
function showView(name) {
  showing = name;
  document.body.dataset.view = name;
  for (const tab of ["guide", "board"])
    $(`tab-${tab}`).setAttribute("aria-pressed", String(tab === name));
  if (name !== "board") return;
  if (!view && $("flat").hidden) startHall();
  if (view && latest) render(latest);
}

// Listens to one track: its steps, and the job of its app.
function listen(key) {
  track = key;
  events?.close();
  const query = new URLSearchParams({ token, track });
  events = new EventSource(`api/events?${query}`);
  events.onopen = () => ($("link").hidden = true);
  events.onerror = () => ($("link").hidden = false); // EventSource reconnects by itself
  events.onmessage = (message) => render(JSON.parse(message.data));
}
