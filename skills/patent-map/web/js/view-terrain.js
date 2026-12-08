/* 地形沙盘：解读向量的核密度山；语义模型未就绪时退回 IPC 簇 */
let PROJECT = (x, y, z) => ({ x, y });
let onCamChange = null;

function terrainStops() {
  return ["--t0", "--t1", "--t2", "--t3", "--t4", "--t5"].map(cssColor);
}

function mixStops(t, stops) {
  t = clamp(t, 0, 1);
  const n = stops.length - 1;
  for (let i = 1; i < stops.length; i++) {
    if (t <= i / n) {
      const u = (t - (i - 1) / n) * n;
      return stops[i - 1].map((v, k) => v + (stops[i][k] - v) * u);
    }
  }
  return stops[n];
}

/* 斜视角：y 方向压扁（ky 越小越像侧看沙盘），x 方向带一点错切 */
let ISO_KY = 0.72;
function projectIsoRaw(x, y, z) {
  return { x: x + (y - MAP_H / 2) * 0.24, y: y * ISO_KY - z * 52 };
}

function densityField(pts, cols, rows, w, h, sigma) {
  const cw = w / cols;
  const ch = h / rows;
  const grid = [];
  let maxD = 1e-6;
  for (let r = 0; r <= rows; r++) {
    grid[r] = [];
    for (let c = 0; c <= cols; c++) {
      const x = c * cw;
      const y = r * ch;
      let d = 0;
      for (const p of pts) {
        const dx = p.x - x;
        const dy = p.y - y;
        d += Math.exp(-(dx * dx + dy * dy) / (2 * sigma * sigma));
      }
      // 贴边的山脚压回地面：离板边 34px 内平滑归零，沙盘四周是干净的直边（点本身离边至少 56px，峰高不受影响）
      const t = clamp((Math.min(x, w - x, y, h - y) - 2) / 34, 0, 1);
      grid[r][c] = d * t * t * (3 - 2 * t);
      if (d > maxD) maxD = d;
    }
  }
  for (let r = 0; r <= rows; r++) {
    for (let c = 0; c <= cols; c++) grid[r][c] /= maxD;
  }
  return { grid, cols, rows, cw, ch, w, h };
}

function densityAt(field, x, y) {
  const c = x / field.cw;
  const r = y / field.ch;
  const c0 = Math.max(0, Math.min(field.cols - 1, Math.floor(c)));
  const r0 = Math.max(0, Math.min(field.rows - 1, Math.floor(r)));
  const c1 = Math.min(field.cols, c0 + 1);
  const r1 = Math.min(field.rows, r0 + 1);
  const u = clamp(c - c0, 0, 1);
  const v = clamp(r - r0, 0, 1);
  const g = field.grid;
  return g[r0][c0] * (1 - u) * (1 - v) + g[r0][c1] * u * (1 - v) + g[r1][c0] * (1 - u) * v + g[r1][c1] * u * v;
}

function contourSegments(field, level) {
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

/* 局部极大值，按高度去重，吸收 120 半径内的点做成员 */
function clusterPeaks(field, pts) {
  const { grid, cols, rows, cw, ch } = field;
  const raw = [];
  for (let r = 1; r < rows; r++) {
    for (let c = 1; c < cols; c++) {
      const v = grid[r][c];
      if (v < 0.32) continue;
      let peak = true;
      for (let dr = -1; dr <= 1 && peak; dr++) {
        for (let dc = -1; dc <= 1; dc++) {
          if (grid[r + dr][c + dc] > v + 1e-6) { peak = false; break; }
        }
      }
      if (peak) raw.push({ x: c * cw, y: r * ch, z: v });
    }
  }
  raw.sort((a, b) => b.z - a.z);
  const kept = [];
  raw.forEach((p) => {
    if (kept.some((k) => (k.x - p.x) ** 2 + (k.y - p.y) ** 2 < 88 * 88)) return;
    kept.push(p);
  });
  return kept.map((pk) => {
    const members = pts.filter((n) => (n.x - pk.x) ** 2 + (n.y - pk.y) ** 2 < 120 * 120);
    const tally = {};
    members.forEach((m) => { const d = m.p.domain || "未分类"; tally[d] = (tally[d] || 0) + 1; });
    return { ...pk, members, label: Object.entries(tally).sort((a, b) => b[1] - a[1])[0]?.[0] || "" };
  }).filter((c) => c.members.length).map((c, i) => ({ ...c, id: i }));
}

/* 板内密度低、且离点和峰顶都远的候选位，从低到高排；最终用哪个看屏幕上挤不挤（见 pickValley） */
function valleyCandidates(field, pts) {
  const { grid, cols, rows, cw, ch } = field;
  const raw = [];
  // 只在板子内部找：贴边处本来就被压平了，不算「稀疏」
  for (let r = 6; r < rows - 5; r += 2) {
    for (let c = 6; c < cols - 5; c += 2) {
      const v = grid[r][c];
      if (v > 0.18) continue;
      const x = c * cw;
      const y = r * ch;
      if (pts.some((n) => (n.x - x) ** 2 + (n.y - y) ** 2 < 96 * 96)) continue;
      raw.push({ x, y, z: v });
    }
  }
  raw.sort((a, b) => a.z - b.z);
  // 邻近格子的值差不多，只留彼此隔开的几个
  return raw.filter((v) => !raw.some((o) => o !== v && o.z < v.z && (o.x - v.x) ** 2 + (o.y - v.y) ** 2 < 150 * 150)).slice(0, 14);
}

/* 山峰在 3D 里会把远处的地面「顶」到峰顶环旁边，所以按投影后的位置挑：离每个环和每个点都留出空 */
function pickValley(W, H) {
  const taken = [];
  TERRAIN.clusters.forEach((cl) => taken.push([cl.px, cl.py, 46 + Math.min(cl.members.length, 6) * 5 + 34]));
  TERRAIN.pts.forEach((n) => taken.push([n.px, n.py, 36]));
  for (const v of TERRAIN.valleys || []) {
    const pr = PROJECT(v.x, v.y, v.z);
    if (pr.x < 70 || pr.x > W - 70 || pr.y < 76 || pr.y > H - 84) continue;
    if (taken.some(([x, y, r]) => (x - pr.x) ** 2 + (y - pr.y) ** 2 < r * r)) continue;
    return { ...v, px: pr.x, py: pr.y };
  }
  return null;
}

function computeTerrain() {
  const key = DATA.patents.map((p) => p.pub).join("|");
  if (TERRAIN.key === key && TERRAIN.field) return TERRAIN;
  const pts = DATA.patents.map((p) => ({ ...mapPoint(p, MAP_W, MAP_H, 56), p }));
  const n = pts.length;
  const sigma = n < 8 ? 92 : n < 20 ? 78 : n < 60 ? 62 : 50;
  const field = densityField(pts, 64, 36, MAP_W, MAP_H, sigma);
  const clusters = clusterPeaks(field, pts);
  TERRAIN = { ...TERRAIN, pts, field, clusters, valleys: valleyCandidates(field, pts), valley: null, key, project: null, gl: false, can3d: false };
  return TERRAIN;
}

/* 把 960×520 的斜视角地形等比放进视口，四周留给标签和图例 */
function makeProjector(field, W, H) {
  const { grid, cols, rows, cw, ch } = field;
  let minX = Infinity;
  let minY = Infinity;
  let maxX = -Infinity;
  let maxY = -Infinity;
  for (let r = 0; r <= rows; r++) {
    for (let c = 0; c <= cols; c++) {
      const p = projectIsoRaw(c * cw, r * ch, grid[r][c]);
      minX = Math.min(minX, p.x);
      minY = Math.min(minY, p.y);
      maxX = Math.max(maxX, p.x);
      maxY = Math.max(maxY, p.y);
    }
  }
  const padL = 84;
  const padR = 84;
  const padT = 62;
  const padB = 70;
  // 舞台越宽，y 方向就少压扁一些，让地形把高度也用上
  const availW = Math.max(W - padL - padR, 80);
  const availH = Math.max(H - padT - padB, 80);
  ISO_KY = clamp((1085 * (availH / availW) - 52) / 520, 0.62, 1.22);
  const s = Math.max(0.02, Math.min((W - padL - padR) / (maxX - minX || 1), (H - padT - padB) / (maxY - minY || 1)));
  const ox = padL + ((W - padL - padR) - (maxX - minX) * s) / 2 - minX * s;
  const oy = padT + ((H - padT - padB) - (maxY - minY) * s) / 2 - minY * s;
  return (x, y, z) => {
    const p = projectIsoRaw(x, y, z);
    return { x: p.x * s + ox, y: p.y * s + oy };
  };
}

/* 2.5D 沙盘画在 canvas 上；相机变换直接进 ctx，放大后线条不糊 */
function drawRelief() {
  const canvas = $("#relief");
  const vp = $(".viewport");
  if (!canvas || !vp || TERRAIN.gl || !TERRAIN.field || !TERRAIN.project) return;
  const W = vp.clientWidth;
  const H = vp.clientHeight;
  if (W < 40 || H < 40) return;
  const P = TERRAIN.project;
  const dpr = Math.min(2, window.devicePixelRatio || 1);
  const bw = Math.round(W * dpr);
  const bh = Math.round(H * dpr);
  if (canvas.width !== bw || canvas.height !== bh) { canvas.width = bw; canvas.height = bh; }
  const ctx = canvas.getContext("2d");
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.clearRect(0, 0, W, H);
  ctx.translate(camState.x, camState.y);
  ctx.scale(camState.k, camState.k);
  ctx.lineJoin = "round";
  // 底板：垫一层投影，让地形浮在纸面上
  const base = [P(0, 0, 0), P(MAP_W, 0, 0), P(MAP_W, MAP_H, 0), P(0, MAP_H, 0)];
  ctx.save();
  ctx.shadowColor = rgb(cssColor("--ink"), 0.22);
  ctx.shadowBlur = 26;
  ctx.shadowOffsetY = 18;
  ctx.fillStyle = rgb(cssColor("--plate"));
  ctx.beginPath();
  base.forEach((p, i) => (i ? ctx.lineTo(p.x, p.y) : ctx.moveTo(p.x, p.y)));
  ctx.closePath();
  ctx.fill();
  ctx.restore();
  const stops = terrainStops();
  const { grid, cols, rows, cw, ch } = TERRAIN.field;
  ctx.lineWidth = 0.9;
  for (let r = 0; r < rows; r++) {
    for (let c = 0; c < cols; c++) {
      const z00 = grid[r][c];
      const z10 = grid[r][c + 1];
      const z01 = grid[r + 1][c];
      const z11 = grid[r + 1][c + 1];
      const z = (z00 + z10 + z01 + z11) / 4;
      const shade = 0.8 + (z10 - z00) * 0.9 - (z01 - z00) * 1.1;
      const col = mixStops(z, stops).map((v) => Math.round(clamp(v * shade, 0, 255)));
      const p00 = P(c * cw, r * ch, z00);
      const p10 = P((c + 1) * cw, r * ch, z10);
      const p11 = P((c + 1) * cw, (r + 1) * ch, z11);
      const p01 = P(c * cw, (r + 1) * ch, z01);
      ctx.fillStyle = rgb(col);
      ctx.strokeStyle = rgb(col);
      ctx.beginPath();
      ctx.moveTo(p00.x, p00.y);
      ctx.lineTo(p10.x, p10.y);
      ctx.lineTo(p11.x, p11.y);
      ctx.lineTo(p01.x, p01.y);
      ctx.closePath();
      ctx.fill();
      ctx.stroke();
    }
  }
  const inkC = cssColor("--contour");
  ctx.lineCap = "round";
  [0.22, 0.4, 0.58, 0.74, 0.88].forEach((level, i) => {
    ctx.strokeStyle = rgb(inkC, 0.18 + i * 0.06);
    ctx.lineWidth = (i >= 3 ? 1.1 : 0.8) / camState.k;
    ctx.beginPath();
    contourSegments(TERRAIN.field, level).forEach(([a, b]) => {
      const pa = P(a[0], a[1], level);
      const pb = P(b[0], b[1], level);
      ctx.moveTo(pa.x, pa.y);
      ctx.lineTo(pb.x, pb.y);
    });
    ctx.stroke();
  });
}

function theme3d() {
  return {
    bg: cssColor("--panel"),
    stops: terrainStops(),
    ground: cssColor("--plot"),
    plinth: cssColor("--plate"),
    line: cssColor("--contour"),
    accent: cssColor("--accent"),
    focus: cssColor("--focus"),
    dark: isDark(),
  };
}

/* ---------- 语义地形 ---------- */

const peakRadius = (n) => 54 + Math.min(n, 6) * 6;

function heightOf(x, y) {
  if (TERRAIN.gl && window.Terrain3D && Terrain3D.heightAt) return Terrain3D.heightAt(x, y);
  return TERRAIN.field ? densityAt(TERRAIN.field, x, y) : 0;
}

/* 把峰圈铺在地形上：按地图平面采一圈，用各点高度投影，转动时就是贴山的等高环，不是屏幕上的扁椭圆 */
function ringSamples(cl, radius, n = 40) {
  const pts = [];
  const lift = 0.03;
  for (let i = 0; i < n; i++) {
    const a = (i / n) * Math.PI * 2;
    const x = cl.x + Math.cos(a) * radius;
    const y = cl.y + Math.sin(a) * radius;
    pts.push(PROJECT(x, y, heightOf(x, y) + lift));
  }
  return pts;
}

function ringPathD(pts) {
  if (!pts.length) return "";
  let d = `M${r1(pts[0].x)} ${r1(pts[0].y)}`;
  for (let i = 1; i < pts.length; i++) d += `L${r1(pts[i].x)} ${r1(pts[i].y)}`;
  return d + "Z";
}

function peakRings(cl, n, out, sel) {
  cl.ringR = peakRadius(n);
  const specs = [[0.88, 0.42], [0.52, 0.7]];
  const rings = specs.map(([s, so], i) => {
    const pts = ringSamples(cl, cl.ringR * s);
    if (i === 0) cl.ringTop = Math.min(...pts.map((p) => p.y));
    // 3D 时环带画在 WebGL 里（会被山挡住）；SVG 只留最外圈做点击热区
    if (TERRAIN.gl) {
      if (i !== 0) return "";
      return `<path data-s="${s}" d="${ringPathD(pts)}" style="fill:transparent;stroke:none"/>`;
    }
    return `<path data-s="${s}" d="${ringPathD(pts)}" style="fill:none;stroke:${sel ? "var(--focus)" : "var(--accent)"};stroke-opacity:${sel ? 1 : so};stroke-width:${sel ? 1.6 : 1.1};stroke-linejoin:round"/>`;
  }).join("");
  return `<g class="peak${out ? " out" : ""}" data-cluster="${cl.id}" data-tip="cluster" role="button" tabindex="0" aria-label="山峰 ${cl.id + 1}">${rings}</g>`;
}

function renderTerrainSemantic(svg) {
  const vp = $(".viewport");
  const W = vp.clientWidth;
  const H = vp.clientHeight;
  const gl3d = $("#gl3d");
  const relief = $("#relief");
  let gl = false;
  TERRAIN.can3d = false;
  // 不管当前是不是 3D，都先探一次 WebGL，工具栏才知道能不能切
  if (window.Terrain3D && gl3d && Terrain3D.init(gl3d)) {
    TERRAIN.can3d = true;
    if (S.mode3d) {
      const theme = theme3d();
      const stamp = TERRAIN.key + (isDark() ? "|d" : "|l");
      if (TERRAIN.built !== stamp) { Terrain3D.setField(TERRAIN.field, theme); TERRAIN.built = stamp; }
      Terrain3D.applyTheme(theme);
      gl = Terrain3D.ready();
    }
  }
  TERRAIN.gl = gl;
  if (gl) {
    gl3d.hidden = false;
    if (relief) relief.hidden = true;
    Terrain3D.resize();
    Terrain3D.render();
    PROJECT = (x, y, z) => Terrain3D.worldToScreen(x, y, z);
    onCamChange = null;
  } else {
    if (window.Terrain3D && Terrain3D.setPeakRings) Terrain3D.setPeakRings([]);
    if (gl3d) gl3d.hidden = true;
    if (relief) relief.hidden = false;
    TERRAIN.project = makeProjector(TERRAIN.field, W, H);
    PROJECT = TERRAIN.project;
    onCamChange = drawRelief;
  }
  const hint = $(".stage-hint");
  if (hint) hint.textContent = gl ? `拖拽旋转 · 双击或 ${MOD} + 滚轮拉近` : `双击或 ${MOD} + 滚轮放大 · 拖拽平移`;
  vp.classList.toggle("scope", !!S.domain);

  const field = TERRAIN.field;
  TERRAIN.pts.forEach((n) => {
    n.z = gl && Terrain3D.heightAt ? Terrain3D.heightAt(n.x, n.y) : densityAt(field, n.x, n.y);
    const pr = PROJECT(n.x, n.y, n.z);
    n.px = pr.x;
    n.py = pr.y;
    n.depth = pr.depth || 0;
  });
  // 悬停高亮要按公开号找点的屏幕位置
  TERRAIN.byPub = new Map(TERRAIN.pts.map((n) => [n.p.pub, n]));
  TERRAIN.clusters.forEach((cl) => {
    const pr = PROJECT(cl.x, cl.y, cl.z);
    cl.px = pr.x;
    cl.py = pr.y;
  });
  const scope = S.domain ? new Set(viewPatents().map((p) => p.pub)) : null;
  const parts = [];
  TERRAIN.clusters.forEach((cl) => {
    const sel = S.sel && S.sel.t === "cluster" && S.sel.id === cl.id;
    const out = scope && !cl.members.some((m) => scope.has(m.p.pub));
    parts.push(peakRings(cl, cl.members.length, out, sel));
  });
  if (gl && Terrain3D.setPeakRings) {
    Terrain3D.setPeakRings(TERRAIN.clusters.map((cl) => {
      const sel = S.sel && S.sel.t === "cluster" && S.sel.id === cl.id;
      const out = !!(scope && !cl.members.some((m) => scope.has(m.p.pub)));
      return { x: cl.x, y: cl.y, r: cl.ringR || peakRadius(cl.members.length), sel, out };
    }), theme3d());
    Terrain3D.render();
  }
  TERRAIN.valley = TERRAIN.clusters.length ? pickValley(W, H) : null;
  if (TERRAIN.valley) {
    const pr = TERRAIN.valley;
    parts.push(`<g class="valley"><ellipse cx="${r1(pr.px)}" cy="${r1(pr.py)}" rx="17" ry="9" style="fill:none;stroke:var(--ink-3);stroke-width:1.2;stroke-dasharray:3 3"/><text class="n-label muted" x="${r1(pr.px)}" y="${r1(pr.py + 24)}" text-anchor="middle" style="font-size:11.5px">库内稀疏</text></g>`);
  }
  TERRAIN.pts.forEach((n) => {
    const p = n.p;
    const sel = S.sel && S.sel.t === "patent" && S.sel.id === p.pub;
    const op = gl ? 1 - 0.5 * n.depth : 1;
    if (sel) parts.push(`<circle class="sel-ring" data-pub="${esc(p.pub)}" cx="${r1(n.px)}" cy="${r1(n.py)}" r="11.5" style="fill:var(--focus);fill-opacity:.14;stroke:var(--focus);stroke-width:1.6" pointer-events="none"/>`);
    parts.push(`<circle class="mark-dot small${scope && !scope.has(p.pub) ? " out" : ""}" data-pub="${esc(p.pub)}" data-tip="pub" cx="${r1(n.px)}" cy="${r1(n.py)}" r="${sel ? 6.2 : 4.6}" style="fill:${domainVar(p.domain)};stroke:var(--panel);stroke-width:${sel ? 2.4 : 1.6};opacity:${op.toFixed(2)}"/>`);
    parts.push(`<g class="zl" data-pub="${esc(p.pub)}" data-x="${r1(n.px)}" data-y="${r1(n.py)}" style="pointer-events:none"><text class="n-label pub" x="9" y="4">${esc(p.pub)}</text></g>`);
    if (sel) parts.push(`<text class="n-label pub sel-label" data-pub="${esc(p.pub)}" x="${r1(n.px + 11)}" y="${r1(n.py - 9)}" style="pointer-events:none">${esc(p.pub)}</text>`);
  });
  // 山峰标签：先放在环上方，撞了就挪到下方或再上移
  const boxes = [];
  TERRAIN.clusters.forEach((cl) => {
    const text = `${cl.label || "相近解读"} · ${cl.members.length}`;
    const w = textWidth(text, 12) + 28;
    const h = 22;
    const top = Number.isFinite(cl.ringTop) ? cl.ringTop : cl.py - 48;
    const cands = [
      [cl.px - w / 2, top - 28],
      [cl.px - w / 2, cl.py + 12],
      [cl.px - w / 2, top - 54],
      [cl.px - w / 2, cl.py + 38],
    ];
    const hit = (b) => b[0] < 8 || b[0] + w > W - 8 || b[1] < 8 || boxes.some((o) => b[0] < o[0] + o[2] + 4 && b[0] + w > o[0] - 4 && b[1] < o[1] + o[3] + 2 && b[1] + h > o[1] - 2);
    const b = cands.find((c) => !hit(c)) || cands[0];
    boxes.push([b[0], b[1], w, h]);
    const out = scope && !cl.members.some((m) => scope.has(m.p.pub));
    // 记下标签相对峰顶的偏移，3D 转动时跟着走
    cl.lx = b[0] - cl.px;
    cl.ly = b[1] - cl.py;
    parts.push(`<g class="peak-label${out ? " out" : ""}" data-pl="${cl.id}" style="pointer-events:none" transform="translate(${r1(b[0])} ${r1(b[1])})"><rect class="pill-rect" width="${r1(w)}" height="${h}" rx="6"/><circle cx="12" cy="11" r="4" style="fill:${domainVar(cl.label)}"/><text class="pill-text" x="21" y="15.5">${esc(text)}</text></g>`);
  });
  svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
  svg.setAttribute("preserveAspectRatio", "none");
  svg.innerHTML = parts.join("") + '<g id="hover-g" style="pointer-events:none"></g>';

  $("#legend").innerHTML = '<span><i class="pk"></i>山峰 = 库内语义相近的案子挤在一起</span><span><i class="vl"></i>库内稀疏 ≠ 行业空白</span><span><i class="pt"></i>点 = 已读专利，颜色 = 领域</span>';
  $("#side").innerHTML = terrainSide(scope);
}

function terrainSide(scope) {
  const peaks = TERRAIN.clusters.slice().sort((a, b) => b.members.length - a.members.length);
  const rows = peaks.map((cl) => {
    const cnt = scope ? cl.members.filter((m) => scope.has(m.p.pub)).length : cl.members.length;
    if (!cnt) return "";
    const top = ipcTop(cl.members.map((m) => m.p), 1)[0];
    const on = S.sel && S.sel.t === "cluster" && S.sel.id === cl.id;
    return `<button class="prow${on ? " sel" : ""}" data-cluster="${cl.id}" data-hl="cluster:${cl.id}"><span class="pid">峰 ${cl.id + 1}</span><span class="pt"><i class="sw" style="background:${domainVar(cl.label)}"></i>${esc(cl.label || "相近解读")}</span><span class="pb">${cnt} 篇${top ? " · " + esc(top.code) : ""}</span></button>`;
  }).join("");
  const cats = domainCatalog();
  const chips = cats.map((c) => `<button class="chip${S.domain === c.id ? " on" : S.domain ? " off" : ""}" data-domain="${esc(c.id)}"><i class="sw" style="background:${domainVar(c.name)}"></i>${esc(c.name)}<span class="mono">${c.count}</span></button>`).join("");
  return `<div class="card"><div class="card-h">山峰<span class="r">${peaks.length} 座</span></div><div class="prows">${rows || '<div class="muted">还没有成峰。</div>'}</div></div>`
    + `<div class="card"><div class="card-h">领域<span class="r">点色块只看该领域</span></div><div class="chips">${chips}</div></div>`
    + '<div class="card"><div class="card-h">读图说明</div><div class="prose"><p>每篇解读先变成一个向量，再压成平面坐标；<b>挤在一起的案子会堆成山峰</b>。</p><p>点 = 已读专利，颜色 = 领域。悬停画出它的语义近邻，点开看解读。</p><p><b>山谷只表示库里还没读到，不是行业空白。</b></p></div></div>';
}

/* 3D 转动后，把 SVG 里的点和标签贴回投影位置 */
function syncTerrainSvg() {
  const svg = $("#chart");
  if (!TERRAIN.gl || !svg) return;
  TERRAIN.pts.forEach((n) => {
    const pr = PROJECT(n.x, n.y, n.z);
    n.px = pr.x;
    n.py = pr.y;
    n.depth = pr.depth || 0;
    const op = (1 - 0.5 * n.depth).toFixed(2);
    $$(`[data-pub="${n.p.pub}"]`, svg).forEach((el) => {
      if (el.tagName === "g") { el.dataset.x = r1(n.px); el.dataset.y = r1(n.py); return; }
      if (el.tagName !== "circle") {
        el.setAttribute("x", r1(n.px + 11));
        el.setAttribute("y", r1(n.py - 9));
        return;
      }
      el.setAttribute("cx", r1(n.px));
      el.setAttribute("cy", r1(n.py));
      if (el.classList.contains("mark-dot") && !el.classList.contains("out")) el.style.opacity = op;
    });
  });
  TERRAIN.clusters.forEach((cl) => {
    const pr = PROJECT(cl.x, cl.y, cl.z);
    cl.px = pr.x;
    cl.py = pr.y;
    $$(`g[data-cluster="${cl.id}"] path[data-s]`, svg).forEach((el) => {
      const s = parseFloat(el.dataset.s) || 1;
      const pts = ringSamples(cl, (cl.ringR || peakRadius(cl.members.length)) * s);
      el.setAttribute("d", ringPathD(pts));
      cl.ringTop = Math.min(...pts.map((p) => p.y));
    });
    const lab = svg.querySelector(`g[data-pl="${cl.id}"]`);
    if (lab) lab.setAttribute("transform", `translate(${r1(cl.px + (cl.lx || 0))} ${r1(cl.py + (cl.ly || 0))})`);
  });
  if (TERRAIN.valley) {
    const pr = PROJECT(TERRAIN.valley.x, TERRAIN.valley.y, TERRAIN.valley.z);
    const g = svg.querySelector("g.valley");
    if (g) g.setAttribute("transform", `translate(${r1(pr.x - TERRAIN.valley.px)} ${r1(pr.y - TERRAIN.valley.py)})`);
  }
  // 悬停连线是按旧位置画的，转完重画一次
  if (S.hover && typeof applyHighlight === "function") applyHighlight();
}

/* ---------- IPC 簇兜底 ---------- */

function renderTerrainIpc(svg) {
  const vp = $(".viewport");
  const W = vp.clientWidth;
  const H = vp.clientHeight;
  onCamChange = null;
  vp.classList.toggle("scope", !!S.domain);
  vp.classList.remove("zoomed");
  const groups = {};
  DATA.patents.forEach((p) => { const k = ipcPrefix(p); (groups[k] ||= []).push(p); });
  const keys = Object.keys(groups).sort((a, b) => groups[b].length - groups[a].length);
  const cols = Math.max(1, Math.min(keys.length, Math.round(Math.sqrt((keys.length * (W - 120)) / Math.max(H - 110, 120)))));
  const rows = Math.ceil(keys.length / cols);
  const x0 = 64;
  const y0 = 44;
  const x1 = W - 64;
  const y1 = H - 76;
  const cw = (x1 - x0) / cols;
  const chh = (y1 - y0) / rows;
  const scope = S.domain ? new Set(viewPatents().map((p) => p.pub)) : null;
  const parts = [];
  keys.forEach((k, i) => {
    const cx = x0 + cw * (i % cols) + cw / 2;
    const cy = y0 + chh * Math.floor(i / cols) + chh / 2 - 10;
    const list = groups[k];
    const n = list.length;
    const rx = Math.min(cw * 0.36, 46 + n * 5);
    const ry = rx * 0.5;
    const out = scope && !list.some((p) => scope.has(p.pub));
    const zh = ipcZhTitle(k);
    parts.push(`<g class="peak${out ? " out" : ""}" data-cluster="ipc:${esc(k)}" data-tip="ipc" role="button" tabindex="0">${[[1, 0.07, 0.4], [0.74, 0.1, 0.55], [0.5, 0.16, 0.75]].map(([s, fo, so]) => `<ellipse cx="${r1(cx)}" cy="${r1(cy - (1 - s) * 5)}" rx="${r1(rx * s)}" ry="${r1(ry * s)}" style="fill:var(--accent);fill-opacity:${fo};stroke:var(--accent);stroke-opacity:${so};stroke-width:1.2"/>`).join("")}</g>`);
    list.forEach((p, j) => {
      const a = (j / Math.max(n, 1)) * Math.PI * 2;
      const px = n === 1 ? cx : cx + Math.cos(a) * rx * 0.56;
      const py = n === 1 ? cy : cy + Math.sin(a) * ry * 0.56;
      parts.push(`<circle class="mark-dot small${scope && !scope.has(p.pub) ? " out" : ""}" data-pub="${esc(p.pub)}" data-tip="pub" cx="${r1(px)}" cy="${r1(py)}" r="4.6" style="fill:${domainVar(p.domain)};stroke:var(--panel);stroke-width:1.6"/>`);
    });
    const text = `${k} · ${n}`;
    const w = textWidth(text, 12) + 16;
    parts.push(`<g style="pointer-events:none" transform="translate(${r1(cx - w / 2)} ${r1(cy + ry + 8)})"><rect class="pill-rect" width="${r1(w)}" height="22" rx="6"/><text class="pill-sub" x="8" y="15.5">${esc(text)}</text></g>`);
    if (zh) parts.push(`<text class="n-label muted" x="${r1(cx)}" y="${r1(cy + ry + 42)}" text-anchor="middle" style="font-size:11.5px">${esc(shortLabel(zh, 14))}</text>`);
  });
  svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
  svg.setAttribute("preserveAspectRatio", "none");
  svg.innerHTML = parts.join("") + '<g id="hover-g" style="pointer-events:none"></g>';
  $("#legend").innerHTML = '<span><i class="pk"></i>按 IPC 小类堆山</span><span><i class="pt"></i>点 = 已读专利，颜色 = 领域</span>';
  $("#side").innerHTML = '<div class="card"><div class="card-h">地形说明</div><div class="prose"><p>语义模型还没就绪，地形先按 <b>IPC 小类</b>堆山：同一小类的专利归为一座。</p><p>装好向量模型后重开地图，就会按解读内容摊开。</p></div></div>'
    + `<div class="card"><div class="card-h">领域<span class="r">点色块只看该领域</span></div><div class="chips">${domainCatalog().map((c) => `<button class="chip${S.domain === c.id ? " on" : S.domain ? " off" : ""}" data-domain="${esc(c.id)}"><i class="sw" style="background:${domainVar(c.name)}"></i>${esc(c.name)}<span class="mono">${c.count}</span></button>`).join("")}</div></div>`;
}

function renderTerrain() {
  const sem = hasSemantic();
  const model = String((DATA.embedding || {}).model || "").split("/").pop();
  const svg = stageShell({
    title: sem ? "语义地形" : "IPC 簇地形",
    sub: sem ? `${model || "向量模型"} · 高度 = 解读向量的核密度` : "语义模型未就绪，按 IPC 小类堆山",
    canvas: sem,
  });
  computeTerrain();
  if (!sem) {
    TERRAIN.gl = false;
    TERRAIN.can3d = false;
    renderTerrainIpc(svg);
    return;
  }
  renderTerrainSemantic(svg);
}
