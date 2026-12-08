/* 气泡 / 引证共用布局、短标签与标签避让 */
function scaleAxis(v, vmin, vmax, a, b) {
  if (vmax <= vmin) return (a + b) / 2;
  return a + ((v - vmin) / (vmax - vmin)) * (b - a);
}

function packBubbles(nodes, x0, y0, x1, y1, gap = 16) {
  for (let iter = 0; iter < 90; iter++) {
    let moved = false;
    for (let i = 0; i < nodes.length; i++) {
      for (let j = i + 1; j < nodes.length; j++) {
        const a = nodes[i];
        const b = nodes[j];
        const dx = b.x - a.x;
        const dy = b.y - a.y;
        const minD = a.r + b.r + gap;
        const d = Math.hypot(dx, dy);
        let ux;
        let uy;
        if (d < 1e-6) {
          const ang = (i * 13 + j * 7) * 0.7;
          ux = Math.cos(ang);
          uy = Math.sin(ang);
        } else {
          ux = dx / d;
          uy = dy / d;
        }
        if (d >= minD) continue;
        const push = (minD - (d || 0)) / 2;
        a.x -= ux * push;
        a.y -= uy * push;
        b.x += ux * push;
        b.y += uy * push;
        moved = true;
      }
    }
    nodes.forEach((n) => {
      n.x = Math.max(x0 + n.r, Math.min(x1 - n.r, n.x));
      n.y = Math.max(y0 + n.r, Math.min(y1 - n.r, n.y));
    });
    if (!moved) break;
  }
}

function fitNodesToBox(nodes, x0, y0, x1, y1) {
  if (!nodes.length) return;
  const xs = nodes.map((n) => n.x);
  const ys = nodes.map((n) => n.y);
  const minx = Math.min(...xs);
  const maxx = Math.max(...xs);
  const miny = Math.min(...ys);
  const maxy = Math.max(...ys);
  const spanX = Math.max(maxx - minx, 8);
  const spanY = Math.max(maxy - miny, 8);
  const s = Math.min((x1 - x0) / spanX, (y1 - y0) / spanY);
  const cx = (minx + maxx) / 2;
  const cy = (miny + maxy) / 2;
  const mx = (x0 + x1) / 2;
  const my = (y0 + y1) / 2;
  nodes.forEach((n) => {
    n.x = mx + (n.x - cx) * s;
    n.y = my + (n.y - cy) * s;
  });
}

function median(values) {
  const s = values.filter((v) => typeof v === "number" && Number.isFinite(v)).sort((a, b) => a - b);
  if (!s.length) return 0;
  const m = Math.floor(s.length / 2);
  return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2;
}

function medianOr(values, skipEmpty) {
  const s = skipEmpty ? values.filter((v) => v) : values;
  return median(s.length >= 2 ? s : values);
}

function uniqueCount(rows, key) {
  return new Set(rows.map((r) => r[key])).size;
}

function patentYear(p) {
  const d = p.filing_date || p.publication_date || "";
  const y = parseInt(String(d).slice(0, 4), 10);
  return Number.isFinite(y) && y > 1900 ? y : 0;
}

function patentLinks(p) {
  const ids = new Set([...(p.cited_pubs || []), ...(p.related_pubs || [])]);
  return ids.size + (p.nearest || []).length;
}

const AXES = {
  n: { axis: "库内件数", short: "件数", high: "件数多", low: "件数少" },
  year: { axis: "最晚公开年", short: "公开年", high: "较新", low: "未标 / 较早" },
  links: { axis: "文内引证 + 关联", short: "引证关联", high: "关联多", low: "关联少" },
  ipcN: { axis: "IPC 小类种数", short: "IPC", high: "门类多", low: "门类少" },
  terms: { axis: "术语条数", short: "术语", high: "术语多", low: "术语少" },
};
const AXIS_KEYS = Object.keys(AXES);

function pickBubbleAxes(rows) {
  const xPref = ["n", "year", "ipcN"];
  const yPref = ["links", "ipcN", "terms", "year"];
  const x = xPref.find((k) => uniqueCount(rows, k) > 1) || "n";
  const y = yPref.find((k) => k !== x && uniqueCount(rows, k) > 1) || (x === "links" ? "year" : "links");
  return { x, y };
}

/* 估字宽：中日韩字符约 1em，其余约 0.56em */
function textWidth(s, size) {
  let w = 0;
  for (const ch of String(s || "")) w += /[\u2e80-\uffff]/.test(ch) ? size : size * 0.56;
  return w;
}

/* 标签避让：依次试右、左、上、下，都不行就不画；occupied 是先占住的框 */
function placeLabels(items, occupied) {
  const boxes = (occupied || []).slice();
  const hit = (b, w, h) => boxes.some((o) => b.x < o.x + o.w && b.x + w > o.x && b.y < o.y + o.h && b.y + h > o.y);
  return items.map((it) => {
    const w = it.w;
    const h = it.h || 16;
    // order 可调先后，比如点的标签想优先放下面
    const all = [
      { x: it.x + it.r + 7, y: it.y - h / 2, ax: "start" },
      { x: it.x - it.r - 7 - w, y: it.y - h / 2, ax: "end" },
      { x: it.x - w / 2, y: it.y - it.r - h - 5, ax: "middle" },
      { x: it.x - w / 2, y: it.y + it.r + 5, ax: "middle" },
    ];
    const cands = (it.order || [0, 1, 2, 3]).map((k) => all[k]).filter((c) => c.x >= it.bx0 && c.x + w <= it.bx1 && c.y >= it.by0 && c.y + h <= it.by1);
    const pick = cands.find((c) => !hit(c, w, h));
    if (!pick) return null;
    boxes.push({ x: pick.x, y: pick.y, w, h });
    return { ...pick, w, h };
  });
}

function cleanTeLabel(s) {
  return String(s || "")
    .replace(/\[\[.*?\]\]/g, "")
    .replace(/\*\*|__/g, "")
    .replace(/`+/g, "")
    .replace(/^(?:[-*+]|\d+[.)、]|#{1,6})\s*/, "")
    .replace(/\s+/g, " ")
    .replace(/^[-—·\s]+|[-—·\s]+$/g, "")
    .trim();
}

function tePairs(p) {
  return (p.means_effects || []).filter((me) => me && me.mean && me.effect);
}

/* 纸面点阵 */
function paperDefs() {
  return `<defs><pattern id="paper-dots" width="12" height="12" patternUnits="userSpaceOnUse"><circle cx="1.2" cy="1.2" r="0.85" style="fill:var(--plot-dot)"/></pattern></defs>`;
}

/* 3D 画布全程只建一个：WebGL 渲染器绑死在创建它的画布上，舞台重建 DOM 时把它挪回去 */
let GL_CANVAS = null;
function glCanvasEl() {
  if (!GL_CANVAS) {
    GL_CANVAS = document.createElement("canvas");
    GL_CANVAS.id = "gl3d";
    GL_CANVAS.hidden = true;
    GL_CANVAS.setAttribute("aria-hidden", "true");
  }
  return GL_CANVAS;
}

/* 舞台外壳：标题栏（可带工具）+ 视口（画布 + SVG）+ 图例；侧栏由各视图另填 */
function stageShell(o) {
  $("#view").innerHTML = `<div class="stage-wrap">
    <div class="stage">
      <div class="stage-h">
        <div class="st-title"><b>${esc(o.title)}</b>${o.sub ? `<span class="sub">${esc(o.sub)}</span>` : ""}</div>
        <div class="st-tools">${o.tools || ""}<div class="seg">
          <button type="button" data-zoom="in" title="放大">${I.plus}</button>
          <button type="button" data-zoom="out" title="缩小">${I.minus}</button>
          <button type="button" data-zoom="fit" title="回到全图">${I.fit}<span>适应</span></button>
        </div></div>
      </div>
      <div class="viewport" id="viewport">
        ${o.canvas ? '<canvas id="relief" aria-hidden="true"></canvas>' : ""}
        <div class="cam" id="cam"><svg id="chart" role="img" aria-label="${esc(o.title)}"></svg></div>
        <div class="stage-foot">
          <div class="legend" id="legend"></div>
          <div class="stage-hint">${o.hint || `双击或 ${MOD} + 滚轮放大 · 拖拽平移`}</div>
        </div>
      </div>
    </div>
    <div class="side" id="side"></div>
  </div>`;
  if (o.canvas) $("#viewport").insertBefore(glCanvasEl(), $("#cam"));
  return $("#chart");
}

function emptyPlot(svg, W, H, msg) {
  svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
  svg.setAttribute("preserveAspectRatio", "none");
  svg.innerHTML = `<text x="${W / 2}" y="${H / 2}" text-anchor="middle" class="axis" style="font-size:14px;fill:var(--ink-2)">${esc(msg)}</text>`;
}
