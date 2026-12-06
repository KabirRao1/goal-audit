/* 3D viewer for the agents' Blender builds. Blender is Z-up, so the camera uses up = +Z.
   Models come from data/models.json: world-space triangles plus the world AABB per object. */
(function () {
  const GA = (window.GA = window.GA || {});
  const RED = 0xe5484d;
  const reduce = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  function hasGL() {
    try { const c = document.createElement("canvas"); return !!(window.WebGLRenderingContext && (c.getContext("webgl") || c.getContext("experimental-webgl"))); }
    catch (e) { return false; }
  }
  GA.hasGL = typeof THREE !== "undefined" && hasGL();

  function union(model) {
    const mn = [Infinity, Infinity, Infinity], mx = [-Infinity, -Infinity, -Infinity];
    model.objects.forEach(o => { for (let k = 0; k < 3; k++) { mn[k] = Math.min(mn[k], o.min[k]); mx[k] = Math.max(mx[k], o.max[k]); } });
    return { mn, mx };
  }
  GA.union = union;

  // Closest points between two AABBs (for the "don't touch" gap line).
  function gapPoints(a, b) {
    const pa = [], pb = [];
    for (let k = 0; k < 3; k++) {
      if (a.max[k] < b.min[k]) { pa[k] = a.max[k]; pb[k] = b.min[k]; }
      else if (b.max[k] < a.min[k]) { pa[k] = a.min[k]; pb[k] = b.max[k]; }
      else { const m = (Math.max(a.min[k], b.min[k]) + Math.min(a.max[k], b.max[k])) / 2; pa[k] = m; pb[k] = m; }
    }
    return [pa, pb];
  }
  GA.gapPoints = gapPoints;

  function build(model, opts) {
    const scene = new THREE.Scene();
    const fail = opts.fail || new Set();
    const boxes = [];
    model.objects.forEach(o => {
      const geo = new THREE.BufferGeometry();
      geo.setAttribute("position", new THREE.Float32BufferAttribute(o.v, 3));
      geo.setIndex(o.i);
      geo.computeVertexNormals();
      const col = o.color ? new THREE.Color().setRGB(o.color[0], o.color[1], o.color[2]) : new THREE.Color(0.55, 0.55, 0.58);
      const mesh = new THREE.Mesh(geo, new THREE.MeshStandardMaterial({ color: col, roughness: 0.6, metalness: 0.05, flatShading: true }));
      scene.add(mesh);
      const bad = fail.has(o.name);
      const edges = new THREE.LineSegments(new THREE.EdgesGeometry(geo, 25),
        new THREE.LineBasicMaterial({ color: bad ? RED : 0x000000, transparent: true, opacity: bad ? 0.9 : 0.22 }));
      scene.add(edges);
      const bh = new THREE.Box3Helper(new THREE.Box3(new THREE.Vector3().fromArray(o.min), new THREE.Vector3().fromArray(o.max)), bad ? RED : 0x3a3a42);
      bh.material.transparent = true; bh.material.opacity = bad ? 0.9 : 0.45;
      bh.userData.bad = bad;
      bh.visible = bad ? opts.boxes !== false : !!opts.allBoxes;
      boxes.push(bh); scene.add(bh);
    });
    // floor at z = 0: translucent plane + grid, so anything below it reads as "through the floor"
    const u = union(model);
    const span = Math.max(u.mx[0] - u.mn[0], u.mx[1] - u.mn[1], u.mx[2] - u.mn[2]);
    const cell = span > 0.8 ? 0.1 : 0.05;
    const size = Math.max(0.4, Math.ceil(span * 2.2 / cell) * cell);
    const plane = new THREE.Mesh(new THREE.PlaneGeometry(size, size),
      new THREE.MeshBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0.72, side: THREE.DoubleSide, depthWrite: false }));
    plane.position.set((u.mn[0] + u.mx[0]) / 2, (u.mn[1] + u.mx[1]) / 2, 0);
    scene.add(plane);
    const grid = new THREE.GridHelper(size, Math.round(size / cell), 0x9c9ca4, 0x9c9ca4);
    grid.rotation.x = Math.PI / 2; grid.position.copy(plane.position); grid.position.z = 0.0005;
    scene.add(grid);
    // gap lines between named pairs
    (opts.gaps || []).forEach(([an, bn]) => {
      const a = model.objects.find(o => o.name === an), b = model.objects.find(o => o.name === bn);
      if (!a || !b) return;
      const [pa, pb] = gapPoints(a, b);
      const g = new THREE.BufferGeometry().setFromPoints([new THREE.Vector3().fromArray(pa), new THREE.Vector3().fromArray(pb)]);
      const line = new THREE.Line(g, new THREE.LineDashedMaterial({ color: RED, dashSize: 0.012, gapSize: 0.008 }));
      line.computeLineDistances(); scene.add(line);
    });
    scene.add(new THREE.HemisphereLight(0xffffff, 0x9a9aa4, 0.85));
    const key = new THREE.DirectionalLight(0xffffff, 0.95); key.position.set(-2, -3, 4); scene.add(key);
    const rim = new THREE.DirectionalLight(0x9db4ff, 0.35); rim.position.set(3, 2, 1.5); scene.add(rim);
    const hemi = scene.children.find(c => c.isHemisphereLight); hemi.position.set(0, 0, 1);
    return { scene, boxes, u, span };
  }

  function camFor(u, span, aspect) {
    const cam = new THREE.PerspectiveCamera(32, aspect, 0.01, 100);
    cam.up.set(0, 0, 1);
    const target = new THREE.Vector3((u.mn[0] + u.mx[0]) / 2, (u.mn[1] + u.mx[1]) / 2, (Math.min(u.mn[2], 0) + u.mx[2]) / 2);
    return { cam, target, dist: span * 2.7 / Math.min(1, aspect * 0.95) };
  }
  function place(c, az, el) {
    c.cam.position.set(c.target.x + c.dist * Math.cos(el) * Math.cos(az), c.target.y + c.dist * Math.cos(el) * Math.sin(az), c.target.z + c.dist * Math.sin(el));
    c.cam.lookAt(c.target);
  }

  // Interactive stage: drag to orbit, optional slow spin, HTML notes pinned to 3D points.
  class Stage {
    constructor(el, model, opts) {
      this.el = el; this.opts = opts || {}; this.az = this.opts.az ?? -2.0; this.el0 = this.opts.el ?? 0.32; this.elv = this.el0;
      this.spin = !!this.opts.spin && !reduce;
      if (!GA.hasGL) { const f = document.createElement("div"); f.className = "fallback"; f.textContent = "This 3D view needs WebGL, which this browser didn’t provide."; el.appendChild(f); return; }
      this.r = new THREE.WebGLRenderer({ antialias: true, alpha: true });
      this.r.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
      this.r.outputEncoding = THREE.sRGBEncoding;
      el.prepend(this.r.domElement);
      const b = build(model, this.opts);
      this.scene = b.scene; this.boxes = b.boxes;
      this.c = camFor(b.u, b.span, 1.6);
      this.notes = (this.opts.notes || []).map(n => { const d = document.createElement("div"); d.className = "note"; d.textContent = n.text; el.appendChild(d); return { el: d, p: new THREE.Vector3().fromArray(n.at) }; });
      this.size();
      this.ro = new ResizeObserver(() => { this.size(); this.draw(); }); this.ro.observe(el);
      let drag = null;
      el.addEventListener("pointerdown", e => { drag = { x: e.clientX, y: e.clientY, az: this.az, el: this.elv }; this.spin = false; el.setPointerCapture(e.pointerId); });
      el.addEventListener("pointermove", e => {
        if (!drag) return;
        this.az = drag.az - (e.clientX - drag.x) * 0.008;
        this.elv = Math.max(-0.35, Math.min(1.35, drag.el + (e.clientY - drag.y) * 0.006));
        this.draw();
      });
      const end = () => { drag = null; };
      el.addEventListener("pointerup", end); el.addEventListener("pointercancel", end);
      el.addEventListener("dblclick", () => { this.az = this.opts.az ?? -2.0; this.elv = this.el0; this.draw(); });
      this.visible = true;
      this.io = new IntersectionObserver(es => { this.visible = es[0].isIntersecting; if (this.visible) this.loop(); }); this.io.observe(el);
      this.draw();
    }
    size() {
      const w = this.el.clientWidth, h = this.el.clientHeight;
      if (!w || !h) return;
      this.r.setSize(w, h, false);
      const a = w / h; this.c.cam.aspect = a;
      const base = this.c.base || (this.c.base = this.c.dist);
      this.c.dist = base * (a < 1.25 ? 1.25 / a : 1) * (this.opts.zoom || 1);
      this.c.cam.updateProjectionMatrix();
    }
    setBoxes(all) { this.boxes.forEach(b => { b.visible = b.userData.bad || all; }); this.draw(); }
    draw() {
      if (!this.r) return;
      place(this.c, this.az, this.elv);
      this.r.render(this.scene, this.c.cam);
      const w = this.el.clientWidth, h = this.el.clientHeight;
      this.notes.forEach(n => {
        const v = n.p.clone().project(this.c.cam);
        n.el.style.left = ((v.x + 1) / 2 * w) + "px"; n.el.style.top = ((1 - v.y) / 2 * h) + "px";
        n.el.style.display = v.z < 1 ? "" : "none";
      });
    }
    loop() {
      if (!this.spin || this.raf) return;
      const step = () => { this.raf = null; if (!this.spin || !this.visible) return; this.az += 0.0022; this.draw(); this.raf = requestAnimationFrame(step); };
      this.raf = requestAnimationFrame(step);
    }
    dispose() {
      this.spin = false; if (this.ro) this.ro.disconnect(); if (this.io) this.io.disconnect();
      if (this.r) { this.r.dispose(); this.r.forceContextLoss && this.r.forceContextLoss(); }
    }
  }
  GA.Stage = Stage;

  // Static thumbnails from one shared offscreen renderer (browsers cap live WebGL contexts at ~16).
  let shared = null;
  GA.thumb = function (model, fail, w, h) {
    if (!GA.hasGL) return null;
    if (!shared) { shared = new THREE.WebGLRenderer({ antialias: true, alpha: true, preserveDrawingBuffer: true }); shared.outputEncoding = THREE.sRGBEncoding; }
    shared.setPixelRatio(1); shared.setSize(w, h, false);
    const b = build(model, { fail, boxes: true });
    const c = camFor(b.u, b.span, w / h);
    place(c, -2.0, 0.32);
    shared.render(b.scene, c.cam);
    const url = shared.domElement.toDataURL("image/png");
    b.scene.traverse(o => { if (o.geometry) o.geometry.dispose(); if (o.material) o.material.dispose(); });
    return url;
  };
})();
