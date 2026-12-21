// Avenue de Casablanca : boulevard à terre-plein planté de palmiers, immeubles blancs à balcons,
// parc en bordure, circulation (petits taxis rouges). Tout est modélisé ici, sans ressource externe.
import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';

// Voie de droite de l'avenue (roulage à droite), puis virage à droite dans la rue qui mène au parc.
export const ROUTE = [[-44, -5.1], [10.4, -5.1], [10.4, 24]];
export const PARCELS_POS = new THREE.Vector3(15.7, 0, 20.5);
const SIDE = { x0: 8.8, x1: 15.2 };               // rue perpendiculaire (vers le parc)
const GAPS = [[-29.4, -22.6], [26.6, 33.4]];       // rues entre les immeubles du nord

function cv(w, h) { const c = document.createElement('canvas'); c.width = w; c.height = h; return c; }
function rngf(seed) { let s = seed; return () => ((s = (s * 1664525 + 1013904223) >>> 0) / 4294967296); }

/* ---------- sol : chaussées, trottoirs, terre-plein, marquages ---------- */
export function casaTexture(WORLD) {
  const S = 4096, c = cv(S, S), g = c.getContext('2d'), k = S / WORLD, H = WORLD / 2;
  const X = x => (x + H) * k, Z = z => (z + H) * k;
  const rect = (x0, z0, x1, z1, col) => { g.fillStyle = col; g.fillRect(X(x0), Z(z0), (x1 - x0) * k, (z1 - z0) * k); };
  const ASPH = '#3b4248', WALK = '#c4bfb2', WALK2 = '#cfcabd', LAWN = '#86b06c';
  rect(-H, -H, H, H, '#d9d5c9');
  rect(-H, -H, H, -19.6, '#d0ccc0');                       // parcelles nord
  rect(-H, 30, H, H, '#d0ccc0');                            // parcelles sud (fond)
  rect(-H, 3.6, H, 30, LAWN);                               // parc
  rect(-H, -19.6, H, -16.5, WALK);                          // trottoir nord
  rect(-H, -3.5, H, 3.6, WALK);                             // trottoir / promenade sud
  g.fillStyle = 'rgba(255,255,255,.08)'; for (let x = -H; x < H; x += 6) g.fillRect(X(x), Z(3.6), 3 * k, 26.4 * k);
  // allées du parc
  g.strokeStyle = '#e3dfd3'; g.lineWidth = 1.6 * k; g.lineCap = 'round'; g.beginPath(); g.moveTo(X(-40), Z(8)); g.bezierCurveTo(X(-24), Z(14), X(-14), Z(8), X(0), Z(12)); g.bezierCurveTo(X(2), Z(13), X(3), Z(17), X(3.5), Z(21)); g.stroke();
  g.beginPath(); g.moveTo(X(21), Z(5)); g.bezierCurveTo(X(30), Z(10), X(40), Z(9), X(52), Z(14)); g.stroke();
  // rues transversales
  const street = (x0, x1, z0, z1) => { rect(x0 - 3, z0, x0, z1, WALK); rect(x1, z0, x1 + 3, z1, WALK); rect(x0, z0, x1, z1, ASPH); };
  street(SIDE.x0, SIDE.x1, -3.5, 28);
  GAPS.forEach(([a, b]) => street(a, b, -36, -16.5));
  // placette d'arrivée
  rect(SIDE.x0 - 3, 28, SIDE.x1 + 3, 36, WALK2);
  rect(0.4, 16.8, 5.8, 25.4, WALK2);                        // dalle pour les colis
  // avenue
  rect(-H, -16.5, H, -3.5, ASPH);
  // terre-plein central planté
  rect(-H, -11.1, H, -8.9, '#e7e4dc'); rect(-H, -10.9, H, -9.1, '#a9c095');
  g.fillStyle = 'rgba(70,100,60,.18)'; for (let x = -H; x < H; x += 1.3) g.fillRect(X(x), Z(-10.9), 0.5 * k, 1.8 * k);
  // joints de dalles des trottoirs
  g.strokeStyle = 'rgba(60,55,45,.07)'; g.lineWidth = 0.03 * k;
  [[-19.6, -16.5], [-3.5, 3.6]].forEach(([z0, z1]) => { for (let x = -H; x < H; x += 1.2) { g.beginPath(); g.moveTo(X(x), Z(z0)); g.lineTo(X(x), Z(z1)); g.stroke(); } for (let z = z0; z <= z1; z += 1.2) { g.beginPath(); g.moveTo(X(-H), Z(z)); g.lineTo(X(H), Z(z)); g.stroke(); } });
  // bordures
  rect(-H, -16.62, H, -16.5, '#efece5'); rect(-H, -3.5, H, -3.38, '#efece5');
  // marquage
  const W = '#f3f3f0';
  const hline = (z, w, dash, x0 = -H, x1 = H) => { g.strokeStyle = W; g.lineWidth = w * k; g.setLineDash(dash ? [2.4 * k, 3.4 * k] : []); g.beginPath(); g.moveTo(X(x0), Z(z)); g.lineTo(X(x1), Z(z)); g.stroke(); g.setLineDash([]); };
  hline(-15.95, 0.14); hline(-3.98, 0.14); hline(-11.35, 0.14); hline(-8.65, 0.14);
  hline(-13.8, 0.12, true); hline(-6.2, 0.12, true);
  const vline = (x, w, dash, z0, z1) => { g.strokeStyle = W; g.lineWidth = w * k; g.setLineDash(dash ? [2.2 * k, 3.0 * k] : []); g.beginPath(); g.moveTo(X(x), Z(z0)); g.lineTo(X(x), Z(z1)); g.stroke(); g.setLineDash([]); };
  vline(12, 0.12, true, -3.5, 28); vline(SIDE.x0 + 0.4, 0.12, false, -3.5, 28); vline(SIDE.x1 - 0.4, 0.12, false, -3.5, 28);
  GAPS.forEach(([a, b]) => { const m = (a + b) / 2; vline(m, 0.12, true, -36, -16.5); vline(a + 0.4, 0.12, false, -36, -16.5); vline(b - 0.4, 0.12, false, -36, -16.5); });
  // passages piétons
  g.fillStyle = W;
  for (let x = SIDE.x0 + 0.3; x < SIDE.x1 - 0.2; x += 0.9) g.fillRect(X(x), Z(-2.9), 0.5 * k, 1.5 * k);
  for (let z = -16.2; z < -3.8; z += 0.95) { if (z > -11.4 && z < -8.6) continue; g.fillRect(X(-13.8), Z(z), 3 * k, 0.5 * k); }
  g.fillRect(X(SIDE.x0 + 0.4), Z(-3.9), (SIDE.x1 - SIDE.x0 - 0.8) * k, 0.3 * k);   // ligne d'arrêt
  // fondu vers le décor
  const gr = g.createRadialGradient(S / 2, S / 2, S * 0.43, S / 2, S / 2, S * 0.5); gr.addColorStop(0, 'rgba(236,239,240,0)'); gr.addColorStop(1, 'rgba(236,239,240,1)');
  g.fillStyle = gr; g.fillRect(0, 0, S, S);
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 16; return t;
}

/* ---------- palmier (tronc annelé + palmes arquées) ---------- */
function palmGeometry() {
  const r = rngf(9), parts = [];
  const trunk = new THREE.CylinderGeometry(0.14, 0.25, 6.4, 8, 10, true); trunk.translate(0, 3.2, 0);
  { const p = trunk.attributes.position, col = new Float32Array(p.count * 3);
    for (let i = 0; i < p.count; i++) { const y = p.getY(i), b = y / 6.4; p.setX(i, p.getX(i) + b * b * 0.5); const m = 0.82 + 0.18 * Math.sin(y * 26); col[i * 3] = 0.26 * m; col[i * 3 + 1] = 0.17 * m; col[i * 3 + 2] = 0.1 * m; }
    trunk.setAttribute('color', new THREE.BufferAttribute(col, 3)); trunk.deleteAttribute('uv'); parts.push((trunk.index ? trunk.toNonIndexed() : trunk)); }
  const nF = 13, nT = 9;
  for (let f = 0; f < nF; f++) {
    const ang = f / nF * Math.PI * 2 + r() * 0.3, Lf = 3.0 + r() * 0.9, a0 = 0.5 + r() * 0.45, droop = 1.6 + r() * 1.0;
    const pos = [], col = [], idx = [];
    for (let j = 0; j <= nT; j++) {
      const t = j / nT, rr = Lf * t * Math.cos(a0), hh = Lf * t * Math.sin(a0) - droop * t * t * t * 1.2 - droop * 0.3 * t * t, w = 0.55 * Math.sin(Math.PI * Math.pow(Math.max(t, 0.02), 0.55)) + 0.04;
      for (const s of [-1, 0, 1]) {
        const lx = rr, ly = hh - Math.abs(s) * w * 0.33, lz = s * w;
        pos.push(0.5 + lx * Math.cos(ang) - lz * Math.sin(ang), 6.4 + ly, lx * Math.sin(ang) + lz * Math.cos(ang));
        const m = 0.78 + t * 0.35; col.push(0.075 * m, 0.2 * m, 0.06 * m);
      }
    }
    for (let j = 0; j < nT; j++) for (let q = 0; q < 2; q++) { const a = j * 3 + q, b = a + 1, c = a + 3, d = a + 4; idx.push(a, c, b, b, c, d); }
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setAttribute('color', new THREE.Float32BufferAttribute(col, 3)); g.setIndex(idx); g.computeVertexNormals(); parts.push((g.index ? g.toNonIndexed() : g));
  }
  return mergeGeometries(parts);
}

function lampGeometry() {
  const col = (g, c) => { const n = g.attributes.position.count, a = new Float32Array(n * 3); for (let i = 0; i < n; i++) { a[i * 3] = c[0]; a[i * 3 + 1] = c[1]; a[i * 3 + 2] = c[2]; } g.setAttribute('color', new THREE.BufferAttribute(a, 3)); return g; };
  const pole = col(new THREE.CylinderGeometry(0.06, 0.1, 6.6, 8).translate(0, 3.3, 0), [0.2, 0.23, 0.26]);
  const arm = col(new THREE.BoxGeometry(1.8, 0.07, 0.07).translate(0.9, 6.55, 0), [0.2, 0.23, 0.26]);
  const head = col(new THREE.BoxGeometry(0.8, 0.1, 0.3).translate(1.75, 6.5, 0), [0.92, 0.9, 0.82]);
  return mergeGeometries([pole, arm, head].map(g => (g.index ? g.toNonIndexed() : g)));
}

/* ---------- façades ---------- */
function facadeTexture(kind) {
  const c = cv(256, 256), g = c.getContext('2d');
  g.fillStyle = '#ffffff'; g.fillRect(0, 0, 256, 256);
  if (kind === 'floor') {
    // fenêtre-porte, garde-corps en fer forgé, dalle de balcon
    const gr = g.createLinearGradient(0, 40, 0, 210); gr.addColorStop(0, '#6d7f8c'); gr.addColorStop(1, '#33424d');
    g.fillStyle = '#ece9e1'; g.fillRect(76, 34, 104, 180);
    g.fillStyle = gr; g.fillRect(84, 42, 88, 164);
    g.fillStyle = 'rgba(255,255,255,.22)'; g.beginPath(); g.moveTo(84, 206); g.lineTo(118, 42); g.lineTo(136, 42); g.lineTo(102, 206); g.fill();
    g.fillStyle = '#ece9e1'; g.fillRect(126, 42, 4, 164); g.fillRect(84, 112, 88, 4);
    g.fillStyle = '#e4e0d7'; g.fillRect(0, 216, 256, 22); g.fillStyle = 'rgba(80,70,55,.25)'; g.fillRect(0, 238, 256, 5);
    g.strokeStyle = '#4b5359'; g.lineWidth = 3; for (let x = 52; x <= 204; x += 10) { g.beginPath(); g.moveTo(x, 172); g.lineTo(x, 216); g.stroke(); }
    g.beginPath(); g.moveTo(52, 172); g.lineTo(204, 172); g.stroke();
    g.fillStyle = 'rgba(60,50,40,.05)'; g.fillRect(0, 0, 14, 256);
  } else {
    // rez-de-chaussée : vitrines et enseigne
    g.fillStyle = '#efece4'; g.fillRect(0, 0, 256, 256);
    g.fillStyle = '#d6d1c6'; g.fillRect(0, 26, 256, 44);
    g.fillStyle = 'rgba(40,45,50,.55)'; for (let i = 0; i < 3; i++) g.fillRect(34 + i * 62, 42, 46, 10);
    const gr = g.createLinearGradient(0, 84, 0, 244); gr.addColorStop(0, '#53656f'); gr.addColorStop(1, '#2d3a43');
    g.fillStyle = gr; g.fillRect(34, 84, 188, 160);
    g.fillStyle = 'rgba(255,255,255,.2)'; g.beginPath(); g.moveTo(34, 244); g.lineTo(88, 84); g.lineTo(116, 84); g.lineTo(62, 244); g.fill();
    g.fillStyle = '#efece4'; g.fillRect(126, 84, 5, 160);
    g.fillStyle = '#c8c3b8'; g.fillRect(0, 244, 256, 12);
  }
  const t = new THREE.CanvasTexture(c); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 8; return t;
}

function boxWithUV(w, h, d, x, y, z, uScale, vScale, tint) {
  const geo = new THREE.BoxGeometry(w, h, d); geo.translate(x, y, z);
  const uv = geo.attributes.uv, dims = [d, d, 0, 0, w, w];
  for (let f = 0; f < 6; f++) for (let v = 0; v < 4; v++) { const q = f * 4 + v; if (f === 2 || f === 3) uv.setXY(q, 0.02 + uv.getX(q) * 0.02, 0.02 + uv.getY(q) * 0.02); else uv.setXY(q, uv.getX(q) * dims[f] / uScale, uv.getY(q) * vScale); }
  const col = new Float32Array(geo.attributes.position.count * 3); for (let i = 0; i < col.length; i += 3) { col[i] = tint[0]; col[i + 1] = tint[1]; col[i + 2] = tint[2]; }
  geo.setAttribute('color', new THREE.BufferAttribute(col, 3)); return geo;
}

function buildingRow(r, zFront, dir, xMin, xMax, fMin, fMax, upper, ground, trim) {
  const tints = [[1, 1, 1], [1, 0.97, 0.9], [0.97, 0.92, 0.82], [0.93, 0.94, 0.95], [1, 0.95, 0.86]];
  let x = xMin;
  while (x < xMax) {
    const gap = GAPS.find(([a, b]) => x + 6 > a && x < b); if (gap && dir < 0) { x = gap[1] + 0.2; continue; }
    const w = 8 + r() * 9, d = 11 + r() * 5, fl = fMin + Math.floor(r() * (fMax - fMin + 1)), tint = tints[Math.floor(r() * tints.length)];
    if (dir < 0 && GAPS.some(([a, b]) => x < b && x + w > a)) { const g2 = GAPS.find(([a, b]) => x < b && x + w > a); if (x < g2[0] - 4) { /* tronque avant la rue */ const ww = g2[0] - 0.2 - x; if (ww > 4) addB(ww); x = g2[1] + 0.2; continue; } x = g2[1] + 0.2; continue; }
    addB(w); x += w + 0.15;
    function addB(ww) {
      const zc = zFront + dir * d / 2, gh = 4.2, uh = fl * 3.2;
      ground.push(boxWithUV(ww, gh, d, x + ww / 2, gh / 2, zc, 3.6, gh / 3.6, [1, 1, 1]));
      upper.push(boxWithUV(ww - 0.04, uh, d - 0.04, x + ww / 2, gh + uh / 2, zc, 3.6, fl, tint));
      const cx = x + ww / 2, top = gh + uh, cr = [0.93 * tint[0], 0.91 * tint[1], 0.87 * tint[2]];
      trim.push(boxWithUV(ww + 0.5, 0.22, d + 0.3, cx, gh + 0.11, zc, 1, 1, [0.88, 0.86, 0.82]));
      trim.push(boxWithUV(ww + 0.45, 0.42, d + 0.35, cx, top + 0.21, zc, 1, 1, cr));
      trim.push(boxWithUV(ww - 0.2, 0.5, d - 0.2, cx, top + 0.67, zc, 1, 1, [0.9 * tint[0], 0.9 * tint[1], 0.88 * tint[2]]));
      const nb = 1 + Math.floor(r() * 2);
      for (let k = 0; k < nb; k++) { const bw = 1.1 + r() * 1.4, bd = 1.0 + r() * 1.2, bh = 0.7 + r() * 0.9; trim.push(boxWithUV(bw, bh, bd, x + 1.2 + r() * Math.max(0.5, ww - 2.4), top + 0.92 + bh / 2, zc + dir * (r() - 0.3) * (d / 3), 1, 1, [0.62, 0.64, 0.66])); }
      for (let fi = 1; fi < fl; fi++) trim.push(boxWithUV(ww + 0.1, 0.1, d + 0.1, cx, gh + fi * 3.2, zc, 1, 1, [0.93, 0.92, 0.9]));
    }
  }
}

/* ---------- voitures ---------- */
function carGeometries() {
  const lower = new RoundedBoxGeometry(4.1, 0.74, 1.72, 4, 0.26); lower.translate(0, 0.64, 0);
  const sh = new THREE.Shape(); sh.moveTo(-1.35, 0.98); sh.lineTo(1.0, 0.98); sh.lineTo(0.5, 1.56); sh.lineTo(-0.95, 1.56); sh.closePath();
  const cabin = new THREE.ExtrudeGeometry(sh, { depth: 1.46, bevelEnabled: true, bevelThickness: 0.06, bevelSize: 0.06, bevelSegments: 2 }); cabin.translate(0, 0, -0.73);
  const roof = new RoundedBoxGeometry(1.5, 0.1, 1.5, 3, 0.04); roof.translate(-0.22, 1.63, 0);
  const bodyG = mergeGeometries([lower, roof].map(g => { g.deleteAttribute('uv'); return (g.index ? g.toNonIndexed() : g); }));
  const glass = cabin; glass.deleteAttribute('uv');
  const wheels = []; for (const x of [-1.25, 1.3]) for (const z of [-0.8, 0.8]) { const w = new THREE.CylinderGeometry(0.34, 0.34, 0.26, 16); w.rotateX(Math.PI / 2); w.translate(x, 0.34, z); wheels.push(w); }
  const sign = new THREE.BoxGeometry(0.4, 0.14, 0.2); sign.translate(-0.2, 1.74, 0);
  const dark = []; const add = (arr, w, h, d, x, y, z, col) => { const g = new RoundedBoxGeometry(w, h, d, 2, Math.min(w, h, d) * 0.3); g.translate(x, y, z); g.deleteAttribute('uv'); const n = (g.index ? g.toNonIndexed() : g); const cc = new Float32Array(n.attributes.position.count * 3); for (let i = 0; i < cc.length; i += 3) { cc[i] = col[0]; cc[i + 1] = col[1]; cc[i + 2] = col[2]; } n.setAttribute('color', new THREE.BufferAttribute(cc, 3)); arr.push(n); };
  const lights = [];
  add(lights, 0.07, 0.15, 0.34, 2.04, 0.86, 0.56, [1, 0.95, 0.8]); add(lights, 0.07, 0.15, 0.34, 2.04, 0.86, -0.56, [1, 0.95, 0.8]);
  add(lights, 0.07, 0.14, 0.36, -2.04, 0.86, 0.56, [0.9, 0.05, 0.04]); add(lights, 0.07, 0.14, 0.36, -2.04, 0.86, -0.56, [0.9, 0.05, 0.04]);
  add(lights, 0.04, 0.14, 0.4, 2.06, 0.52, 0, [0.9, 0.9, 0.88]); add(lights, 0.04, 0.14, 0.4, -2.06, 0.52, 0, [0.9, 0.9, 0.88]);
  for (const x of [-1.25, 1.3]) for (const z of [-0.94, 0.94]) { const h = new THREE.CylinderGeometry(0.2, 0.2, 0.03, 14); h.rotateX(Math.PI / 2); h.translate(x, 0.34, z); h.deleteAttribute('uv'); const n = (h.index ? h.toNonIndexed() : h); const cc = new Float32Array(n.attributes.position.count * 3).fill(0.62); n.setAttribute('color', new THREE.BufferAttribute(cc, 3)); lights.push(n); }
  const bump = new RoundedBoxGeometry(0.16, 0.2, 1.62, 2, 0.05); bump.translate(2.04, 0.34, 0); bump.deleteAttribute('uv'); const bump2 = bump.clone(); bump2.translate(-4.08, 0, 0);
  const mir = new RoundedBoxGeometry(0.12, 0.12, 0.2, 2, 0.04); mir.translate(0.62, 1.12, 0.93); mir.deleteAttribute('uv'); const mir2 = mir.clone(); mir2.translate(0, 0, -1.86);
  const skirt = new RoundedBoxGeometry(2.3, 0.1, 1.78, 2, 0.04); skirt.translate(0, 0.3, 0); skirt.deleteAttribute('uv');
  const wheelsAll = mergeGeometries([...wheels.map(w => w.toNonIndexed ? (w.index ? (w.index ? w.toNonIndexed() : w) : w) : w), (bump.index ? bump.toNonIndexed() : bump), (bump2.index ? bump2.toNonIndexed() : bump2), (mir.index ? mir.toNonIndexed() : mir), (mir2.index ? mir2.toNonIndexed() : mir2), (skirt.index ? skirt.toNonIndexed() : skirt)].map(g => { g.deleteAttribute('uv'); return g; }));
  return { bodyG, glass, wheelsG: wheelsAll, sign, lightsG: mergeGeometries(lights) };
}

export function buildCasa(scene, { hq = true } = {}) {
  const r = rngf(21), root = new THREE.Group(); scene.add(root);
  const M = new THREE.Matrix4(), Q = new THREE.Quaternion(), P = new THREE.Vector3(), S = new THREE.Vector3(), E = new THREE.Euler();
  const mat = (x, y, z, ry = 0, s = 1) => { Q.setFromEuler(E.set(0, ry, 0)); return M.compose(P.set(x, y, z), Q, S.set(s, s, s)).clone(); };
  const instanced = (geo, material, list, shadow = true) => { const m = new THREE.InstancedMesh(geo, material, list.length); list.forEach((mm, i) => m.setMatrixAt(i, mm)); m.castShadow = shadow; m.receiveShadow = true; m.instanceMatrix.needsUpdate = true; root.add(m); return m; };

  // palmiers
  const palms = [];
  for (let x = -54; x <= 54; x += 5.6) palms.push(mat(x + r() * 0.6, 0, -10 + (r() - 0.5) * 0.3, r() * 6.28, 0.95 + r() * 0.25));
  for (let x = -52; x <= 52; x += 7.2) { palms.push(mat(x, 0, -18.1, r() * 6.28, 0.85 + r() * 0.2)); }
  for (let i = 0; i < 16; i++) { const x = -50 + r() * 100, z = 14 + r() * 16; if (x > 3 && x < 21) continue; if (Math.hypot(x - PARCELS_POS.x, z - PARCELS_POS.z) < 6) continue; palms.push(mat(x, 0, z, r() * 6.28, 0.9 + r() * 0.3)); }
  const palmMat = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.85, side: THREE.DoubleSide });
  instanced(palmGeometry(), palmMat, palms);

  // arbustes et haies
  const shrubs = []; for (let i = 0; i < 70; i++) { const x = -52 + r() * 104, z = 5 + r() * 25; if (x > 3 && x < 19) continue; if (Math.hypot(x - PARCELS_POS.x, z - PARCELS_POS.z) < 5) continue; shrubs.push(mat(x, 0.3, z, 0, 0.55 + r() * 0.7)); }
  { const sg = new THREE.IcosahedronGeometry(1, 2); sg.scale(1, 0.62, 1); const m = new THREE.MeshStandardMaterial({ color: 0x7fa36a, roughness: 0.95, flatShading: false }); instanced(sg, m, shrubs); }

  // lampadaires
  const lamps = [];
  for (let x = -52; x <= 52; x += 14) { lamps.push(mat(x, 0, -17.2, -Math.PI / 2)); }
  instanced(lampGeometry(), new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.5, metalness: 0.4 }), lamps);

  // immeubles
  const upper = [], ground = [], trim = [], rr = rngf(77);
  buildingRow(rr, -22, -1, -64, 64, 5, 9, upper, ground, trim);
  buildingRow(rr, 40, 1, -64, 64, 2, 5, upper, ground, trim);
  const mk = (geos, tex) => { const m = new THREE.Mesh(mergeGeometries(geos), new THREE.MeshStandardMaterial({ map: tex, vertexColors: true, roughness: 0.82, metalness: 0 })); m.castShadow = true; m.receiveShadow = true; root.add(m); return m; };
  mk(upper, facadeTexture('floor')); mk(ground, facadeTexture('shop')); mk(trim, null);

  // circulation
  const { bodyG, glass, wheelsG, sign, lightsG } = carGeometries();
  const cars = [];
  const palette = [0xc4232c, 0xc4232c, 0xc4232c, 0xf2f2f0, 0x8d949a, 0x23354f, 0xe9e3d3, 0x3a3f45, 0xf2f2f0];
  const lanes = [[-14.9, -1], [-12.6, -1], [-8.4, 1]];
  const rc = rngf(5); const list = [];
  lanes.forEach(([z, dir], li) => { const n = li === 2 ? 4 : 5; for (let i = 0; i < n; i++) list.push({ z, dir, x0: -56 + (i + rc() * 0.6) * (112 / n), sp: 6.5 + rc() * 3.5, col: palette[Math.floor(rc() * palette.length)] }); });
  const bodyM = new THREE.InstancedMesh(bodyG, new THREE.MeshPhysicalMaterial({ color: 0xffffff, roughness: 0.32, metalness: 0.15, clearcoat: 0.8, clearcoatRoughness: 0.15 }), list.length);
  const glassM = new THREE.InstancedMesh(glass, new THREE.MeshStandardMaterial({ color: 0x1d2830, roughness: 0.12, metalness: 0.3 }), list.length);
  const wheelM = new THREE.InstancedMesh(wheelsG, new THREE.MeshStandardMaterial({ color: 0x15181b, roughness: 0.9 }), list.length);
  const signM = new THREE.InstancedMesh(sign, new THREE.MeshStandardMaterial({ color: 0xf5f5f0, roughness: 0.5 }), list.length);
  const lightM = new THREE.InstancedMesh(lightsG, new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.4, emissive: 0x555555, emissiveIntensity: 0.6 }), list.length);
  [bodyM, glassM, wheelM, signM, lightM].forEach(m => { m.castShadow = true; m.receiveShadow = true; root.add(m); });
  list.forEach((c, i) => bodyM.setColorAt(i, new THREE.Color(c.col)));
  const isTaxi = list.map(c => c.col === 0xc4232c);
  function update(time) {
    const hide = new THREE.Matrix4().makeScale(0, 0, 0);
    list.forEach((c, i) => {
      const span = 112, x = ((c.x0 + c.dir * c.sp * time + 56) % span + span) % span - 56;
      const m = mat(x, 0, c.z, c.dir > 0 ? 0 : Math.PI, 1);
      bodyM.setMatrixAt(i, m); glassM.setMatrixAt(i, m); wheelM.setMatrixAt(i, m); lightM.setMatrixAt(i, m); signM.setMatrixAt(i, isTaxi[i] ? m : hide);
    });
    [bodyM, glassM, wheelM, signM, lightM].forEach(m => { m.instanceMatrix.needsUpdate = true; });
  }
  update(0);
  return { update, root };
}
