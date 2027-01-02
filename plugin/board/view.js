"use strict";
// The viewer. Each frame adds one sample with a slightly moved camera and lights, so a still view settles into soft shadows.
class View {
  constructor(canvas) {
    const r = (this.r = new T.WebGLRenderer({
      canvas,
      antialias: false,
      powerPreference: "high-performance",
    }));
    if (!r.capabilities.isWebGL2 || !r.extensions.get("EXT_color_buffer_float"))
      throw Error("This browser cannot draw the 3D view.");
    r.autoClear = true;
    r.shadowMap.enabled = true;
    r.shadowMap.type = T.PCFSoftShadowMap;
    r.toneMapping = T.NoToneMapping;
    r.setPixelRatio(1);
    this.cam = new T.PerspectiveCamera(30, 1, 0.5, 400);
    this.mirror = this.cam.clone();
    this.n = 0;
    this.max = 72;
    this.scale = 1;
    this.per = 1;
    this.cap = 2;
    const quad = (f) =>
      new T.ShaderMaterial({
        uniforms: {
          a: { value: null },
          b: { value: null },
          k: { value: 1 },
          d: { value: new T.Vector2() },
          e: { value: 1 },
          g: { value: 0 },
          v: { value: 0 },
        },
        vertexShader: "varying vec2 u;void main(){u=uv;gl_Position=vec4(position.xy,0.,1.);}",
        fragmentShader:
          "varying vec2 u;uniform sampler2D a,b;uniform float k,e,g,v;uniform vec2 d;" + f,
        depthTest: false,
        depthWrite: false,
      });
    this.q = new T.Mesh(new T.PlaneGeometry(2, 2));
    this.q.frustumCulled = false;
    this.qs = new T.Scene();
    this.qs.add(this.q);
    this.qc = new T.Camera();
    this.mAcc = quad(
      "void main(){gl_FragColor=vec4(mix(texture2D(a,u).rgb,min(texture2D(b,u).rgb,vec3(12.)),k),1.);}",
    );
    this.mBright = quad(
      "void main(){vec3 c=texture2D(a,u).rgb;float m=max(c.r,max(c.g,c.b));gl_FragColor=vec4(min(c,vec3(6.))*smoothstep(1.1,2.2,m),1.);}",
    );
    this.mBlur = quad(
      "void main(){vec3 c=vec3(0.);float s=0.;for(int i=-10;i<=10;i++){float w=exp(-float(i*i)/36.);c+=texture2D(a,u+d*float(i)).rgb*w;s+=w;}gl_FragColor=vec4(c/s,1.);}",
    );
    this.mOut =
      quad(`vec3 tone(vec3 c){float x=min(c.r,min(c.g,c.b)),o=x<.08?x-6.25*x*x:.04;c-=o;float p=max(c.r,max(c.g,c.b));if(p<.76)return c;float n=1.-.0576/(p+.24-.76);c*=n/p;float q=1.-1./(.15*(p-n)+1.);return mix(c,vec3(n),q);}
      void main(){vec3 c=(texture2D(a,u).rgb+texture2D(b,u).rgb*g)*e;vec2 w=u-.5;c*=1.-v*dot(w,w);c=tone(c);c=mix(c*12.92,1.055*pow(max(c,vec3(1e-5)),vec3(1./2.4))-.055,step(.0031308,c));c+=(fract(sin(dot(gl_FragCoord.xy,vec2(12.9898,78.233)))*43758.5453)-.5)/255.;gl_FragColor=vec4(c,1.);}`);
    this.pose = { az: 0, el: 0.6, d: 40, t: V(0, 0, 0) };
  }
  pass(m, target, set) {
    for (const k in set) m.uniforms[k].value = set[k];
    this.q.material = m;
    this.r.setRenderTarget(target);
    this.r.render(this.qs, this.qc);
  }
  size(w, h) {
    this.cw = w;
    this.ch = h;
    const f = Math.min(window.devicePixelRatio || 1, 2, Math.sqrt(3.2e6 / (w * h))) * this.scale,
      W = Math.max(2, Math.round(w * f)),
      H = Math.max(2, Math.round(h * f));
    if (W === this.W && H === this.H) return this.wake();
    this.W = W;
    this.H = H;
    this.r.setSize(W, H, false);
    for (const t of this.rts || []) t.dispose();
    const o = {
        type: T.HalfFloatType,
        stencilBuffer: true,
        minFilter: T.LinearFilter,
        magFilter: T.LinearFilter,
      },
      flat = { ...o, depthBuffer: false, stencilBuffer: false },
      fl = { ...flat, type: T.FloatType, minFilter: T.NearestFilter, magFilter: T.NearestFilter },
      B = [Math.ceil(W / 4), Math.ceil(H / 4)];
    this.main = new T.WebGLMultisampleRenderTarget(W, H, o);
    this.main.samples = 4;
    this.refl = new T.WebGLRenderTarget(W >> 1, H >> 1, o);
    this.acc = [0, 1].map(() => new T.WebGLRenderTarget(W, H, fl));
    this.bl = [0, 1].map(() => new T.WebGLRenderTarget(...B, flat));
    this.rts = [this.main, this.refl, ...this.acc, ...this.bl];
    this.wake();
  }
  // Shows a hall in place of the last one. A new job builds a new hall.
  show(hall) {
    if (this.d) this.drop(this.d.s);
    this.d = this.prepare(hall);
    this.pose = this.home();
    this.wake();
  }
  // Gives a scene's shapes, materials and pictures back to the graphics card.
  drop(scene) {
    scene.environment.dispose();
    scene.traverse((m) => {
      if (m.shadow && m.shadow.map) m.shadow.map.dispose();
      if (!m.isMesh) return;
      m.geometry.dispose();
      if (m.material.map) m.material.map.dispose();
      m.material.dispose();
    });
  }
  home() {
    const c = this.d.cam,
      wide = this.cw / this.ch;
    return { az: c.az, el: c.el, d: c.d * Math.max(1, Math.min(3, 1.62 / wide)), t: c.t.clone() };
  }
  prepare(d) {
    this.merge(d.s);
    this.surround(d);
    this.light(d);
    this.ground(d);
    return d;
  }
  // One draw call for each material in each moving part.
  merge(s) {
    s.updateMatrixWorld(true);
    const groups = new Map();
    s.traverse((m) => {
      if (m.isMesh && !m.isInstancedMesh && !m.material.transparent) {
        let q = m.parent;
        while (q && !q.userData.move) q = q.parent;
        m.userData.home = q || s;
        const key = m.material.uuid + m.castShadow + (q ? q.uuid : "");
        if (!groups.has(key)) groups.set(key, []);
        groups.get(key).push(m);
      }
    });
    groups.forEach((ms) => {
      const home = ms[0].userData.home,
        back = home.matrixWorld.clone().invert(),
        gs = ms.map((m) =>
          (m.geometry.index ? m.geometry.toNonIndexed() : m.geometry.clone()).applyMatrix4(
            back.clone().multiply(m.matrixWorld),
          ),
        ),
        out = new T.BufferGeometry();
      for (const [k, n] of [
        ["position", 3],
        ["normal", 3],
        ["uv", 2],
      ]) {
        const a = new Float32Array(gs.reduce((t, g) => t + g.attributes.position.count * n, 0));
        let o = 0;
        for (const g of gs) {
          a.set(g.attributes[k].array, o);
          o += g.attributes.position.count * n;
        }
        out.setAttribute(k, new T.BufferAttribute(a, n));
      }
      const b = new T.Mesh(out, ms[0].material);
      b.castShadow = ms[0].castShadow;
      b.receiveShadow = true;
      ms.forEach((m) => m.parent.remove(m));
      home.add(b);
    });
  }
  // What shiny parts reflect, the sky's colour and the haze.
  surround(d) {
    const s = d.s;
    const e = new T.Scene(),
      room = new T.Mesh(new T.BoxGeometry(60, 40, 60), new T.MeshBasicMaterial({ side: 1 }));
    room.material.color.setScalar(d.env[0]);
    e.add(room);
    for (const [b, w, h, x, y, z] of d.env[1]) {
      const m = new T.Mesh(new T.PlaneGeometry(w, h), new T.MeshBasicMaterial({ side: 2 }));
      m.material.color.setScalar(b);
      m.position.set(x, y, z);
      m.lookAt(0, 0, 0);
      e.add(m);
    }
    s.environment = new T.PMREMGenerator(this.r).fromScene(e, 0.015).texture;
    s.background = C(d.bg);
    s.fog = new T.Fog(0, ...d.fog);
    s.fog.color.copy(C(d.bg));
  }
  light(d) {
    const light = (i, c) => {
      const l = new T.DirectionalLight(0xffffff, i);
      l.color.copy(C(c));
      l.castShadow = true;
      l.shadow.mapSize.set(2048, 2048);
      Object.assign(l.shadow.camera, {
        left: -d.span,
        right: d.span,
        top: d.span,
        bottom: -d.span,
        near: 1,
        far: d.span * 6,
      });
      l.shadow.bias = -0.0005;
      l.shadow.normalBias = 0.03;
      l.target.position.copy(d.mid);
      d.s.add(l, l.target);
      return l;
    };
    d.sun = light(d.key.i, d.key.c);
    d.air = light(d.dome.i, d.dome.c);
  }
  // The floor, with a blurred mirror image of the hall in it.
  ground(d) {
    const u = (d.u = {
        tR: { value: null },
        mR: { value: new T.Matrix4() },
        f0: { value: d.floor.f0 },
      }),
      m = mat(d.floor.color, d.floor.rough);
    m.onBeforeCompile = (h) => {
      Object.assign(h.uniforms, u);
      h.vertexShader = h.vertexShader
        .replace("#include <common>", "#include <common>\nvarying vec4 vR;uniform mat4 mR;")
        .replace(
          "#include <project_vertex>",
          "#include <project_vertex>\nvR=mR*modelMatrix*vec4(transformed,1.);",
        );
      h.fragmentShader = h.fragmentShader
        .replace(
          "#include <common>",
          "#include <common>\nvarying vec4 vR;uniform sampler2D tR;uniform float f0;",
        )
        .replace(
          "gl_FragColor = vec4( outgoingLight, diffuseColor.a );",
          "float fz=f0+(1.-f0)*pow(1.-clamp(dot(normalize(normal),normalize(vViewPosition)),0.,1.),4.);outgoingLight=mix(outgoingLight,texture2D(tR,vR.xy/vR.w*.5+.5).rgb,fz);gl_FragColor = vec4( outgoingLight, diffuseColor.a );",
        );
    };
    d.ground = new T.Mesh(new T.PlaneGeometry(400, 400), m);
    d.ground.rotation.x = -PI / 2;
    d.ground.receiveShadow = true;
    d.s.add(d.ground);
  }
  place(c, p) {
    const k = Math.cos(p.el) * p.d;
    c.position.set(
      p.t.x + Math.sin(p.az) * k,
      p.t.y + Math.sin(p.el) * p.d,
      p.t.z + Math.cos(p.az) * k,
    );
    c.up.set(0, 1, 0);
    c.lookAt(p.t);
  }
  wake() {
    this.n = 0;
    if (!this.on && this.d && this.main) {
      this.on = 1;
      this.last = 0;
      requestAnimationFrame((t) => this.tick(t));
    }
  }
  tick(t) {
    if (this.resting()) {
      this.on = 0;
      return;
    }
    // While only the robots move, half the frames are enough: the page may be open for hours.
    if (this.easy() && t - this.last < 30) {
      requestAnimationFrame((q) => this.tick(q));
      return;
    }
    const dt = this.last ? Math.min(100, t - this.last) : 16;
    this.last = t;
    if (this.animate(dt / 1000)) this.n = 0;
    const moving = this.n === 0;
    if (moving) this.adapt(this.easy() ? Math.max(1, dt - 17) : dt);
    for (let i = 0; i < (moving ? this.per : 1); i++) this.sample();
    if (moving || this.n < 6 || this.n % 4 === 0 || this.n >= this.max) this.present();
    this.onframe();
    if (this.n < this.max) requestAnimationFrame((q) => this.tick(q));
    else this.on = 0;
  }
  // More samples for each moving frame on a fast computer; fewer, then a softer picture, on a slow one.
  adapt(dt) {
    this.avg = (this.avg || 16) * 0.93 + dt * 0.07;
    this.wait = (this.wait || 0) + 1;
    if (this.wait < 45) return;
    if (this.avg > 27 && this.per > 1) {
      this.cap = --this.per;
      this.wait = 0;
    } else if (this.avg > 45 && this.scale > 0.5) {
      this.scale *= 0.8;
      this.wait = 0;
      this.avg = 16;
      this.size(this.cw, this.ch);
    } else if (this.avg < 18 && this.per < this.cap) {
      this.per++;
      this.wait = 0;
    }
  }
  sample() {
    const d = this.d,
      r = this.r,
      i = this.n,
      h = (b) => {
        let f = 1,
          q = 0,
          k = i + 1;
        while (k > 0) {
          f /= b;
          q += f * (k % b);
          k = Math.floor(k / b);
        }
        return q;
      },
      c = this.cam,
      v = this.mirror,
      far = d.span * 3;
    const a = h(2) * 2 * PI,
      e = Math.sqrt(1 - h(3) * 0.96),
      ring = Math.sqrt(1 - e * e),
      dir = V(Math.cos(a) * ring, e, Math.sin(a) * ring);
    d.air.position.copy(dir).multiplyScalar(far).add(d.mid);
    d.sun.position
      .copy(d.key.dir)
      .normalize()
      .add(V(h(5) - 0.5, h(7) - 0.5, h(11) - 0.5).multiplyScalar(d.key.soft * 2))
      .normalize()
      .multiplyScalar(far)
      .add(d.mid);
    c.fov = d.fov;
    c.near = v.near = Math.max(0.4, this.pose.d * 0.05);
    c.aspect = this.W / this.H;
    c.setViewOffset(this.W, this.H, i ? h(2) - 0.5 : 0, i ? h(3) - 0.5 : 0, this.W, this.H);
    this.place(c, this.pose);
    c.updateMatrixWorld();
    const hz = Math.max(0, this.pose.d - d.cam.d);
    d.s.fog.near = d.fog[0] + hz;
    d.s.fog.far = d.fog[1] + hz;
    const b = i ? d.floor.blur : 0;
    v.fov = c.fov;
    v.aspect = c.aspect;
    v.updateProjectionMatrix();
    v.position.set(
      c.position.x + (h(5) - 0.5) * b * 6,
      -c.position.y,
      c.position.z + (h(7) - 0.5) * b * 6,
    );
    v.up.set(0, 1, 0);
    v.lookAt(this.pose.t.x, -this.pose.t.y, this.pose.t.z);
    v.updateMatrixWorld();
    d.u.mR.value.multiplyMatrices(v.projectionMatrix, v.matrixWorldInverse);
    d.u.tR.value = this.refl.texture;
    d.ground.visible = false;
    r.shadowMap.autoUpdate = true;
    r.setRenderTarget(this.refl);
    r.render(d.s, v);
    d.ground.visible = true;
    r.shadowMap.autoUpdate = false;
    r.setRenderTarget(this.main);
    r.render(d.s, c);
    this.pass(this.mAcc, this.acc[1], {
      a: this.acc[0].texture,
      b: this.main.texture,
      k: 1 / (i + 1),
    });
    this.acc.reverse();
    this.n++;
  }
  present() {
    const [A, B] = this.bl,
      w = A.width,
      h = A.height,
      d = this.d;
    this.pass(this.mBright, A, { a: this.acc[0].texture });
    for (const k of [1, 2.6]) {
      this.pass(this.mBlur, B, { a: A.texture, d: new T.Vector2(k / w, 0) });
      this.pass(this.mBlur, A, { a: B.texture, d: new T.Vector2(0, k / h) });
    }
    this.pass(this.mOut, null, {
      a: this.acc[0].texture,
      b: A.texture,
      e: d.exp,
      g: d.bloom,
      v: 0.35,
    });
  }
  // Where a place in the hall is on the page, for its label.
  point(p) {
    const c = this.cam,
      q = p.clone();
    c.clearViewOffset();
    this.place(c, this.pose);
    c.updateMatrixWorld();
    q.project(c);
    return [((q.x + 1) / 2) * this.cw, ((1 - q.y) / 2) * this.ch, q.z];
  }
}
