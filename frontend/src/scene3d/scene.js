import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { ROUTE, PARCELS_POS, casaTexture, buildCasa } from './casa.js';
import { RectAreaLightUniformsLib } from 'three/addons/lights/RectAreaLightUniformsLib.js';

const BG = 0xeceff0, ORANGE = 0xe8590c;
const WORLD = 112;

function cv(w, h) { const c = document.createElement('canvas'); c.width = w; c.height = h; return c; }

function filletPath(P, r) {
  const path = new THREE.CurvePath(), V = (p) => new THREE.Vector3(p[0], 0, p[1]);
  let prev = V(P[0]);
  for (let i = 1; i < P.length - 1; i++) {
    const a = V(P[i - 1]), b = V(P[i]), c = V(P[i + 1]);
    const d1 = b.clone().sub(a).normalize(), d2 = c.clone().sub(b).normalize();
    const p1 = b.clone().addScaledVector(d1, -r), p2 = b.clone().addScaledVector(d2, r);
    path.add(new THREE.LineCurve3(prev, p1)); path.add(new THREE.QuadraticBezierCurve3(p1, b, p2)); prev = p2;
  }
  path.add(new THREE.LineCurve3(prev, V(P[P.length - 1]))); return path;
}

function mapTexture(path) {
  const S = 4096, c = cv(S, S), g = c.getContext('2d'), k = S / WORLD;
  const X = x => (x + WORLD / 2) * k, Z = z => (z + WORLD / 2) * k;
  const ASPH = '#3a4249', WALK = '#d2d7d9';
  g.fillStyle = '#e4e8ea'; g.fillRect(0, 0, S, S);
  let s = 11; const r = () => ((s = (s * 1664525 + 1013904223) >>> 0) / 4294967296);
  // îlots : parcs et cours
  for (let i = -3; i < 3; i++) for (let j = -3; j < 3; j++) {
    const x0 = i * 16 + 2, z0 = j * 16 + 2;
    if (r() < 0.16) { g.fillStyle = '#cfe0d3'; g.beginPath(); g.roundRect(X(x0), Z(z0), 12 * k, 12 * k, 1.4 * k); g.fill(); }
  }
  const line = (pts, w, col) => { g.lineJoin = g.lineCap = 'round'; g.strokeStyle = col; g.lineWidth = w * k; g.beginPath(); pts.forEach((p, i) => i ? g.lineTo(X(p.x), Z(p.z)) : g.moveTo(X(p.x), Z(p.z))); g.stroke(); };
  const V = (x, z) => new THREE.Vector3(x, 0, z);
  const grid = [];
  for (let i = -3; i <= 3; i++) { const o = i * 16 - 8; grid.push([V(o, -WORLD / 2), V(o, WORLD / 2)], [V(-WORLD / 2, o), V(WORLD / 2, o)]); }
  const pts = path.getSpacedPoints(700), RW = 6.0;
  grid.forEach(p => line(p, 3.2 + 1.8, WALK)); line(pts, RW + 2.0, WALK);
  grid.forEach(p => line(p, 3.2, ASPH));
  grid.forEach(p => { g.setLineDash([1.4 * k, 1.4 * k]); g.lineCap = 'butt'; line(p, 0.1, '#c9cfd3'); g.setLineDash([]); });
  line(pts, RW, ASPH);
  // lignes de rive continues (blanches) puis voie
  line(pts, RW - 0.5, '#e9edef'); line(pts, RW - 0.66, ASPH);
  // fondu vers la couleur du décor
  const gr = g.createRadialGradient(S / 2, S / 2, S * 0.42, S / 2, S / 2, S * 0.5); gr.addColorStop(0, 'rgba(236,239,240,0)'); gr.addColorStop(1, 'rgba(236,239,240,1)');
  g.fillStyle = gr; g.fillRect(0, 0, S, S);
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 16; return t;
}

function buildCity(route, avoid) {
  const pts = route.getSpacedPoints(400);
  const near = (x, z) => { let m = 1e9; for (const p of pts) { const d = Math.hypot(p.x - x, p.z - z); if (d < m) m = d; } return m; };
  // texture de façade
  const c = cv(128, 128), g = c.getContext('2d');
  g.fillStyle = '#ffffff'; g.fillRect(0, 0, 128, 128);
  const gr = g.createLinearGradient(0, 44, 0, 88); gr.addColorStop(0, '#9fb0bd'); gr.addColorStop(1, '#6f818f');
  g.fillStyle = gr; g.beginPath(); g.roundRect(40, 44, 48, 44, 3); g.fill();
  g.fillStyle = 'rgba(255,255,255,.35)'; g.beginPath(); g.moveTo(40, 88); g.lineTo(60, 44); g.lineTo(72, 44); g.lineTo(52, 88); g.closePath(); g.fill();
  g.fillStyle = 'rgba(0,0,0,.08)'; g.fillRect(0, 124, 128, 4);
  const tex = new THREE.CanvasTexture(c); tex.wrapS = tex.wrapT = THREE.RepeatWrapping; tex.colorSpace = THREE.SRGBColorSpace; tex.anisotropy = 8;
  let s = 5; const r = () => ((s = (s * 1664525 + 1013904223) >>> 0) / 4294967296);
  const tints = [[1, 1, 1], [0.93, 0.95, 0.96], [0.84, 0.87, 0.89], [0.36, 0.4, 0.44], [0.96, 0.62, 0.42]];
  const geos = [];
  for (let i = -3; i <= 3; i++) for (let j = -3; j <= 3; j++) {
    const cx = i * 16, cz = j * 16, n = 1 + Math.floor(r() * 3);
    for (let b = 0; b < n; b++) {
      const w = 3.4 + r() * 3.6, d = 3.4 + r() * 3.6;
      const x = cx + (r() - 0.5) * (11 - w), z = cz + (r() - 0.5) * (11 - d);
      const dist = near(x, z); if (dist - Math.max(w, d) * 0.72 < 5.0) continue; if (avoid && Math.hypot(x - avoid.x, z - avoid.z) < 6.5) continue;
      const far = dist > 30, floors = far ? 2 + Math.floor(r() * 4) : 1 + Math.floor(r() * 2), h = floors * 3.2;
      const t = r(); const tint = tints[far && t > 0.8 ? 3 : t > 0.9 ? 4 : t > 0.55 ? 2 : t > 0.25 ? 1 : 0];
      const geo = new THREE.BoxGeometry(w, h, d); geo.translate(x, h / 2, z);
      const uv = geo.attributes.uv; const dims = [[d, h], [d, h], [0, 0], [0, 0], [w, h], [w, h]];
      for (let f = 0; f < 6; f++) for (let v = 0; v < 4; v++) { const k = f * 4 + v; if (f === 2 || f === 3) uv.setXY(k, 0.02 + uv.getX(k) * 0.02, 0.02 + uv.getY(k) * 0.02); else uv.setXY(k, uv.getX(k) * dims[f][0] / 2.4, uv.getY(k) * dims[f][1] / 3.2); }
      const col = new Float32Array(geo.attributes.position.count * 3); for (let q = 0; q < col.length; q += 3) { col[q] = tint[0]; col[q + 1] = tint[1]; col[q + 2] = tint[2]; }
      geo.setAttribute('color', new THREE.BufferAttribute(col, 3)); geos.push(geo);
    }
  }
  const mesh = new THREE.Mesh(mergeGeometries(geos), new THREE.MeshStandardMaterial({ map: tex, vertexColors: true, roughness: 0.78, metalness: 0 }));
  mesh.castShadow = true; mesh.receiveShadow = true; return mesh;
}

function chevronTexture() {
  const c = cv(256, 64), g = c.getContext('2d');
  g.fillStyle = 'rgba(255,255,255,.95)'; g.lineJoin = 'round';
  for (let i = 0; i < 2; i++) { const x = 20 + i * 128; g.beginPath(); g.moveTo(x, 12); g.lineTo(x + 34, 32); g.lineTo(x, 52); g.lineTo(x + 14, 52); g.lineTo(x + 48, 32); g.lineTo(x + 14, 12); g.closePath(); g.fill(); }
  const t = new THREE.CanvasTexture(c); t.wrapS = THREE.RepeatWrapping; t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 8; return t;
}

function ribbon(path, w, y, n = 500) {
  const pts = path.getSpacedPoints(n), pos = [], uv = [], idx = []; let d = 0;
  for (let i = 0; i <= n; i++) {
    const p = pts[i], q = pts[Math.min(i + 1, n)], o = pts[Math.max(i - 1, 0)], t = q.clone().sub(o).normalize(), nx = new THREE.Vector3(-t.z, 0, t.x);
    if (i) d += pts[i].distanceTo(pts[i - 1]);
    pos.push(p.x + nx.x * w / 2, y, p.z + nx.z * w / 2, p.x - nx.x * w / 2, y, p.z - nx.z * w / 2); uv.push(d, 0, d, 1);
    if (i < n) { const a = i * 2; idx.push(a, a + 1, a + 2, a + 1, a + 3, a + 2); }
  }
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2)); g.setIndex(idx); g.computeVertexNormals(); return { geo: g, length: d };
}

function pinMesh(scale, color, ring) {
  const g = new THREE.Group();
  const m = new THREE.MeshPhysicalMaterial({ color, roughness: 0.28, clearcoat: 1, clearcoatRoughness: 0.08 });
  const pts = []; for (let i = 0; i <= 24; i++) { const a = (i / 24) * Math.PI; pts.push(new THREE.Vector2(Math.sin(a) * 0.62 * (1 - 0.0), -Math.cos(a) * 0.62)); }
  const head = new THREE.Mesh(new THREE.SphereGeometry(0.62, 48, 32), m); head.position.y = 1.55; g.add(head);
  const cone = new THREE.Mesh(new THREE.ConeGeometry(0.5, 1.2, 48), m); cone.rotation.x = Math.PI; cone.position.y = 0.72; g.add(cone);
  const tip = new THREE.Mesh(new THREE.SphereGeometry(0.06, 16, 12), m); tip.position.y = 0.1; g.add(tip);
  const dot = new THREE.Mesh(new THREE.CylinderGeometry(0.26, 0.26, 0.08, 40), new THREE.MeshStandardMaterial({ color: 0xffffff, roughness: 0.4 })); dot.rotation.x = Math.PI / 2; dot.position.set(0, 1.55, 0.58); g.add(dot);
  const dot2 = dot.clone(); dot2.position.z = -0.58; g.add(dot2);
  g.traverse(o => { if (o.isMesh) o.castShadow = true; });
  g.scale.setScalar(scale);
  return g;
}

export async function createScene(canvas, { vanUrl, parcelsUrl, quality = 'high', mode = 'map', opts_preserve = false } = {}) {
  const hq = quality === 'high';
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance', preserveDrawingBuffer: !!opts_preserve });
  renderer.setPixelRatio(hq ? 1 : Math.min(window.devicePixelRatio || 1, 1.5));
  renderer.toneMapping = THREE.ACESFilmicToneMapping; renderer.toneMappingExposure = 0.95; renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFShadowMap;
  RectAreaLightUniformsLib.init();
  const scene = new THREE.Scene(); scene.background = new THREE.Color(BG); scene.fog = new THREE.Fog(BG, 55, 135);
  const pm = new THREE.PMREMGenerator(renderer); scene.environment = pm.fromScene(new RoomEnvironment(), 0.04).texture; scene.environmentIntensity = 0.7;
  const cam = new THREE.PerspectiveCamera(28, 1, 0.5, 400);

  // lumières studio
  const sun = new THREE.DirectionalLight(0xfff3e6, 1.9); sun.castShadow = true;
  const sm = hq ? 4096 : 2048; sun.shadow.mapSize.set(sm, sm); sun.shadow.radius = hq ? 5 : 3; sun.shadow.blurSamples = 16; sun.shadow.bias = -0.0003; sun.shadow.normalBias = 0.03;
  const sc = sun.shadow.camera; sc.left = -15; sc.right = 15; sc.top = 15; sc.bottom = -15; sc.near = 1; sc.far = 70; scene.add(sun, sun.target);
  const key = new THREE.RectAreaLight(0xffffff, 5, 12, 5); const rim = new THREE.RectAreaLight(0xffd7bd, 4, 10, 3); scene.add(key, rim);
  scene.add(new THREE.HemisphereLight(0xffffff, 0xcfd5d9, 0.32));

  // sol
  const route = filletPath(ROUTE, 4.6), L = route.getLength();
  const ground = new THREE.Mesh(new THREE.PlaneGeometry(WORLD, WORLD), mode === 'map' ? new THREE.MeshStandardMaterial({ map: casaTexture(WORLD), roughness: 0.94, metalness: 0 }) : new THREE.MeshStandardMaterial({ color: BG, roughness: 0.98 }));
  ground.rotation.x = -Math.PI / 2; ground.receiveShadow = true; scene.add(ground);
  
  const floorBig = new THREE.Mesh(new THREE.PlaneGeometry(600, 600), new THREE.MeshBasicMaterial({ color: BG })); floorBig.rotation.x = -Math.PI / 2; floorBig.position.y = -0.02; scene.add(floorBig);

  // itinéraire GPS
  const anim = {};
  if (mode === 'map') {
    const glow = ribbon(route, 1.5, 0.04), core = ribbon(route, 0.62, 0.06), dash = ribbon(route, 0.4, 0.075);
    const mg = new THREE.Mesh(glow.geo, new THREE.MeshBasicMaterial({ color: ORANGE, transparent: true, opacity: 0.07, depthWrite: false, side: THREE.DoubleSide })); mg.renderOrder = 1;
    const mc = new THREE.Mesh(core.geo, new THREE.MeshStandardMaterial({ color: ORANGE, emissive: ORANGE, emissiveIntensity: 0.55, roughness: 0.4, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -2, side: THREE.DoubleSide })); mc.renderOrder = 2;
    const ct = chevronTexture(); ct.repeat.set(1 / 4.2, 1); ct.repeat.x = 1 / 4.2; ct.offset.x = 0;
    const dashGeo = dash.geo; { const u = dashGeo.attributes.uv; for (let i = 0; i < u.count; i++) u.setX(i, u.getX(i) / 64); ct.repeat.set(64 / 4.2, 1); }
    const md = new THREE.Mesh(dashGeo, new THREE.MeshBasicMaterial({ map: ct, transparent: true, depthWrite: false, side: THREE.DoubleSide })); md.renderOrder = 3;
    scene.add(mg, mc, md); anim.chev = ct;
  }

  // modèles
  const loader = new GLTFLoader();
  const [vanG, parG] = await Promise.all([loader.loadAsync(vanUrl), loader.loadAsync(parcelsUrl)]);
  const maxAniso = renderer.capabilities.getMaxAnisotropy();
  for (const root of [vanG.scene, parG.scene]) root.traverse(o => { if (o.isMesh && o.material) for (const k of ['map', 'normalMap', 'roughnessMap', 'metalnessMap', 'emissiveMap']) { const t = o.material[k]; if (t) { t.anisotropy = maxAniso; t.generateMipmaps = true; t.minFilter = THREE.LinearMipmapLinearFilter; t.needsUpdate = true; } } });
  const van = vanG.scene; van.traverse(o => { if (o.isMesh) { o.castShadow = true; o.receiveShadow = true; if (o.material && o.material.envMapIntensity !== undefined) o.material.envMapIntensity = 1.0; } });
  const vanRoot = new THREE.Group(); vanRoot.add(van); scene.add(vanRoot);
  const wheels = {}; van.traverse(o => { if (o.name && o.name.startsWith('wheel_')) wheels[o.name.slice(6)] = o; });
  const spinOf = {}; for (const k of Object.keys(wheels)) { let sp = null; wheels[k].children.forEach(c => { if (!sp && c.name && c.name.startsWith('spin')) sp = c; }); spinOf[k] = sp; }
  const blob = (() => { const c = cv(256, 128), g = c.getContext('2d'); const gr = g.createRadialGradient(128, 64, 8, 128, 64, 120); gr.addColorStop(0, 'rgba(10,14,18,.5)'); gr.addColorStop(.55, 'rgba(10,14,18,.2)'); gr.addColorStop(1, 'rgba(10,14,18,0)'); g.fillStyle = gr; g.fillRect(0, 0, 256, 128); const t = new THREE.CanvasTexture(c); const m = new THREE.Mesh(new THREE.PlaneGeometry(8.4, 4.0), new THREE.MeshBasicMaterial({ map: t, transparent: true, depthWrite: false })); m.rotation.x = -Math.PI / 2; m.position.y = 0.012; return m; })();
  vanRoot.add(blob);

  const parcels = parG.scene; parcels.scale.setScalar(2.2); parcels.traverse(o => { if (o.isMesh) { o.castShadow = true; o.receiveShadow = true; } });
  let casa = null;
  const dest = route.getPointAt(1); const parcelsRoot = new THREE.Group(); parcelsRoot.add(parcels); parcelsRoot.position.copy(PARCELS_POS); parcelsRoot.rotation.y = 0.5; if (mode === 'map') { scene.add(parcelsRoot); casa = buildCasa(scene, { hq }); }
  const pbl = blob.clone(); pbl.scale.set(0.42, 0.55, 1); pbl.position.set(parcelsRoot.position.x, 0.012, parcelsRoot.position.z); if (mode === 'map') scene.add(pbl);

  // épingles
  const pins = [];
  if (mode === 'map') {
    const p1 = route.getPointAt(1);
    const ps = pinMesh(1.0, 0x2a3037); const p2 = route.getPointAt(0.56); ps.position.set(p2.x - 2.0, 0, -1.2); scene.add(ps); pins.push({ m: ps, ph: 1.7 });
    anim.dest = p1;
  }

  const SPIN_VISUAL = 0.55; // rotation visuelle réduite : évite l'effet « roue de chariot » (sens inversé / arrêt apparent) à 30-60 images/s
  const speed = 6.0, tmp = new THREE.Vector3(), up = new THREE.Vector3(0, 1, 0);
  function place(u) {
    u = Math.min(Math.max(u, 0), 0.999);
    const p = route.getPointAt(u), t = route.getTangentAt(u), t2 = route.getTangentAt(Math.min(u + 0.012, 0.999));
    vanRoot.position.set(p.x, 0, p.z); vanRoot.rotation.y = Math.atan2(-t.z, t.x);
    const steer = Math.max(-0.5, Math.min(0.5, Math.atan2(t.x * t2.z - t.z * t2.x, t.x * t2.x + t.z * t2.z) * 7));
    if (wheels.FL) { wheels.FL.rotation.y = steer; wheels.FR.rotation.y = Math.PI + steer; }
    return { p, t };
  }
  const roll = {};
  function update(time) {
    const loop = (L / speed) + 2; const tt = time % loop; const u = Math.min(tt * speed / L, 0.955);
    const { p, t } = place(u); const dist = Math.min(tt * speed, L * 0.955);
    for (const k of Object.keys(wheels)) { const sp = spinOf[k]; if (sp) sp.rotation.z = (k.endsWith('L') ? -1 : 1) * dist * SPIN_VISUAL / 0.37; }
    if (anim.chev) anim.chev.offset.x = -(time * 1.1) % 1;
    if (anim.ring) { const k = (time * 0.7) % 1; anim.ring.scale.setScalar(1 + k * 3.2); anim.ring.material.opacity = 0.42 * (1 - k); }
    if (casa) casa.update(time);
    pins.forEach(o => { o.m.position.y = 0.18 + Math.sin(time * 2.2 + o.ph) * 0.1; });
    sun.target.position.set(p.x, 0, p.z); sun.position.set(p.x - 7, 15, p.z + 9);
    key.position.set(p.x - 3, 8.5, p.z + 8); key.lookAt(p.x, 1, p.z);
    rim.position.set(p.x + 6, 3, p.z - 8); rim.lookAt(p.x, 1.2, p.z);
    return { p, t, u, tt, loop };
  }

  const views = {
    hero: (s, time) => { cam.fov = 24; cam.position.set(s.p.x + 7.8, 4.6, s.p.z + 13.2); cam.lookAt(s.p.x + 0.2, 0.9, s.p.z - 3.2); },
    van: (s) => { cam.fov = 24; cam.position.set(s.p.x + 7.2, 3.2, s.p.z + 11.5); cam.lookAt(s.p.x, 1.15, s.p.z); },
    mob: (s) => { cam.fov = 32; cam.position.set(15, 15, 25); cam.lookAt(3, 0, -4); },
    wide: (s) => { cam.fov = 30; cam.position.set(24, 20, 36); cam.lookAt(-2, 0, 4); },
    parcels: (s) => { cam.fov = 22; const q = parcelsRoot.position; cam.position.set(q.x + 3.4, 2.6, q.z + 7.2); cam.lookAt(q.x, 0.9, q.z); },
    rear: (s) => { cam.fov = 24; cam.position.set(s.p.x - 8.2, 2.9, s.p.z + 9.4); cam.lookAt(s.p.x - 0.5, 1.2, s.p.z); },
    cine: (s, time) => { const a = 0.75 + time * 0.035; cam.fov = 28; const R = 19; cam.position.set(s.p.x + Math.cos(a) * R * 0.72, 6.2 + Math.sin(time * 0.3) * 0.3, s.p.z + Math.sin(a) * R); cam.lookAt(s.p.x + s.t.x * 0.8, 1.5, s.p.z + s.t.z * 0.8); },
    side: (s) => { cam.fov = 20; cam.position.set(s.p.x - 0.6, 1.9, s.p.z + 11.5); cam.lookAt(s.p.x - 0.6, 1.4, s.p.z); },
    follow: (s) => { cam.fov = 30; const yaw = vanRoot.rotation.y; cam.position.set(s.p.x + 7, 5.2, s.p.z + 13); cam.lookAt(s.p.x + s.t.x * 4, 0.9, s.p.z + s.t.z * 4); }
  };

  function setSize(w, h) { renderer.setSize(w, h, false); cam.aspect = w / h; cam.updateProjectionMatrix(); }
  function render(time, view = 'hero', fixedU) {
    let s;
    if (fixedU !== undefined) { const { p, t } = place(fixedU); const dist = fixedU * L; s = { p, t, u: fixedU, tt: 0, loop: 1 }; for (const k of Object.keys(wheels)) { const sp = spinOf[k]; if (sp) sp.rotation.z = (k.endsWith('L') ? -1 : 1) * dist * SPIN_VISUAL / 0.37; } update_lights(p); if (casa) casa.update(time); if (anim.chev) anim.chev.offset.x = -(time * 1.1) % 1; pins.forEach(o => { o.m.position.y = 0.18 + Math.sin(time * 2.2 + o.ph) * 0.1; }); if (anim.ring) { const k = (time * 0.7) % 1; anim.ring.scale.setScalar(1 + k * 3.2); anim.ring.material.opacity = 0.42 * (1 - k); } }
    else s = update(time);
    (views[view] || views.hero)(s, time); if (cam.aspect < 1.15) { const k = Math.min(2.3, 1.15 / cam.aspect); cam.fov = THREE.MathUtils.radToDeg(2 * Math.atan(Math.tan(THREE.MathUtils.degToRad(cam.fov / 2)) * k)); } cam.updateProjectionMatrix(); renderer.render(scene, cam); return s;
  }
  function update_lights(p) { sun.target.position.set(p.x, 0, p.z); sun.position.set(p.x - 7, 15, p.z + 9); key.position.set(p.x - 3, 8.5, p.z + 8); key.lookAt(p.x, 1, p.z); rim.position.set(p.x + 6, 3, p.z - 8); rim.lookAt(p.x, 1.2, p.z); }
  return { renderer, scene, cam, render, setSize, route, length: L, van: vanRoot };
}
