/* 专利地图地形：Three.js 透视网格。无 WebGL / 未加载库时由视图退回 2.5D。 */
import * as THREE from "./vendor/three.module.min.js";

const MAP_W = 960;
const MAP_H = 520;
const ASPECT_Z = MAP_H / MAP_W;
const FOV = 38;
const DIST_MIN = 1.2;
const BASE = { yaw: 0.62, pitch: 0.6 };
const LOOK = new THREE.Vector3(0, 0.1, 0);

let canvas = null;
let renderer = null;
let scene = null;
let camera = null;
let land = null;
let peakGroup = null;
let lineMat = null;
let skirtMat = null;
let ground = null;
let plinth = null;
let hemi = null;
let key = null;
let fill = null;
let cam = { yaw: BASE.yaw, pitch: BASE.pitch, dist: 0 };
let baseDist = 2.6;
let readyMesh = false;
const _ndc = new THREE.Vector3();
const _wp = new THREE.Vector3();

function mixStops(t, stops) {
  t = Math.max(0, Math.min(1, t));
  const n = stops.length - 1;
  for (let i = 1; i < stops.length; i++) {
    if (t <= i / n) {
      const u = (t - (i - 1) / n) * n;
      return stops[i - 1].map((v, k) => v + (stops[i][k] - v) * u);
    }
  }
  return stops[n];
}

function pushLinear(arr, rgb, scale = 1) {
  const c = new THREE.Color();
  c.setRGB((rgb[0] / 255) * scale, (rgb[1] / 255) * scale, (rgb[2] / 255) * scale, THREE.SRGBColorSpace);
  arr.push(c.r, c.g, c.b);
}

function toColor(rgb, scale = 1) {
  return new THREE.Color().setRGB((rgb[0] / 255) * scale, (rgb[1] / 255) * scale, (rgb[2] / 255) * scale, THREE.SRGBColorSpace);
}

/* Catmull-Rom 把粗网格细化 K 倍：山峰是圆的，坡脚不再是一圈折线 */
const UP_K = 3;
let fineField = null;

function catmull(p0, p1, p2, p3, t) {
  const t2 = t * t;
  const t3 = t2 * t;
  return 0.5 * (2 * p1 + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 + (-p0 + 3 * p1 - 3 * p2 + p3) * t3);
}

function upsample(field, k) {
  const { grid, cols, rows, cw, ch } = field;
  const at = (c, r) => grid[Math.max(0, Math.min(rows, r))][Math.max(0, Math.min(cols, c))];
  const fc = cols * k;
  const fr = rows * k;
  // 先逐行横向细化，再逐列纵向插值；格点处的值与原网格一致
  const tmp = [];
  for (let r = 0; r <= rows; r++) {
    tmp[r] = [];
    for (let c = 0; c <= fc; c++) {
      const i = Math.floor(c / k);
      tmp[r][c] = catmull(at(i - 1, r), at(i, r), at(i + 1, r), at(i + 2, r), (c - i * k) / k);
    }
  }
  const out = [];
  for (let r = 0; r <= fr; r++) {
    out[r] = [];
    const i = Math.floor(r / k);
    const t = (r - i * k) / k;
    const r0 = tmp[Math.max(0, i - 1)];
    const r1 = tmp[i];
    const r2 = tmp[Math.min(rows, i + 1)];
    const r3 = tmp[Math.min(rows, i + 2)];
    for (let c = 0; c <= fc; c++) out[r][c] = Math.max(0, catmull(r0[c], r1[c], r2[c], r3[c], t));
  }
  return { grid: out, cols: fc, rows: fr, cw: cw / k, ch: ch / k, w: field.w, h: field.h };
}

/* 细网格上的高度，给贴在地形上的点用 */
function heightAt(x, y) {
  const f = fineField;
  if (!f) return 0;
  const c = Math.max(0, Math.min(f.cols - 1e-6, x / f.cw));
  const r = Math.max(0, Math.min(f.rows - 1e-6, y / f.ch));
  const c0 = Math.floor(c);
  const r0 = Math.floor(r);
  const u = c - c0;
  const v = r - r0;
  const g = f.grid;
  return g[r0][c0] * (1 - u) * (1 - v) + g[r0][c0 + 1] * u * (1 - v) + g[r0 + 1][c0] * (1 - u) * v + g[r0 + 1][c0 + 1] * u * v;
}

function mapToWorld(x, y, z) {
  return [
    (x / MAP_W - 0.5) * 2,
    0.018 + Math.max(0, z) * 0.62,
    (y / MAP_H - 0.5) * 2 * ASPECT_Z,
  ];
}

function eyePos() {
  const { yaw, pitch, dist } = cam;
  const cp = Math.cos(pitch);
  return new THREE.Vector3(dist * cp * Math.sin(yaw), 0.14 + dist * Math.sin(pitch), dist * cp * Math.cos(yaw));
}

function updateCamera() {
  if (!camera || !canvas) return;
  const w = canvas.clientWidth || MAP_W;
  const h = canvas.clientHeight || MAP_H;
  camera.aspect = w / h;
  // 画面越窄越往后退，保证地形四角不出框
  const halfTan = Math.tan((FOV * Math.PI) / 360);
  baseDist = Math.max(2.6, 1.56 / (halfTan * Math.max(camera.aspect, 0.3)));
  if (!(cam.dist > 0) || cam.dist > baseDist) cam.dist = baseDist;
  camera.position.copy(eyePos());
  camera.lookAt(LOOK);
  camera.updateProjectionMatrix();
  camera.updateMatrixWorld();
}

function disposeObject(obj) {
  if (!obj) return;
  obj.traverse((o) => {
    if (o.geometry) o.geometry.dispose();
    const mats = o.material ? (Array.isArray(o.material) ? o.material : [o.material]) : [];
    mats.forEach((m) => m && m.dispose());
  });
}

function clearPeaks() {
  if (!scene || !peakGroup) return;
  scene.remove(peakGroup);
  disposeObject(peakGroup);
  peakGroup = null;
}

function clearLand() {
  clearPeaks();
  if (!scene || !land) {
    readyMesh = false;
    return;
  }
  scene.remove(land);
  disposeObject(land);
  land = null;
  lineMat = null;
  skirtMat = null;
  fineField = null;
  readyMesh = false;
}

/* 峰圈：贴坡的细等高线。宽色带会盖住山形，这里用线，背面仍被山挡住 */
function drapeLoop(cx, cy, radius, lift) {
  const n = 96;
  const pos = [];
  for (let i = 0; i < n; i++) {
    const a = (i / n) * Math.PI * 2;
    const x = cx + Math.cos(a) * radius;
    const y = cy + Math.sin(a) * radius;
    const p = mapToWorld(x, y, heightAt(x, y) + lift);
    pos.push(p[0], p[1], p[2]);
  }
  const geo = new THREE.BufferGeometry();
  geo.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3));
  return geo;
}

function setPeakRings(peaks, theme) {
  clearPeaks();
  if (!scene || !fineField || !peaks || !peaks.length) return;
  const accent = (theme && theme.accent) || [31, 78, 121];
  const focus = (theme && theme.focus) || [37, 99, 235];
  const scales = [0.88, 0.52];
  peakGroup = new THREE.Group();
  peaks.forEach((pk) => {
    const r = pk.r || 60;
    const rgb = pk.sel ? focus : accent;
    const base = pk.out ? 0.16 : pk.sel ? 0.95 : 0.58;
    scales.forEach((s, i) => {
      const mat = new THREE.LineBasicMaterial({
        color: toColor(rgb),
        transparent: true,
        opacity: base * (i === 0 ? 0.72 : 1),
        depthWrite: false,
      });
      // Windows 上 linewidth 无效，并两圈极近的线当 2px 细描
      [-0.7, 0.7].forEach((off) => {
        peakGroup.add(new THREE.LineLoop(drapeLoop(pk.x, pk.y, r * s + off, 0.01), mat));
      });
    });
  });
  scene.add(peakGroup);
}

function isolines(field, level) {
  const segs = [];
  const { grid, cols, rows, cw, ch } = field;
  const lerp = (a, b, va, vb) => {
    if (Math.abs(vb - va) < 1e-6) return (a + b) / 2;
    return a + ((level - va) / (vb - va)) * (b - a);
  };
  const table = {
    1: [[3, 0]], 2: [[0, 1]], 3: [[3, 1]], 4: [[1, 2]], 5: [[3, 0], [1, 2]], 6: [[0, 2]], 7: [[3, 2]],
    8: [[2, 3]], 9: [[0, 2]], 10: [[0, 1], [2, 3]], 11: [[1, 2]], 12: [[1, 3]], 13: [[0, 1]], 14: [[0, 3]],
  };
  for (let r = 0; r < rows; r++) {
    for (let c = 0; c < cols; c++) {
      const x = c * cw;
      const y = r * ch;
      const v = [grid[r][c], grid[r][c + 1], grid[r + 1][c + 1], grid[r + 1][c]];
      const idx = (v[0] >= level ? 1 : 0) | (v[1] >= level ? 2 : 0) | (v[2] >= level ? 4 : 0) | (v[3] >= level ? 8 : 0);
      if (!table[idx]) continue;
      const edge = (e) => {
        if (e === 0) return [lerp(x, x + cw, v[0], v[1]), y];
        if (e === 1) return [x + cw, lerp(y, y + ch, v[1], v[2])];
        if (e === 2) return [lerp(x, x + cw, v[3], v[2]), y + ch];
        return [x, lerp(y, y + ch, v[0], v[3])];
      };
      table[idx].forEach(([a, b]) => segs.push([edge(a), edge(b)]));
    }
  }
  return segs;
}

function init(el) {
  canvas = el;
  if (!canvas) return false;
  if (renderer) return true;
  try {
    renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: false, powerPreference: "high-performance" });
  } catch (_) {
    renderer = null;
    return false;
  }
  if (!renderer.getContext()) {
    renderer.dispose();
    renderer = null;
    return false;
  }
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;

  scene = new THREE.Scene();
  scene.fog = new THREE.Fog(0xffffff, 3, 8);
  camera = new THREE.PerspectiveCamera(FOV, MAP_W / MAP_H, 0.08, 20);

  hemi = new THREE.HemisphereLight(0xffffff, 0xb9b5ab, 0.9);
  scene.add(hemi);
  key = new THREE.DirectionalLight(0xfff6ea, 1.6);
  key.position.set(1.15, 2.05, 0.72);
  key.castShadow = true;
  key.shadow.mapSize.set(1536, 1536);
  key.shadow.camera.near = 0.2;
  key.shadow.camera.far = 8;
  key.shadow.camera.left = -2.3;
  key.shadow.camera.right = 2.3;
  key.shadow.camera.top = 1.7;
  key.shadow.camera.bottom = -1.7;
  key.shadow.bias = -0.0002;
  key.shadow.normalBias = 0.02;
  scene.add(key);
  fill = new THREE.DirectionalLight(0xcfe0f5, 0.5);
  fill.position.set(-1.4, 0.9, -0.8);
  scene.add(fill);
  const rim = new THREE.DirectionalLight(0xffffff, 0.26);
  rim.position.set(-0.2, 1.4, 1.6);
  scene.add(rim);

  ground = new THREE.Mesh(new THREE.CircleGeometry(2.6, 72), new THREE.MeshStandardMaterial({ color: 0xffffff, roughness: 1, metalness: 0 }));
  ground.rotation.x = -Math.PI / 2;
  ground.position.y = -0.004;
  ground.receiveShadow = true;
  scene.add(ground);

  plinth = new THREE.Mesh(
    new THREE.BoxGeometry(2.16, 0.06, 2.16 * ASPECT_Z + 0.08),
    new THREE.MeshStandardMaterial({ color: 0xffffff, roughness: 0.8, metalness: 0 })
  );
  plinth.position.y = -0.032;
  plinth.castShadow = true;
  plinth.receiveShadow = true;
  scene.add(plinth);
  return true;
}

const available = () => !!renderer;
const ready = () => !!(renderer && scene && camera && readyMesh);

/* theme = { bg, stops, ground, plinth, line, dark }，颜色为 [r, g, b] */
function applyTheme(theme) {
  if (!renderer || !scene) return;
  const t = theme || {};
  const bg = toColor(t.bg || [255, 255, 255]);
  renderer.toneMappingExposure = t.dark ? 1.22 : 1.12;
  scene.background = bg;
  if (scene.fog) { scene.fog.color.copy(bg); scene.fog.near = t.dark ? 2.6 : 3; scene.fog.far = t.dark ? 7.2 : 8; }
  hemi.color.set(t.dark ? 0xe6eefc : 0xffffff);
  hemi.groundColor.set(t.dark ? 0x0c1016 : 0xb9b5ab);
  hemi.intensity = t.dark ? 0.62 : 0.9;
  key.intensity = t.dark ? 1.15 : 1.6;
  fill.intensity = t.dark ? 0.34 : 0.5;
  if (ground) ground.material.color.copy(toColor(t.ground || [248, 250, 252]));
  if (plinth) plinth.material.color.copy(toColor(t.plinth || [223, 229, 236]));
  if (lineMat && t.line) { lineMat.color.copy(toColor(t.line)); lineMat.opacity = t.dark ? 0.3 : 0.22; }
  // 侧壁是竖面，吃到的直射光只有顶面的一半左右；补一点自发光，让它读起来是同一块浅色板材的侧面
  if (skirtMat) { skirtMat.emissive.copy(toColor(t.plinth || [223, 229, 236])); skirtMat.emissiveIntensity = t.dark ? 0.34 : 0.42; }
}

function resize() {
  if (!canvas || !renderer) return;
  const dpr = Math.min(2, window.devicePixelRatio || 1);
  const w = Math.max(1, Math.round((canvas.clientWidth || MAP_W) * dpr));
  const h = Math.max(1, Math.round((canvas.clientHeight || MAP_H) * dpr));
  if (canvas.width !== w || canvas.height !== h) renderer.setSize(w, h, false);
  updateCamera();
}

function setField(field, theme) {
  if (!renderer || !scene || !field) {
    clearLand();
    return false;
  }
  clearLand();
  const stops = (theme && theme.stops) || [[243, 242, 238], [232, 230, 223], [210, 211, 216], [168, 196, 232], [91, 146, 217], [45, 108, 181]];
  fineField = upsample(field, UP_K);
  const { grid, cols, rows, cw, ch } = fineField;
  const nx = cols + 1;
  const at = (c, r) => grid[r][c];
  const pos = [];
  const col = [];
  const idx = [];
  for (let r = 0; r <= rows; r++) {
    for (let c = 0; c <= cols; c++) {
      const p = mapToWorld(c * cw, r * ch, at(c, r));
      pos.push(p[0], p[1], p[2]);
      pushLinear(col, mixStops(at(c, r), stops));
    }
  }
  for (let r = 0; r < rows; r++) {
    for (let c = 0; c < cols; c++) {
      const a = r * nx + c;
      // 逆时针绕序，正面朝上；反过来的话从上往下看到的是地形的内表面，明暗全是错的
      idx.push(a, a + nx, a + 1, a + 1, a + nx, a + nx + 1);
    }
  }
  const geo = new THREE.BufferGeometry();
  geo.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3));
  geo.setAttribute("color", new THREE.Float32BufferAttribute(col, 3));
  geo.setIndex(idx);
  geo.computeVertexNormals();
  // 地形不给自身投影：网格三角形会在坡脚投出一圈锯齿阴影，起伏靠明暗和等高线就够了
  const mesh = new THREE.Mesh(geo, new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.86, metalness: 0 }));
  mesh.castShadow = false;
  mesh.receiveShadow = false;

  // 裙边：把地形四周拉到底板，侧面看起来是一块实心的沙盘
  const skirtPos = [];
  const skirtCol = [];
  const skirtIdx = [];
  const sideRgb = (theme && theme.plinth) || stops[1];
  const dark = !!(theme && theme.dark);
  const pushSkirt = (c0, r0, c1, r1) => {
    const t0 = mapToWorld(c0 * cw, r0 * ch, at(c0, r0));
    const t1 = mapToWorld(c1 * cw, r1 * ch, at(c1, r1));
    const b = skirtPos.length / 3;
    // 裙边顶边压低一点，免得和地形边缘共面闪成锯齿
    skirtPos.push(t0[0], t0[1] - 0.006, t0[2], t1[0], t1[1] - 0.006, t1[2], t1[0], 0, t1[2], t0[0], 0, t0[2]);
    for (let k = 0; k < 4; k++) pushLinear(skirtCol, sideRgb, dark ? 1 : 0.94);
    // 正面朝外：朝内的话近处的侧壁会被剔除，远处的内壁反而露出来
    skirtIdx.push(b, b + 2, b + 3, b, b + 1, b + 2);
  };
  for (let c = 0; c < cols; c++) {
    pushSkirt(c, 0, c + 1, 0);
    pushSkirt(c + 1, rows, c, rows);
  }
  for (let r = 0; r < rows; r++) {
    pushSkirt(0, r + 1, 0, r);
    pushSkirt(cols, r, cols, r + 1);
  }
  const skirtGeo = new THREE.BufferGeometry();
  skirtGeo.setAttribute("position", new THREE.Float32BufferAttribute(skirtPos, 3));
  skirtGeo.setAttribute("color", new THREE.Float32BufferAttribute(skirtCol, 3));
  skirtGeo.setIndex(skirtIdx);
  skirtGeo.computeVertexNormals();
  skirtMat = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.94, metalness: 0, polygonOffset: true, polygonOffsetFactor: 1, polygonOffsetUnits: 1 });
  const skirt = new THREE.Mesh(skirtGeo, skirtMat);
  skirt.castShadow = false;
  skirt.receiveShadow = false;

  const linePos = [];
  [0.22, 0.4, 0.58, 0.74, 0.88].forEach((level) => {
    isolines(fineField, level).forEach(([a, b]) => {
      const pa = mapToWorld(a[0], a[1], level);
      const pb = mapToWorld(b[0], b[1], level);
      pa[1] += 0.006;
      pb[1] += 0.006;
      linePos.push(pa[0], pa[1], pa[2], pb[0], pb[1], pb[2]);
    });
  });
  lineMat = new THREE.LineBasicMaterial({ color: 0x2a3344, transparent: true, opacity: 0.22, depthWrite: false });
  const lines = new THREE.LineSegments(new THREE.BufferGeometry().setAttribute("position", new THREE.Float32BufferAttribute(linePos, 3)), lineMat);

  land = new THREE.Group();
  land.add(mesh);
  land.add(skirt);
  land.add(lines);
  scene.add(land);
  readyMesh = true;
  return true;
}

function reset() {
  cam = { yaw: BASE.yaw, pitch: BASE.pitch, dist: 0 };
}

function orbit(dyaw, dpitch) {
  cam.yaw += dyaw;
  cam.pitch = Math.max(0.2, Math.min(1.3, cam.pitch + dpitch));
}

function dolly(factor) {
  if (cam.dist <= 0) cam.dist = baseDist;
  cam.dist = Math.max(DIST_MIN, Math.min(baseDist, cam.dist * factor));
}

const atMin = () => !(cam.dist > 0) || cam.dist >= baseDist - 1e-6;

function worldToScreen(x, y, z) {
  const w = canvas ? canvas.clientWidth || MAP_W : MAP_W;
  const h = canvas ? canvas.clientHeight || MAP_H : MAP_H;
  if (!camera) return { x: w / 2, y: h / 2, depth: 1 };
  const p = mapToWorld(x, y, z);
  _wp.set(p[0], p[1], p[2]);
  _ndc.copy(_wp).project(camera);
  // depth：0 近 → 1 远，只用来给远处的点降一点不透明度
  const d = camera.position.distanceTo(_wp);
  return {
    x: (_ndc.x * 0.5 + 0.5) * w,
    y: (1 - (_ndc.y * 0.5 + 0.5)) * h,
    depth: Math.max(0, Math.min(1, (d - (cam.dist - 0.9)) / 1.8)),
  };
}

function render() {
  if (!renderer || !scene || !camera || !readyMesh) return;
  resize();
  renderer.render(scene, camera);
}

window.Terrain3D = { init, available, ready, setField, applyTheme, reset, orbit, dolly, atMin, resize, render, worldToScreen, heightAt, setPeakRings };
