"use strict";
// Parts kit: materials, shapes, the belt, the robot arm and the screens.
// Colours are written as on screen and turned into light values by C().
const T = THREE,
  PI = Math.PI,
  V = (x, y, z) => new T.Vector3(x, y, z),
  mix = (a, b, k) => a + (b - a) * k;
const C = (h) => new T.Color(h).convertSRGBToLinear();
const mat = (c, r = 0.5, m = 0, x = {}) =>
  new T.MeshStandardMaterial({
    color: C(c),
    roughness: r,
    metalness: m,
    envMapIntensity: m > 0.5 ? 1.1 : 0.3,
    ...x,
  });
const glow = (c, k = 2, x = {}) => {
  const m = new T.MeshBasicMaterial({ color: C(c), ...x });
  m.color.multiplyScalar(k);
  return m;
};
const glassy = (c, o, x = {}) =>
  mat(c, 0.06, 0, { transparent: true, opacity: o, envMapIntensity: 1.2, depthWrite: false, ...x });
const sheet = (c, o) =>
  new T.MeshBasicMaterial({
    color: C(c),
    transparent: true,
    opacity: o,
    side: 2,
    depthWrite: false,
    blending: T.AdditiveBlending,
  });

const add = (p, g, m, x = 0, y = 0, z = 0) => {
  const o = new T.Mesh(g, m);
  o.position.set(x, y, z);
  o.castShadow = !m.transparent && !m.isMeshBasicMaterial;
  o.receiveShadow = true;
  p.add(o);
  return o;
};
const plate = (shape, h, bevel = 0.02, seg = 2, curve = 6) => {
  const g = new T.ExtrudeGeometry(shape, {
    depth: Math.max(0.001, h - 2 * bevel),
    bevelSize: bevel,
    bevelThickness: bevel,
    bevelSegments: seg,
    curveSegments: curve,
  });
  g.translate(0, 0, -(h - 2 * bevel) / 2);
  return g;
};
const box = (w, h, d, r = 0.05) => {
  const e = Math.min(r * 0.5, h * 0.25, 0.05),
    q = Math.max(r - e, 0.002),
    a = w / 2 - r,
    b = d / 2 - r,
    s = new T.Shape();
  s.absarc(a, b, q, 0, PI / 2);
  s.absarc(-a, b, q, PI / 2, PI);
  s.absarc(-a, -b, q, PI, PI * 1.5);
  s.absarc(a, -b, q, PI * 1.5, PI * 2);
  const g = plate(s, h, e);
  g.rotateX(-PI / 2);
  return g;
};
const cyl = (r, h, n = 40, top = r) => new T.CylinderGeometry(top, r, h, n);
const rod = (p, a, b, r, m, square) => {
  const d = b.clone().sub(a),
    o = add(p, square ? new T.BoxGeometry(r, d.length(), r) : cyl(r, d.length(), 16), m);
  o.position.copy(a).addScaledVector(d, 0.5);
  o.quaternion.setFromUnitVectors(V(0, 1, 0), d.normalize());
  return o;
};
const tube = (p, pts, r, m, n = 40) =>
  add(p, new T.TubeGeometry(new T.CatmullRomCurve3(pts), n, r, 8), m);
const draw = (w, h, f) => {
  const c = document.createElement("canvas");
  c.width = w;
  c.height = h;
  const x = c.getContext("2d");
  f(x, w, h);
  const t = new T.CanvasTexture(c);
  t.encoding = T.sRGBEncoding;
  t.anisotropy = 8;
  return t;
};

// A belt or a light strip: a flat profile carried along a path with rounded corners.
function route(pts, rs = 1.4, step = 0.25) {
  const out = [],
    n = pts.length,
    line = (a, b) => {
      const k = Math.max(1, Math.ceil(a.distanceTo(b) / step));
      for (let i = 0; i < k; i++) out.push(a.clone().lerp(b, i / k));
    };
  let from = pts[0].clone();
  for (let i = 1; i < n - 1; i++) {
    const r = Array.isArray(rs) ? rs[i - 1] : rs;
    const p = pts[i],
      a = pts[i - 1].clone().sub(p).normalize(),
      b = pts[i + 1].clone().sub(p).normalize(),
      s = p.clone().addScaledVector(a, r),
      e = p.clone().addScaledVector(b, r);
    line(from, s);
    const c = s.clone().add(b.clone().multiplyScalar(r));
    for (let k = 0; k < 10; k++) {
      const t = ((k / 10) * PI) / 2;
      out.push(
        c
          .clone()
          .addScaledVector(b, -Math.cos(t) * r)
          .addScaledVector(a, -Math.sin(t) * r),
      );
    }
    from = e;
  }
  line(from, pts[n - 1]);
  out.push(pts[n - 1].clone());
  return out;
}
// Sweeps a closed outline of [offset, height] pairs along a path.
function sweep(path, prof) {
  const pos = [],
    uv = [],
    n = path.length,
    side = path.map((p, i) => {
      const d = path[Math.min(n - 1, i + 1)].clone().sub(path[Math.max(0, i - 1)]);
      return V(-d.z, 0, d.x).normalize();
    });
  const at = (i, j) => {
    const [u, y] = prof[j % prof.length];
    return path[i]
      .clone()
      .addScaledVector(side[i], u)
      .add(V(0, y, 0));
  };
  for (let i = 0; i < n - 1; i++)
    for (let j = 0; j < prof.length; j++) {
      const a = at(i, j),
        b = at(i + 1, j),
        c = at(i + 1, j + 1),
        d = at(i, j + 1);
      for (const p of [a, b, c, a, c, d]) {
        pos.push(p.x, p.y, p.z);
        uv.push(0, 0);
      }
    }
  const g = new T.BufferGeometry();
  g.setAttribute("position", new T.Float32BufferAttribute(pos, 3));
  g.setAttribute("uv", new T.Float32BufferAttribute(uv, 2));
  g.computeVertexNormals();
  return g;
}
const strip = (a, b, lo, hi) => [
  [a, lo],
  [a, hi],
  [b, hi],
  [b, lo],
];

const BELT = 0.9; // height of the belt's top
function belt(p, k, path) {
  add(p, sweep(path, strip(-0.74, 0.74, BELT - 0.1, BELT)), k.rubber);
  for (const s of [-1, 1]) {
    add(p, sweep(path, strip(s * 0.74 - 0.07, s * 0.74 + 0.07, BELT - 0.26, BELT + 0.05)), k.metal);
    add(
      p,
      sweep(path, strip(s * 0.815 - 0.012, s * 0.815 + 0.012, BELT - 0.14, BELT - 0.09)),
      k.line,
    );
  }
  let leg = 0;
  for (let i = 1; i < path.length; i++) {
    const a = path[i - 1],
      b = path[i],
      d = b.clone().sub(a),
      L = d.length(),
      yaw = -Math.atan2(d.z, d.x);
    leg += L;
    if (leg > 2.1) {
      leg = 0;
      const g = new T.Group();
      g.position.copy(b);
      g.rotation.y = yaw;
      p.add(g);
      for (const s of [-0.6, 0.6]) {
        add(g, box(0.12, BELT - 0.2, 0.12, 0.03), k.dark, 0, (BELT - 0.2) / 2, s);
        add(g, cyl(0.13, 0.03, 24), k.metal, 0, 0.015, s);
      }
      add(g, box(0.07, 0.07, 1.2, 0.02), k.dark, 0, 0.32, 0);
    }
  }
}

// Marks a group as moving, so the viewer keeps its parts apart from the fixed hall.
const mover = (p, x = 0, y = 0, z = 0) => {
  const g = new T.Group();
  g.position.set(x, y, z);
  g.userData.move = 1;
  p.add(g);
  return g;
};

// Six-joint arm. `aim` bends it so that the tool lands on a point given in the station's own space.
function arm(p, k, x, z, tool, o = {}) {
  const L1 = 1.98,
    L2 = 1.92,
    paint = k.arm,
    g = new T.Group();
  g.position.set(x, 0, z);
  p.add(g);
  add(g, box(1.25, 0.1, 1.25, 0.12), k.dark, 0, 0.05, 0);
  for (const a of [-0.5, 0.5])
    for (const b of [-0.5, 0.5]) add(g, cyl(0.045, 0.05, 12), k.metal, a, 0.12, b);
  add(g, cyl(0.48, 0.42, 48, 0.4), paint, 0, 0.31, 0);
  add(g, cyl(0.425, 0.05, 48), k.line, 0, 0.545, 0);
  const turret = mover(g),
    A = mover(turret, 0, 1, 0),
    B = mover(A, L1, 0, 0),
    H = mover(g, 0, 2, 0);
  add(turret, cyl(0.42, 0.2, 48), k.dark, 0, 0.66, 0);
  for (const s of [-0.28, 0.28]) add(turret, box(0.56, 0.66, 0.12, 0.05), k.dark, 0, 0.9, s);
  const link = (q, len, r1, r2, w, zz) => {
    const f = Math.acos((r1 - r2) / len),
      c = new T.Shape();
    c.absarc(0, 0, r1, f, 2 * PI - f);
    c.absarc(len, 0, r2, -f, f);
    add(q, plate(c, w, 0.045, 3, 20), paint, 0, 0, zz);
  };
  const joint = (q, px, r, w) => {
    rod(q, V(px, 0, -w / 2), V(px, 0, w / 2), r, k.dark);
    for (const s of [-1, 1]) {
      rod(q, V(px, 0, (s * w) / 2), V(px, 0, s * (w / 2 + 0.03)), r * 0.72, k.metal);
      rod(q, V(px, 0, s * (w / 2 + 0.03)), V(px, 0, s * (w / 2 + 0.036)), r * 0.3, k.line);
    }
  };
  joint(A, 0, 0.26, 0.76);
  link(A, L1, 0.3, 0.22, 0.32, 0);
  joint(B, 0, 0.22, 0.56);
  link(B, L2, 0.22, 0.13, 0.26, 0.02);
  joint(B, L2, 0.13, 0.38);
  tube(
    A,
    [
      V(0.05, 0.2, 0.25),
      V(L1 * 0.3, 0.36, 0.28),
      V(L1 * 0.75, 0.32, 0.28),
      V(L1 * 0.98, 0.16, 0.29),
    ],
    0.028,
    k.dark,
  );
  tube(
    B,
    [V(0.02, 0.16, 0.29), V(L2 * 0.3, 0.3, 0.22), V(L2 * 0.75, 0.24, 0.18), V(L2, 0.1, 0.16)],
    0.028,
    k.dark,
  );
  add(H, cyl(0.09, 0.2, 24), k.metal, 0, -0.14, 0);
  add(H, cyl(0.13, 0.05, 32), k.dark, 0, -0.25, 0);
  if (tool === "grip") {
    add(H, box(0.5, 0.08, 0.2, 0.03), k.dark, 0, -0.31, 0);
    for (const s of [-0.2, 0.2]) {
      add(H, box(0.06, 0.22, 0.16, 0.02), k.metal, s, -0.45, 0);
      add(H, box(0.07, 0.07, 0.17, 0.02), k.rubber, s, -0.58, 0);
    }
  }
  if (tool === "suck") {
    add(H, box(0.7, 0.06, 0.5, 0.03), k.dark, 0, -0.33, 0);
    for (const a of [-0.27, 0.27])
      for (const b of [-0.17, 0.17]) {
        add(H, cyl(0.02, 0.16, 10), k.metal, a, -0.43, b);
        add(H, cyl(0.075, 0.07, 20, 0.04), k.rubber, a, -0.55, b);
      }
  }
  if (tool === "pen") {
    add(H, cyl(0.05, 0.2, 20), paint, 0, -0.38, 0);
    add(H, cyl(0.006, 0.14, 16, 0.04), k.metal, 0, -0.55, 0);
  }
  if (tool === "weld") {
    add(H, cyl(0.06, 0.2, 20), k.metal, 0, -0.36, 0);
    add(H, cyl(0.018, 0.2, 16, 0.045), k.dark, 0, -0.52, 0);
  }
  if (tool === "lens") {
    add(H, box(0.34, 0.22, 0.34, 0.05), k.dark, 0, -0.37, 0);
    add(H, cyl(0.13, 0.12, 32), k.metal, 0, -0.52, 0);
    add(H, cyl(0.1, 0.02, 32), k.lens, 0, -0.585, 0);
    if (o.beam) {
      const c = add(H, new T.ConeGeometry(0.55, 1.1, 48, 1, true), k.ray, 0, -1.14, 0);
      c.castShadow = false;
      g.userData.cone = c;
    }
  }
  const Y = V(0, 1, 0);
  const aim = (tip, up) => {
    const u = up.clone().normalize(),
      d = tip
        .clone()
        .sub(g.position)
        .addScaledVector(u, 0.62)
        .sub(V(0, 1, 0));
    if (d.length() > L1 + L2 - 0.03) d.setLength(L1 + L2 - 0.03);
    const D = d.length(),
      a = Math.acos(Math.max(-1, Math.min(1, (L1 * L1 + D * D - L2 * L2) / (2 * L1 * D)))),
      b = Math.acos(Math.max(-1, Math.min(1, (L2 * L2 + D * D - L1 * L1) / (2 * L2 * D))));
    turret.rotation.y = -Math.atan2(d.z, d.x);
    A.rotation.z = Math.atan2(d.y, Math.hypot(d.x, d.z)) + a;
    B.rotation.z = -a - b;
    H.position.copy(d).add(V(0, 1, 0));
    H.quaternion.setFromUnitVectors(Y, u);
  };
  aim.cone = g.userData.cone;
  return aim;
}

const words = (x, t, a, b, s, c, w = 500) => {
  x.font = `${w} ${s}px system-ui, "Segoe UI", Arial, sans-serif`;
  x.fillStyle = c;
  x.fillText(t, a, b);
};
const bars = (x, a, b, w, h, c) => {
  x.fillStyle = c;
  x.fillRect(a, b, w, h);
};
const fit = (x, t, wide) => {
  let cut = t;
  while (cut.length > 1 && x.measureText(cut).width > wide) cut = cut.slice(0, -1);
  return cut === t ? t : `${cut.slice(0, -1)}…`;
};
// A line of text that is cut short where it would leave its picture.
const line = (x, t, a, b, s, c, wide, w = 600) => {
  words(x, "", a, b, s, c, w);
  words(x, fit(x, t, wide), a, b, s, c, w);
};
// The pictures on the screens. The job's title is the only real text in them.
const PIC = {
  plan: (title) =>
    draw(768, 480, (x, w, h) => {
      bars(x, 0, 0, w, h, "#0d3f73");
      x.strokeStyle = "#ffffff22";
      for (let i = 0; i < w; i += 24) {
        x.beginPath();
        x.moveTo(i, 0);
        x.lineTo(i, h);
        x.moveTo(0, i);
        x.lineTo(w, i);
        x.stroke();
      }
      x.strokeStyle = "#e8f4ff";
      x.lineWidth = 4;
      [
        [70, 330, 200, 60],
        [70, 260, 200, 60],
        [70, 190, 200, 60],
        [90, 70, 160, 110],
      ].forEach((r) => x.strokeRect(...r));
      line(x, title, 330, 100, 42, "#fff", 400);
      ["Tests first", "Data", "API", "Web"].forEach((t, i) => {
        x.strokeRect(332, 146 + i * 70, 30, 30);
        words(x, t, 384, 172 + i * 70, 32, "#dcecff");
      });
    }),
  code: () =>
    draw(768, 480, (x, w, h) => {
      bars(x, 0, 0, w, h, "#10161c");
      for (let i = 0; i < 14; i++) {
        const ind = [0, 1, 1, 2, 2, 1, 0, 0, 1, 2, 2, 3, 1, 0][i] * 34;
        if (i === 4 || i === 9) bars(x, 0, 24 + i * 31, w, 30, "#123d2a");
        bars(x, 24, 34 + i * 31, 20, 9, "#4a5661");
        let a = 70 + ind;
        [90, 130, 70, 110].slice(0, 2 + (i % 3)).forEach((l, j) => {
          bars(x, a, 32 + i * 31, l, 12, ["#7cc4ff", "#dfe7ee", "#8fd6ae", "#9aa7b2"][(i + j) % 4]);
          a += l + 14;
        });
      }
    }),
  lock: () =>
    draw(768, 480, (x, w, h) => {
      bars(x, 0, 0, w, h, "#10161c");
      x.strokeStyle = "#7cc4ff";
      x.lineWidth = 16;
      x.beginPath();
      x.arc(200, 180, 62, PI, 0);
      x.lineTo(262, 230);
      x.moveTo(138, 180);
      x.lineTo(138, 230);
      x.stroke();
      bars(x, 110, 226, 180, 140, "#7cc4ff");
      ["Injection", "Data exposure", "Unsafe input", "Secrets"].forEach((t, i) => {
        bars(x, 370, 92 + i * 84, 26, 26, "#7cc4ff");
        words(x, t, 416, 116 + i * 84, 36, "#fff");
      });
    }),
  page: () =>
    draw(768, 480, (x, w, h) => {
      bars(x, 0, 0, w, h, "#ffffff");
      bars(x, 0, 0, w, 62, "#17508a");
      bars(x, 28, 24, 110, 16, "#ffffff");
      bars(x, 28, 100, 240, 28, "#14181b");
      bars(x, 580, 92, 160, 46, "#17508a");
      bars(x, 612, 110, 96, 10, "#ffffff");
      for (let i = 0; i < 5; i++) {
        bars(x, 28, 160 + i * 62, w - 56, 2, "#c9d0d5");
        bars(x, 28, 184 + i * 62, [210, 260, 180, 230, 200][i], 14, "#3d464c");
        bars(x, 360, 184 + i * 62, 110, 14, "#9aa5ac");
        bars(x, 640, 180 + i * 62, 90, 24, i % 2 ? "#cfe3f4" : "#ffd9c7");
      }
    }),
  pr: (title) =>
    draw(768, 480, (x, w, h) => {
      bars(x, 0, 0, w, h, "#ffffff");
      line(x, title, 36, 84, 52, "#14181b", 690);
      words(x, "Pull request", 36, 150, 36, "#555f66");
      [520, 610, 470, 560].forEach((long, i) => bars(x, 36, 212 + i * 60, long, 16, "#9aa5ac"));
    }),
  label: (title) =>
    draw(310, 180, (x, w, h) => {
      bars(x, 0, 0, w, h, "#fff");
      words(x, "Pull request", 18, 50, 38, "#14181b", 600);
      line(x, title, 18, 92, 32, "#14181b", 274, 500);
      for (let i = 0; i < 40; i++) bars(x, 18 + i * 7, 112, 2 + ((i * 7) % 4), 50, "#14181b");
    }),
};

// Every material of the hall, made for one job: its title is on the screens.
function palette(title) {
  const pic = (name, bright) => {
    const m = new T.MeshBasicMaterial({ map: PIC[name](title) });
    m.color.setScalar(bright);
    return m;
  };
  return {
    arm: mat(0x1f6fb5, 0.32, 0, { envMapIntensity: 0.8 }),
    you: mat(0xf2581c, 0.38, 0, { envMapIntensity: 0.6 }),
    white: mat(0xf1f2f1, 0.4, 0, { envMapIntensity: 0.5 }),
    metal: mat(0xb9c0c5, 0.24, 1),
    dark: mat(0x22272b, 0.42, 0.3),
    rubber: mat(0x1b1e21, 0.75),
    shell: mat(0xe9ebea, 0.36, 0, { envMapIntensity: 0.6 }),
    data: mat(0xd6a14a, 0.28, 0.9),
    api: mat(0xf4f5f4, 0.35, 0, { envMapIntensity: 0.6 }),
    glass: glassy(0xd8ecf8, 0.25),
    case: glassy(0xd8ecf8, 0.1, { side: 2 }),
    line: glow(0x8ccbff, 1.1),
    offlamp: mat(0x7f888e, 0.3),
    youglow: glow(0xff6a24, 2.6),
    page: pic("page", 0.9),
    plan: pic("plan", 1.35),
    code: pic("code", 1.44),
    lock: pic("lock", 1.44),
    pr: pic("pr", 0.9),
    label: pic("label", 0.81),
    lens: glow(0x7cc4ff, 2),
    ray: sheet(0x62b6ff, 0.2),
  };
}
const screen = (p, k, m, w, h, x, y, z, ry = 0, rx = 0) => {
  const s = new T.Group();
  s.position.set(x, y, z);
  s.rotation.set(rx, ry, 0, "YXZ");
  p.add(s);
  const c = add(s, box(w + 0.1, 0.07, h + 0.1, 0.05), k.dark);
  c.rotation.x = PI / 2;
  add(s, new T.PlaneGeometry(w, h), m, 0, 0, 0.04);
  return s;
};
const stand = (p, k, x, z, h) => {
  add(p, cyl(0.3, 0.04, 40), k.dark, x, 0.02, z);
  add(p, cyl(0.035, h, 16), k.metal, x, h / 2, z);
};
const rack = (p, k, x, z, w, h, d = 0.8, n = 3) => {
  for (const a of [-1, 1])
    for (const b of [-1, 1])
      add(p, box(0.06, h, 0.06, 0.015), k.dark, x + (a * w) / 2, h / 2, z + (b * d) / 2);
  for (let i = 0; i < n; i++)
    add(p, box(w, 0.04, d, 0.02), k.metal, x, 0.25 + (i * (h - 0.3)) / (n - 1), z);
};

// The locked part of every app. No agent may touch it.
function vault(p, k, x, z) {
  const g = new T.Group();
  g.position.set(x, 0, z);
  p.add(g);
  add(g, box(2.2, 0.22, 1.7, 0.1), k.dark, 0, 0.11, 0);
  add(g, box(1.2, 1.0, 0.8, 0.1), k.shell, 0, 0.76, 0);
  add(g, cyl(0.24, 0.08, 40), k.metal, 0, 0.8, 0.42).rotation.x = PI / 2;
  add(g, box(2.0, 1.6, 1.5, 0.05), k.case, 0, 1.05, 0);
  for (const a of [-1, 1])
    for (const b of [-0.75, 0.75]) add(g, box(0.06, 1.65, 0.06, 0.02), k.metal, a, 1.05, b);
  return g;
}
