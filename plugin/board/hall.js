"use strict";
// The hall, and the job's way through it. The factory says which step the job is at;
// everything here moves toward that step and works there until the next one.

const UP = V(0, 1, 0);
const clamp = (x) => Math.max(0, Math.min(1, x));
const smooth = (x) => clamp(x) * clamp(x) * (3 - 2 * clamp(x));
const wave = (x) => Math.sin(x * 2 * PI);

// Where each step stands in the hall.
const SPOT = {
  plan: [-9, -9],
  approve: [-2, -9],
  tests: [5, -9],
  "build:db": [9, 0],
  "build:api": [4, 0],
  "build:web": [-1, 0],
  gate: [-7.5, 0],
  fix: [-7.5, 4.7],
  review: [0.6, 9.4],
  finish: [8.3, 9.4],
  done: [13.6, 9.4],
};
const ORDER = Object.keys(SPOT);
const spotOf = (step) => (step === "fix-tests" ? "fix" : step);

// The belts: the long line, and the loop that takes a failed job past the fix robot.
const LONG = route(
  [V(-15, 0, -9), V(13, 0, -9), V(13, 0, 0), V(-14, 0, 0), V(-14, 0, 9.4), V(20, 0, 9.4)],
  2.2,
);
const LOOP = route([V(-10.9, 0, 0.2), V(-10.9, 0, 4.7), V(-4.1, 0, 4.7), V(-4.1, 0, 0.2)], 1.3);

// The job's whole way, once round the loop, as points with their distance and heading.
const WAY = route(
  [
    V(-9, 0, -9),
    V(13, 0, -9),
    V(13, 0, 0),
    V(-10.9, 0, 0),
    V(-10.9, 0, 4.7),
    V(-4.1, 0, 4.7),
    V(-4.1, 0, 0),
    V(-14, 0, 0),
    V(-14, 0, 9.4),
    V(18.9, 0, 9.4),
  ],
  [2.2, 2.2, 0.9, 1.3, 1.3, 0.9, 2.2, 2.2],
  0.2,
);
const lengths = (path) => {
  const out = [0];
  for (let i = 1; i < path.length; i++) out.push(out[i - 1] + path[i].distanceTo(path[i - 1]));
  return out;
};
const FAR = lengths(WAY);
const TURN = WAY.map((_, i) => {
  const d = WAY[Math.min(WAY.length - 1, i + 1)].clone().sub(WAY[Math.max(0, i - 1)]);
  return -Math.atan2(d.z, d.x);
});

// The distances along the way at which a step is passed; the gate has two.
function stops(step) {
  const [x, z] = SPOT[step];
  const near = WAY.map((p) => Math.hypot(p.x - x, p.z - z));
  return near.flatMap((d, i) => {
    const before = i ? near[i - 1] : Infinity;
    const after = i < near.length - 1 ? near[i + 1] : Infinity;
    return d < 0.2 && d <= before && d < after ? [FAR[i]] : [];
  });
}
const STOPS = Object.fromEntries(ORDER.map((step) => [step, stops(step)]));

// The place and heading at a distance along the way.
function onWay(s) {
  let i = 0;
  while (i < FAR.length - 2 && FAR[i + 1] < s) i++;
  const k = clamp((s - FAR[i]) / (FAR[i + 1] - FAR[i]));
  const turn = Math.atan2(Math.sin(TURN[i + 1] - TURN[i]), Math.cos(TURN[i + 1] - TURN[i]));
  return { p: WAY[i].clone().lerp(WAY[i + 1], k), yaw: TURN[i] + turn * k };
}

// A tool's round trip through points, `secs` long: [tip, up] at any time.
const lap = (points, up, secs) => (time) => {
  const at = ((time / secs) % 1) * points.length;
  const i = Math.floor(at);
  const next = points[(i + 1) % points.length];
  return [points[i].clone().lerp(next, smooth(at - i)), up];
};

// One way through timed points, from the first to the last.
function through(keys, time) {
  let i = 0;
  while (i < keys.length - 2 && keys[i + 1][0] <= time) i++;
  const [from, a] = keys[i];
  const [to, b] = keys[i + 1];
  return a.clone().lerp(b, smooth((time - from) / (to - from)));
}

class Hall {
  constructor(job) {
    this.s = new T.Scene();
    this.k = palette(job.title);
    this.robots = [];
    this.stations = Object.fromEntries(
      ORDER.map((step) => {
        const g = new T.Group();
        g.position.set(SPOT[step][0], 0, SPOT[step][1]);
        this.s.add(g);
        return [step, g];
      }),
    );
    this.belts();
    this.room();
    this.tray(job);
    this.planning();
    this.building();
    this.checking();
    this.fixing();
    this.reviewing();
    this.shipping();
    vault(this.s, this.k, 17.5, 1.6);
    // Values that glide to their target: how red, how raised, how packed.
    this.now = { hurt: 0, barrier: 0, fold: 0, crate: 0, flash: 0 };
    this.at = "plan";
    this.pos = STOPS.plan[0];
    this.goal = this.pos;
    this.speed = this.travel = this.work = this.wait = 0;
    this.verdict = "";
    this.running = false;
    this.reviewers = [];
    this.look();
  }

  // Light, haze and the view of the whole line, for the viewer.
  look() {
    Object.assign(this, {
      floor: { color: 0xa9aeb0, rough: 0.3, f0: 0.1, blur: 0.5 },
      bg: 0xdfe6e8,
      fog: [55, 130],
      span: 24,
      mid: V(1, 0, 0),
      key: { dir: V(-0.55, 1, -0.62), i: 2.5, c: 0xfff0da, soft: 0.06 },
      dome: { i: 1.15, c: 0xdcebf7 },
      env: [
        0.45,
        [
          [3, 50, 12, 0, 9, -18],
          [2.2, 30, 6, 0, 18, 6],
        ],
      ],
      exp: 0.84,
      bloom: 0.12,
      cam: { az: -0.42, el: 0.62, d: 51, t: V(-0.6, 0, -0.4) },
      fov: 30,
    });
  }

  // ------------------------------------------------------------- following the job

  // The step is behind the job, so its work is on the tray.
  passed(step) {
    return ORDER.indexOf(this.at) > ORDER.indexOf(step);
  }

  // Takes the job's latest state. `jump` puts it there at once, as when the page opens.
  update(job, jump) {
    const step = job.status === "done" ? "done" : spotOf(job.at);
    if (step !== this.at || jump) this.move(step, jump);
    this.running = job.status === "running";
    this.waiting = job.at === "approve";
    this.failures = job.gate.failures;
    this.planned = job.steps.some((s) => s.id === "plan");
    this.red = step === "fix" || (step === "gate" && !this.running && this.failures > 0);
    this.reviewers = job.reviewers;
    if (jump) this.settle();
  }

  move(step, jump) {
    if (!jump && this.at === "gate") this.judge(step === "fix" ? "bad" : "good");
    const from = this.at;
    this.at = step;
    this.work = 0;
    this.wait = 0.9; // the robot steps back first
    const [first, again = first] = STOPS[step];
    // At the gate the job stands on the loop's start and end at once: pick the one ahead.
    const inGate = STOPS.gate.some((stop) => Math.abs(stop - this.pos) < 0.05);
    if (from === "gate" && inGate) this.pos = STOPS.gate[step === "fix" ? 0 : 1];
    this.goal = step === "gate" && from !== "gate" && this.pos > STOPS.fix[0] - 1 ? again : first;
  }

  judge(verdict) {
    this.verdict = verdict;
    this.now.flash = 1;
  }

  // Everything at its place, without the way there.
  settle() {
    this.pos = this.goal;
    this.wait = this.speed = 0;
    for (const part of this.parts) part.at = null;
    for (const robot of this.robots) robot.tip = null;
    for (const name in this.now) this.now[name] = name === "flash" ? 0 : this.target(name);
  }

  get arrived() {
    return Math.abs(this.goal - this.pos) < 0.02;
  }

  get travelling() {
    return !this.arrived || this.now.flash > 0.01;
  }

  // Moves everything on by dt seconds; false once nothing is left to move.
  tick(dt) {
    const going = this.drive(dt);
    const working = this.running && this.arrived && !this.wait;
    if (working) this.work += dt;
    const gliding = this.glide(dt);
    const g = onWay(this.pos);
    this.job.position.copy(g.p).setY(BELT);
    this.job.rotation.y = g.yaw;
    this.job.updateMatrixWorld();
    const reaching = this.robots.map((robot) => this.reach(robot, dt, working)).some(Boolean);
    const placing = this.place(dt, working);
    this.machines(working);
    return going || working || gliding || reaching || placing;
  }

  // Runs the belt toward the goal, either way.
  drive(dt) {
    if (this.wait) {
      this.wait = Math.max(0, this.wait - dt);
      return true;
    }
    if (this.arrived) {
      this.pos = this.goal;
      this.speed = 0;
      return false;
    }
    const left = Math.abs(this.goal - this.pos);
    this.speed = Math.min(this.speed + 5 * dt, 5.5, left * 1.9 + 0.08);
    const step = Math.sign(this.goal - this.pos) * Math.min(left, this.speed * dt);
    this.pos += step;
    this.travel += step;
    return true;
  }

  target(name) {
    if (name === "hurt") return this.red ? 1 : 0;
    if (name === "barrier") return this.waiting ? 1 : 0;
    if (name === "fold")
      return this.at === "fix" || this.at === "finish" || this.at === "done" ? 1 : 0;
    if (name === "crate")
      return this.at === "done" || (this.at === "finish" && this.arrived && !this.wait) ? 1 : 0;
    return 0;
  }

  glide(dt) {
    let moved = false;
    for (const name in this.now) {
      const want = this.target(name);
      const gap = want - this.now[name];
      if (!gap) continue;
      const k = 1 - Math.exp(-dt * (name === "flash" ? 0.9 : 3));
      this.now[name] = Math.abs(gap) < 0.002 ? want : this.now[name] + gap * k;
      moved = true;
    }
    return moved;
  }

  // ------------------------------------------------------------- robots

  // Adds a robot to a step. `path(time)` gives its tool's place while it works.
  robot(step, aim, path, rest, restUp = UP, who = null) {
    const robot = { step, aim, path, rest: [rest, restUp], who, tip: null, up: null };
    this.robots.push(robot);
    return robot;
  }

  // Moves a robot's tool toward where it should be now.
  reach(robot, dt, working) {
    const busy =
      working && robot.step === this.at && (!robot.who || this.reviewers.includes(robot.who));
    const [tip, up] = busy ? robot.path(this.work) : robot.rest;
    if (robot.aim.cone) robot.aim.cone.visible = busy && this.work > 0.5;
    if (robot.tip && !busy && robot.tip.distanceTo(tip) < 0.002) return false;
    const k = robot.tip ? 1 - Math.exp(-dt * 7) : 1;
    robot.tip = robot.tip ? robot.tip.lerp(tip, k) : tip.clone();
    robot.up = robot.up ? robot.up.lerp(up, k) : up.clone();
    robot.aim(robot.tip, robot.up);
    return true;
  }

  // ------------------------------------------------------------- the job

  // A tray with room for one pair of posts per criterion and the parts of each layer.
  tray(job) {
    const k = this.k;
    this.job = mover(this.s);
    this.parts = [];
    this.ghosts = [];
    add(this.job, box(1.66, 0.1, 1.3, 0.12), k.dark, 0, 0.07, 0);
    add(this.job, box(1.5, 0.03, 1.14, 0.1), k.metal, 0, 0.125, 0);
    this.wire = glow(0x62b6ff, 1.5);
    this.lamp = glow(0x6a7379, 0.5);
    this.skin = {
      data: mat(0xd6a14a, 0.28, 0.9, { emissive: C(0) }),
      api: mat(0xf4f5f4, 0.35, 0, { envMapIntensity: 0.6, emissive: C(0) }),
    };
    let y = 0.17;
    if (job.layers.includes("db")) y = this.discs(y);
    if (job.layers.includes("api")) y = this.slabs(y);
    this.middle = (0.17 + y) / 2;
    if (job.layers.includes("web")) this.pages(y);
    this.posts(Math.min(job.criteria, 12));
    this.crate();
    this.job.visible = job.steps.length > 0;
  }

  part(step, x, y, z) {
    const g = mover(this.job, x, y, z);
    this.parts.push({ step, g, slot: V(x, y, z), at: null });
    return g;
  }

  discs(y) {
    for (let i = 0; i < 2; i++) {
      const g = this.part("build:db", 0, y + 0.065, 0);
      add(g, cyl(0.5, 0.13, 64), this.skin.data);
      add(g, cyl(0.505, 0.02, 64), this.k.metal);
      this.ghost(1, 0.13, 0.86, y + 0.065);
      y += 0.175;
    }
    return y;
  }

  slabs(y) {
    for (const h of [0.17, 0.24, 0.13]) {
      const g = this.part("build:api", 0, y + h / 2, 0);
      add(g, box(1.14, h, 0.88, 0.09), this.skin.api);
      for (let q = -3; q <= 3; q++)
        add(g, new T.BoxGeometry(0.07, 0.02, 0.9), this.k.dark, q * 0.13, 0, 0);
      this.ghost(1.14, h, 0.86, y + h / 2);
      y += h + 0.045;
    }
    return y;
  }

  pages(y) {
    for (const z of [0.18, -0.18]) {
      const g = this.part("build:web", 0, y + 0.36, z);
      add(g, box(1.14, 0.04, 0.05, 0.015), this.k.metal, 0, -0.35, 0);
      add(g, new T.PlaneGeometry(1.08, 0.66), this.k.page, 0, 0, 0.02);
      add(g, new T.PlaneGeometry(1.08, 0.66), this.k.page, 0, 0, -0.02).rotation.y = PI;
      add(g, box(1.14, 0.7, 0.03, 0.012), this.k.glass);
      this.ghost(1.1, 0.68, 0.03, y + 0.36, z);
    }
  }

  // A part as the plan draws it: its edges in light.
  ghost(w, h, d, y, z = 0) {
    const g = mover(this.job, 0, y, z);
    for (const a of [-0.5, 0.5])
      for (const b of [-0.5, 0.5]) {
        rod(g, V(a * w, -h / 2, b * d), V(a * w, h / 2, b * d), 0.013, this.wire, true);
        rod(g, V(-w / 2, a * h, b * d), V(w / 2, a * h, b * d), 0.013, this.wire, true);
        rod(g, V(a * w, b * h, -d / 2), V(a * w, b * h, d / 2), 0.013, this.wire, true);
      }
    this.ghosts.push({ g, part: this.parts.length - 1 });
  }

  posts(count) {
    for (let i = 0; i < count; i++) {
      const x = count > 1 ? -0.68 + (i * 1.36) / (count - 1) : 0;
      const g = this.part("tests", x, 0.12, 0);
      add(g, new T.BoxGeometry(0.03, 0.02, 1.2), this.k.metal);
      for (const z of [-0.6, 0.6]) {
        add(g, cyl(0.018, 1.6, 12), this.k.metal, 0, 0.8, z);
        add(g, new T.SphereGeometry(0.05, 20, 14), this.lamp, 0, 1.63, z);
      }
    }
  }

  crate() {
    const k = this.k;
    const [a, b, top] = [0.83, 0.67, 1.92];
    const g = (this.box = mover(this.job, 0, 0.1, 0));
    for (const x of [-a, a])
      for (const z of [-b, b]) add(g, box(0.07, top, 0.07, 0.02), k.dark, x, top / 2, z);
    for (const y of [0.04, top]) {
      for (const z of [-b, b]) add(g, box(2 * a, 0.07, 0.07, 0.02), k.dark, 0, y, z);
      for (const x of [-a, a]) add(g, box(0.07, 0.07, 2 * b, 0.02), k.dark, x, y, 0);
    }
    for (const z of [-b, b]) add(g, new T.PlaneGeometry(2 * a, top), k.case, 0, top / 2, z);
    this.tag = mover(g, 0.36, 0.42, b + 0.03);
    add(this.tag, box(0.66, 0.4, 0.02, 0.01), k.white);
    add(this.tag, new T.PlaneGeometry(0.62, 0.36), k.label, 0, 0, 0.015);
  }

  // Puts every part where it is: unmade, in a robot's hand, or on the tray.
  place(dt, working) {
    const mine = this.parts.filter((part) => part.step === this.at);
    const carry = this.carriers[this.at];
    const trip = carry && working ? Math.min(mine.length - 1, Math.floor(this.work / TRIP)) : -1;
    let moved = false;
    for (const part of this.parts) {
      const turn = mine.indexOf(part);
      const held = turn >= 0 && turn === trip && this.work - turn * TRIP > TRIP * 0.42;
      const set = this.passed(part.step) || (turn >= 0 && (turn < trip || (part.at && !held)));
      part.g.visible = held || Boolean(set);
      if (held) part.at = this.hand(carry);
      else if (set) moved = this.drop(part, dt) || moved;
      else part.at = null;
      if (part.at) part.g.position.copy(part.at);
    }
    this.dress(working);
    return moved;
  }

  // The held part's place, as the tray sees it.
  hand({ robot, grab }) {
    const world = robot.tip.clone().sub(grab).add(this.stations[robot.step].position);
    return this.job.worldToLocal(world);
  }

  // Lets a part sink into its slot. One that no robot was seen to bring comes from above.
  drop(part, dt) {
    if (!part.at) part.at = part.slot.clone().add(V(0, this.wait || !this.arrived ? 0.5 : 0, 0));
    if (part.at.distanceTo(part.slot) < 0.001) {
      part.at.copy(part.slot);
      return false;
    }
    part.at.lerp(part.slot, 1 - Math.exp(-dt * 9));
    return true;
  }

  // Colours, the plan's outline, the posts and the crate.
  dress(working) {
    const { hurt, barrier, fold, crate } = this.now;
    const drawn = this.at === "plan" ? (working ? this.work / 1.4 : 0) : Infinity;
    this.ghosts.forEach(({ g, part }, i) => {
      const last = this.at === "plan" && i === this.ghosts.length - 1;
      const size = last ? 0 : smooth(drawn - i);
      g.visible = this.planned && size > 0 && !this.parts[part].g.visible;
      g.scale.setScalar(Math.max(0.01, size));
    });
    this.wire.color.copy(HUE.blue).lerp(HUE.orange, barrier);
    for (const [name, skin] of Object.entries(this.skin)) {
      skin.color.copy(this.k[name].color).lerp(HUE.red, hurt * 0.9);
      skin.emissive.copy(HUE.red).multiplyScalar(hurt * 0.5);
    }
    this.lamp.color.copy(this.passed("gate") && this.at !== "fix" ? HUE.pass : HUE.off);
    this.lamp.color.lerp(HUE.fail, hurt);
    for (const part of this.parts)
      if (part.step === "tests") part.g.scale.y = Math.max(0.03, 1 - 0.97 * fold);
    this.box.visible = crate > 0.01;
    this.box.scale.y = Math.max(0.01, crate);
    this.tag.visible = this.at === "done";
  }

  // ------------------------------------------------------------- the stations

  planning() {
    const k = this.k;
    const g = this.stations.plan;
    const desk = new T.Group();
    desk.position.set(1.15, 0, -2.35);
    g.add(desk);
    add(desk, box(0.9, 0.9, 0.5, 0.06), k.shell, 0, 0.45, 0);
    screen(desk, k, k.plan, 1.9, 1.15, 0, 1.45, 0.1, 0, -0.55);
    const strokes = [-0.7, -0.3, -0.5, 0.1, 0.7, 0.2].map((x, i) =>
      V(1.15 + x, 1.74 - (i % 5) * 0.13, -2 + (i % 5) * 0.08),
    );
    const pen = arm(g, k, -1.25, -2.3, "pen");
    this.robot("plan", pen, lap(strokes, V(-0.1, 1, 0.5), 4), V(-0.2, 2.1, -1.3));
    this.barrier();
  }

  barrier() {
    const k = this.k;
    const g = this.stations.approve;
    add(g, box(0.5, 1.5, 0.5, 0.08), k.you, 1.55, 0.75, -1.25);
    add(g, cyl(0.12, 0.16, 32), k.youglow, 1.55, 1.6, -1.25);
    this.boom = mover(g, 1.55, 1.35, -1.25);
    rod(this.boom, V(0, 0, 0), V(0, 0, 2.3), 0.1, k.you, true);
    for (const z of [0.5, 1, 1.5, 2]) add(this.boom, box(0.12, 0.12, 0.22, 0.02), k.white, 0, 0, z);
    add(g, box(1.1, 1, 0.6, 0.08), k.shell, -0.3, 0.5, -2.1);
    add(g, box(1.25, 0.09, 0.8, 0.06), k.dark, -0.3, 1.07, -2.05).rotation.x = 0.25;
    add(g, cyl(0.2, 0.1, 40), k.metal, -0.02, 1.17, -2).rotation.x = 0.25;
    add(g, cyl(0.155, 0.14, 40), k.youglow, -0.02, 1.22, -1.98).rotation.x = 0.25;
    add(g, cyl(0.03, 0.9, 12), k.metal, -0.3, 1.4, -2.55);
    screen(g, k, k.plan, 1.25, 0.8, -0.3, 2.05, -2.5, 0.1);
  }

  // The four stations whose robots bring parts to the tray.
  building() {
    const rest = V(0.5, 2.15, -1.25);
    this.carriers = {
      tests: this.postRack(rest),
      "build:db": this.discStack(rest),
      "build:api": this.slabRack(rest),
      "build:web": this.pageBin(rest),
    };
  }

  // A robot that fetches its step's parts one by one. It holds the last one over the job
  // until the step is done: only the factory says when the work is finished.
  carrier(step, aim, pick, high, grab, rest) {
    const path = (time) => {
      const mine = this.parts.filter((part) => part.step === step);
      const i = Math.min(mine.length - 1, Math.floor(time / TRIP));
      const from = pick(i);
      if (i < 0) return [rest, UP];
      const slot = mine[i].slot.clone().applyAxisAngle(UP, this.job.rotation.y);
      const to = slot.add(V(0, BELT, 0)).add(grab);
      const over = V(mix(to.x, from.x, 0.25), high, -0.75);
      const held = to.clone().setY(Math.min(to.y + 0.34, high + 0.2));
      const keys = [
        [0, i ? V(0.3, high, -0.6) : rest],
        [TRIP * 0.24, from.clone().add(V(0, 0.5, 0))],
        [TRIP * 0.36, from],
        [TRIP * 0.44, from],
        [TRIP * 0.64, over],
      ];
      if (i < mine.length - 1) keys.push([TRIP * 0.88, to], [TRIP, to]);
      else {
        const sway = V(0.03 * wave(time / 5), 0.05 * wave(time / 3.4), 0.03 * wave(time / 4.2));
        keys.push([TRIP * 0.95, held.add(sway)], [TRIP * 1e6, held]);
      }
      return [through(keys, time - i * TRIP), UP];
    };
    return { robot: this.robot(step, aim, path, rest), grab };
  }

  postRack(rest) {
    const k = this.k;
    const g = this.stations.tests;
    const x = (i) => 1.5 + (i % 6) * 0.14;
    rack(g, k, 1.85, -2.3, 0.9, 1.7);
    for (let i = 0; i < 6; i++) {
      rod(g, V(x(i), 0.28, -2.05), V(x(i), 1.95, -2.05), 0.018, k.metal);
      add(g, new T.SphereGeometry(0.045, 16, 12), k.offlamp, x(i), 1.97, -2.05);
    }
    const pick = (i) => V(x(Math.max(0, i)), 2, -2.05);
    const grip = arm(g, k, -0.4, -2.5, "grip");
    return this.carrier("tests", grip, pick, 3, V(0, 1.62, -0.6), rest);
  }

  discStack(rest) {
    const k = this.k;
    const g = this.stations["build:db"];
    for (let c = 0; c < 2; c++)
      for (let i = 0; i < 6 - c * 2; i++) {
        const [x, y, z] = [1.3 + c * 0.98, 0.16 + i * 0.19, -2.35 + c * 0.2];
        add(g, cyl(0.42, 0.15, 56), k.data, x, y, z);
        add(g, cyl(0.43, 0.03, 56), k.metal, x, y, z);
      }
    const suck = arm(g, k, -0.5, -2.5, "suck");
    return this.carrier("build:db", suck, () => V(1.3, 1.36, -2.35), 3, V(0, 0.07, 0), rest);
  }

  slabRack(rest) {
    const k = this.k;
    const g = this.stations["build:api"];
    rack(g, k, 1.7, -2.35, 1.3, 1.7, 0.95, 3);
    for (let i = 0; i < 3; i++)
      add(g, box(1.1, 0.17, 0.8, 0.08), k.api, 1.7, 0.36 + i * 0.7, -2.35);
    const suck = arm(g, k, -0.55, -2.5, "suck");
    return this.carrier("build:api", suck, () => V(1.7, 1.98, -2.35), 3.05, V(0, 0.1, 0), rest);
  }

  pageBin(rest) {
    const k = this.k;
    const g = this.stations["build:web"];
    for (let i = 0; i < 5; i++) {
      const page = new T.Group();
      page.position.set(1.15 + i * 0.22, 0.92, -2.3);
      page.rotation.y = 1.1;
      g.add(page);
      add(page, new T.PlaneGeometry(1.25, 0.8), k.page, 0, 0, 0.02);
      add(page, box(1.3, 0.84, 0.03, 0.012), k.glass);
    }
    add(g, box(1.9, 0.42, 1.2, 0.06), k.shell, 1.6, 0.22, -2.3);
    const grip = arm(g, k, -0.6, -2.5, "grip");
    const pick = (i) => V(1.3 + i * 0.2, 1.7, -2.2);
    return this.carrier("build:web", grip, pick, 3.35, V(0, 0.37, 0), rest);
  }

  // The gate: a scanner with no robot, since factory code runs it.
  checking() {
    const k = this.k;
    const g = this.stations.gate;
    this.beam = glow(0x7cc4ff, 2);
    this.ray = sheet(0x7cc4ff, 0.2);
    add(g, box(2.1, 3.5, 0.5, 0.14), k.shell, 0, 1.75, -1.4);
    for (const x of [-0.95, 0.95]) {
      add(g, box(0.2, 3.5, 0.34, 0.06), k.shell, x, 1.75, 1.4);
      add(g, box(0.07, 2.7, 0.05, 0.02), this.beam, x * 0.92, 1.75, -1.13);
      add(g, box(0.07, 2.7, 0.05, 0.02), this.beam, x * 0.92, 1.75, 1.21);
      add(g, box(0.07, 0.05, 2.2, 0.02), this.beam, x * 0.92, 3.22, 0);
    }
    add(g, box(2.24, 0.62, 3.34, 0.16), k.dark, 0, 3.55, 0);
    this.scan = mover(g);
    add(this.scan, new T.PlaneGeometry(2.2, 2.3), this.ray, 0, 2.05, 0).rotation.y = PI / 2;
    add(this.scan, box(0.03, 0.03, 2.2, 0.01), this.beam, 0, 3.15, 0);
  }

  fixing() {
    const k = this.k;
    const g = this.stations.fix;
    add(g, box(1, 1.05, 0.6, 0.08), k.shell, 1.45, 0.53, -2);
    for (let i = 0; i < 4; i++)
      add(g, cyl(0.05, 0.3 + i * 0.06, 16), k.metal, 1.15 + i * 0.2, 1.2, -2);
    const y = BELT + this.middle;
    const seam = [-0.42, 0.1, 0.4, 0.05].map((x, i) => V(x, y + (i % 2 ? 0.08 : 0), 0.52));
    const torch = arm(g, k, -0.9, -2.2, "weld");
    const weld = lap([...seam, V(-0.1, y + 0.6, 0.5)], V(-0.2, 1, 0.1), 7);
    this.welder = this.robot("fix", torch, weld, V(0.3, 2.2, -1.2));
    this.flame = mover(g);
    add(this.flame, new T.SphereGeometry(0.045, 16, 12), glow(0xffe2b0, 9));
    this.sparks = new T.InstancedMesh(
      new T.BoxGeometry(0.012, 0.012, 0.08),
      glow(0xffb25a, 5),
      SPARKS,
    );
    this.sparks.frustumCulled = false;
    g.add(this.sparks);
  }

  // One job, three reviewers round it at the same time.
  reviewing() {
    const k = this.k;
    const g = this.stations.review;
    for (const x of [-0.75, 0.75])
      add(g, new T.TorusGeometry(1.5, 0.085, 20, 96), k.dark, x, 1.62, 0).rotation.y = PI / 2;
    for (const z of [-1.5, 1.5]) add(g, box(1.9, 0.5, 0.4, 0.08), k.shell, 0, 0.25, z);
    this.ring = mover(g, 0, 1.62, 0);
    add(this.ring, new T.TorusGeometry(1.5, 0.07, 20, 96), k.metal).rotation.y = PI / 2;
    add(this.ring, new T.TorusGeometry(1.42, 0.03, 10, 96), k.lens).rotation.y = PI / 2;
    this.sweep = add(this.ring, new T.CircleGeometry(1.4, 64), k.ray);
    this.sweep.rotation.y = PI / 2;
    for (const [x, z, pic, w, h, turn] of [
      [-4.9, -2.6, k.code, 1.9, 1.2, 0.25],
      [0, -3.6, k.lock, 1.9, 1.2, 0],
      [4.9, -2.6, k.page, 2.1, 1.32, -0.25],
    ]) {
      stand(g, k, x, z, 1.6);
      screen(g, k, pic, w, h, x, 2.25, z + 0.05, turn);
    }
    this.reviewer("code-reviewer", -2.9, -1);
    this.reviewer("ui-reviewer", 2.9, 1);
    const eye = arm(g, k, 0, -2.5, "lens");
    const look = [V(-0.2, 3.5, -0.9), V(0.2, 3.5, -0.9), V(0.2, 3.3, -1.1), V(-0.2, 3.3, -1.1)];
    const up = V(0, 1, -0.7);
    this.robot("review", eye, lap(look, up, 5), V(0, 3.2, -1.3), up, "security-reviewer");
  }

  // A reviewer beside the job: `side` is -1 before it on the belt and 1 after it.
  reviewer(who, x, side) {
    const lens = arm(this.stations.review, this.k, x, -2.2, "lens", { beam: 1 });
    const up = V(side * 0.95, 0.75, 0);
    const look = [
      [1.75, 2.5, -0.25],
      [1.75, 2.5, 0.3],
      [1.85, 2.15, 0.3],
      [1.85, 2.15, -0.25],
    ].map(([a, b, c]) => V(side * a, b, c));
    this.robot("review", lens, lap(look, up, 6), V(side * 2.4, 2.5, -1.1), up, who);
  }

  // The packing press, and the dock where the job waits for your merge.
  shipping() {
    const k = this.k;
    const g = this.stations.finish;
    for (const x of [-1.15, 1.15])
      for (const z of [-1.1, 1.1]) add(g, box(0.16, 3.9, 0.16, 0.04), k.shell, x, 1.95, z);
    add(g, box(2.6, 0.34, 2.5, 0.1), k.shell, 0, 3.95, 0);
    add(g, box(2.4, 0.05, 0.05, 0.02), k.line, 0, 3.8, 1.27);
    this.press = mover(g, 0, 3.5, 0);
    add(this.press, cyl(0.16, 0.9, 32), k.metal, 0, 0.5, 0);
    add(this.press, box(1.5, 0.1, 1.2, 0.06), k.dark);
    stand(g, k, 1.3, -2.6, 1.6);
    const pr = screen(g, k, k.pr, 2, 1.25, 1.3, 2.3, -2.55, -0.1);
    this.cover = mover(pr, 0, 0, 0.06);
    add(this.cover, new T.PlaneGeometry(2, 1.25), k.dark);
    this.dock();
  }

  dock() {
    const k = this.k;
    const g = this.stations.done;
    for (const z of [-1.6, 1.6]) add(g, box(0.5, 3.9, 0.5, 0.08), k.you, 1.7, 1.95, z);
    add(g, box(0.6, 0.6, 3.7, 0.1), k.you, 1.7, 3.95, 0);
    for (let i = 0; i < 12; i++)
      add(g, box(0.07, 0.2, 2.7, 0.03), k.metal, 1.7, 1.12 + i * 0.215, 0);
    for (const z of [-1.33, 1.33]) add(g, box(0.06, 3, 0.05, 0.02), k.youglow, 1.43, 1.6, z);
  }

  // Moves what is not a robot: the barrier, the scanners, the press and the sparks.
  machines(working) {
    const at = (step) => working && this.at === step;
    this.boom.rotation.x = -1.25 * (1 - this.now.barrier);
    this.scan.visible = at("gate");
    this.scan.position.x = 0.95 * wave(this.work / 3.2);
    const hue = this.verdict === "bad" ? HUE.fail : HUE.pass;
    const calm = this.red && this.at === "gate" ? HUE.fail : HUE.scan;
    this.beam.color.copy(calm).multiplyScalar(at("gate") ? 1 : 0.4);
    this.beam.color.lerp(hue, this.now.flash);
    this.ring.position.x = 0.62 * wave(this.work / 5);
    this.sweep.visible = at("review") && this.reviewers.includes("security-reviewer");
    const stroke = at("finish") ? this.work / 3 : 0;
    this.press.position.y = 3.5 - 0.48 * smooth(stroke * 3) * smooth(3 - stroke * 3);
    this.cover.visible = !this.passed("review");
    this.burn(at("fix") && this.work > 1);
    this.slats();
  }

  burn(lit) {
    this.flame.visible = this.sparks.visible = lit;
    if (!lit) return;
    const tip = this.welder.tip;
    this.flame.position.copy(tip);
    this.flame.scale.setScalar(0.8 + 0.5 * Math.abs(Math.sin(this.work * 47)));
    for (let i = 0; i < SPARKS; i++) this.sparks.setMatrixAt(i, this.spark(i, tip));
    this.sparks.instanceMatrix.needsUpdate = true;
  }

  // One spark's flight: thrown out from the tip, then falling, again and again.
  spark(i, tip) {
    const life = 0.45;
    const turn = this.work / life + i * 0.213;
    const n = Math.floor(turn);
    const age = turn - n;
    const luck = Math.abs(Math.sin(n * 12.99 + i * 78.2) * 43758) % 1;
    const angle = n * 2.4 + i * 1.7;
    const far = (0.6 + luck * 1.5) * age * life;
    const o = (this.dummy ||= new T.Object3D());
    o.position.set(
      tip.x + Math.cos(angle) * far,
      tip.y + (1.2 + luck) * age * life - 5 * (age * life) ** 2,
      tip.z + Math.sin(angle) * far,
    );
    o.lookAt(tip.x + Math.cos(angle) * 3, tip.y + 3 - 12 * age * life, tip.z + Math.sin(angle) * 3);
    o.scale.setScalar(1 - age * 0.7);
    o.updateMatrix();
    return o.matrix;
  }

  // ------------------------------------------------------------- belts and room

  belts() {
    this.runs = [LONG, LOOP].map((path) => {
      const far = lengths(path);
      return { path, far, count: Math.floor(far[far.length - 1] / GAP) };
    });
    for (const run of this.runs) belt(this.s, this.k, run.path);
    this.bars = new T.InstancedMesh(
      new T.BoxGeometry(0.03, 0.012, 1.34),
      mat(0x4a5157, 0.6, 0.2),
      this.runs.reduce((sum, run) => sum + run.count, 0),
    );
    this.bars.frustumCulled = false;
    this.bars.receiveShadow = true;
    this.s.add(this.bars);
  }

  // The belts' cross bars run exactly as far as the job does, so its tray never slips.
  slats() {
    if (this.laid === this.travel) return;
    this.laid = this.travel;
    const shift = ((this.travel % GAP) + GAP) % GAP;
    const o = new T.Object3D();
    let n = 0;
    for (const { path, far, count } of this.runs) {
      let i = 0;
      for (let q = 0; q < count; q++) {
        const s = q * GAP + shift;
        while (i < far.length - 2 && far[i + 1] < s) i++;
        const [a, b] = [path[i], path[i + 1]];
        o.position.lerpVectors(a, b, (s - far[i]) / (far[i + 1] - far[i])).setY(BELT + 0.004);
        o.rotation.y = -Math.atan2(b.z - a.z, b.x - a.x);
        o.updateMatrix();
        this.bars.setMatrixAt(n++, o.matrix);
      }
    }
    this.bars.instanceMatrix.needsUpdate = true;
  }

  // Floor markings, and the glass wall at the back.
  room() {
    const s = this.s;
    const mark = mat(0xe8b62c, 0.6);
    const wall = mat(0xdfe1df, 0.8);
    const frame = mat(0x2c3236, 0.5, 0.4);
    const steel = mat(0x8d969b, 0.4, 0.8);
    for (const z of [-13.2, 13]) add(s, new T.BoxGeometry(44, 0.008, 0.09), mark, 2, 0.005, z);
    for (const x of [-20, 24]) add(s, new T.BoxGeometry(0.09, 0.008, 26.2), mark, x, 0.005, -0.1);
    add(s, new T.BoxGeometry(70, 2.2, 0.5), wall, 2, 1.1, -18.3);
    add(s, new T.BoxGeometry(70, 2, 0.6), wall, 2, 13, -18.3);
    for (let x = -32; x <= 37; x += 3)
      add(s, new T.BoxGeometry(0.14, 10, 0.2), frame, x, 7.1, -18.2);
    for (const y of [2.3, 5.6, 8.9, 12])
      add(s, new T.BoxGeometry(70, 0.12, 0.22), frame, 2, y, -18.2);
    for (let x = -28; x <= 34; x += 9) add(s, box(0.45, 13, 0.45, 0.05), steel, x, 6.5, -17.2);
    const sky = draw(64, 512, (x, w, h) => {
      const g = x.createLinearGradient(0, 0, 0, h);
      g.addColorStop(0, "#9fc8e6");
      g.addColorStop(0.7, "#e4eef2");
      g.addColorStop(0.71, "#d3dbd6");
      g.addColorStop(1, "#a9b8b4");
      bars(x, 0, 0, w, h, g);
    });
    const pane = new T.MeshBasicMaterial({ map: sky });
    pane.color.setScalar(1.5);
    add(s, new T.PlaneGeometry(70, 10), pane, 2, 7.1, -18.5);
  }
}

const TRIP = 3.4; // seconds a robot takes to fetch and place one part
const GAP = 0.24; // between the belts' cross bars
const SPARKS = 44;
const HUE = {
  blue: C(0x62b6ff).multiplyScalar(1.5),
  orange: C(0xff7a35).multiplyScalar(1.5),
  red: C(0xc4001c),
  off: C(0x6a7379).multiplyScalar(0.5),
  pass: C(0x22d47e).multiplyScalar(2.6),
  fail: C(0xff1a2e).multiplyScalar(3.4),
  scan: C(0x7cc4ff).multiplyScalar(2.2),
};
