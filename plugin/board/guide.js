"use strict";
// The steps: what to run, where and why. This page runs nothing; it copies commands and
// sends your ticks to the server, which decides whose turn it is.

const peeked = new Set(); // commands shown before their turn
let drawn = "";
let scrolled = ""; // the track whose next step was brought into view

const make = (tag, props = {}, ...children) => {
  const made = Object.assign(document.createElement(tag), props);
  made.append(...children);
  return made;
};

function renderGuide(guide) {
  // The server chose: at the start, or when a fresh start has become a spec. Stay with it.
  if (guide.track !== track) listen(guide.track);
  const key = JSON.stringify(guide);
  if (key === drawn) return; // the job moved, not the steps
  drawn = key;
  drawGuide(guide);
}

function drawGuide(guide) {
  const held = document.activeElement?.dataset.hold;
  $("track").replaceChildren(
    ...guide.tracks.map(({ key, name }) =>
      make("option", { value: key, textContent: name, selected: key === guide.track }),
    ),
  );
  const steps = guide.groups.filter((group) => !group.hidden).flatMap((group) => group.steps);
  const next = steps.find((step) => !step.state);
  $("next").textContent = next ? `Next: ${next.title}` : "Every step is done.";
  const table = $("table").querySelector("table");
  for (const body of table.querySelectorAll("tbody")) body.remove();
  table.append(...guide.groups.map((group) => drawGroup(group, next)));
  if (held) table.querySelector(`[data-hold="${held}"]`)?.focus();
  if (scrolled === guide.track) return;
  scrolled = guide.track;
  const row = table.querySelector("tr.now");
  if (row !== table.querySelector("tbody tr:nth-child(2)")) row?.scrollIntoView({ block: "center" });
}

function drawGroup(group, next) {
  const title = make("th", { colSpan: 7, scope: "rowgroup" }, group.title);
  const body = make("tbody", {}, make("tr", { className: "group" }, title));
  if (group.hidden)
    title.append(
      ": not now, as the spec says",
      button("Show these steps", `show-${group.title}`, () => tick("show-azure", "done")),
    );
  else body.append(...group.steps.map((step) => drawStep(step, step === next)));
  return body;
}

function drawStep(step, now) {
  const row = make(
    "tr",
    { className: now ? "now" : step.state ? "past" : "" },
    make("th", { scope: "row", textContent: step.title }),
    make("td", { textContent: step.where }),
    make("td", {}, ...drawCommands(step)),
    make("td", { textContent: step.optional ? "Yes" : "No" }),
    make("td", { textContent: step.about }),
    make("td", { textContent: step.gives }),
    make("td", {}, ...drawAnswer(step)),
  );
  if (now) row.setAttribute("aria-current", "step");
  return row;
}

function drawCommands(step) {
  if (step.board) return [button("Open the live board", step.id, () => showView("board"))];
  if (step.waits_for && !step.state && !peeked.has(`${track} ${step.id}`))
    return [
      `Hidden until this is done: ${step.waits_for}. `,
      button("Show anyway", `${step.id}-show`, () => {
        peeked.add(`${track} ${step.id}`);
        drawGuide(latest.guide);
      }),
    ];
  return step.commands.map((command, i) => {
    const code = make("code", { textContent: command });
    const copy = button("Copy", `${step.id}-copy-${i}`, () => copyText(command, code, copy));
    copy.setAttribute("aria-label", `Copy ${command}`);
    return make("div", { className: "command" }, code, copy);
  });
}

// What the files prove needs no tick, and cannot be taken back here.
function drawAnswer(step) {
  if (step.state === "found") return ["✓ Ticked by the factory"];
  if (step.state === "skipped")
    return ["Skipped ", button("Undo", `${step.id}-skip`, () => tick(step.id, ""))];
  const box = make("input", { type: "checkbox", checked: step.state === "done" });
  box.dataset.hold = `${step.id}-tick`;
  box.addEventListener("change", () => tick(step.id, box.checked ? "done" : ""));
  const label = make("label", { className: "tick" }, box, "Yes, it worked");
  if (!step.optional || step.state) return [label];
  const skip = button("Skip", `${step.id}-skip`, () => tick(step.id, "skipped"));
  skip.setAttribute("aria-label", `Skip ${step.title}`);
  return [label, skip];
}

function button(words, hold, act) {
  const made = make("button", { type: "button", textContent: words });
  made.dataset.hold = hold;
  made.addEventListener("click", act);
  return made;
}

async function copyText(text, code, copy) {
  try {
    await navigator.clipboard.writeText(text);
    copy.textContent = "Copied";
  } catch {
    getSelection().selectAllChildren(code);
    copy.textContent = "Press Ctrl+C";
  }
  setTimeout(() => (copy.textContent = "Copy"), 2000);
}

// The new state comes back over the event stream; a refused tick is drawn back.
async function tick(step, state) {
  const error = await post(`api/steps/${encodeURIComponent(step)}`, state);
  show("unsaved", error);
  if (error) drawGuide(latest.guide);
}

$("track").addEventListener("change", () => listen($("track").value));
showView(showing);
listen("");
