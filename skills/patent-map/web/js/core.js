/* 常量、共享状态、通用工具 */
const VIEWS = [
  { id: "terrain", name: "地形沙盘" },
  { id: "bubble", name: "申请人四象限" },
  { id: "citation", name: "引证网络" },
  { id: "matrix", name: "技术功效矩阵" },
  { id: "dashboard", name: "统计仪表盘" },
  { id: "features", name: "权要特征" },
];
const STAGE_VIEWS = new Set(["terrain", "bubble", "citation"]);
/* 分类色：领域、申请人共用同一组，跨视图同色 */
const CAT_COLORS = ["#1F4E79", "#0F8B8D", "#6C5DD3", "#C2416C", "#D97706", "#2F80ED", "#15803D", "#9F1239"];
const CAT_COLORS_DARK = ["#8DB8EC", "#3CC2C4", "#9C90F0", "#EE7FA3", "#F0B24A", "#6AA8F7", "#4ADE80", "#F48FB1"];
const ASG_KEEP = 7;
const ASG_OTHER = "其他申请人";
const AXIS_OTHER = "其他";
const MAP_W = 960;
const MAP_H = 520;
const REPO_SLUG = "handsomestWei/patent-disclosure-skill";

let DATA = { patents: [], domains: [], ipc_titles: {}, ipc_version: "", source: "", vault: "", vault_count: 0, embedding: {} };
let DOMAIN_KEYS = [];
let DOMAIN_IX = {};
let TERRAIN = { pts: [], clusters: [], field: null, valley: null, key: "" };
let colorCache = {};

const store = {
  get(k, d) { try { const v = localStorage.getItem("pm:" + k); return v == null ? d : JSON.parse(v); } catch (e) { return d; } },
  set(k, v) { try { localStorage.setItem("pm:" + k, JSON.stringify(v)); } catch (e) { /* file:// 下部分浏览器禁用存储 */ } },
};

const S = {
  view: VIEWS.some((v) => v.id === store.get("view", "terrain")) ? store.get("view", "terrain") : "terrain",
  domain: "",
  sel: null,
  hist: [],
  list: [],
  hover: null,
  mode3d: store.get("mode3d", true),
  axes: { x: "", y: "" },
  edges: { cite: true, near: true },
  mx: "te",
  dash: "assignee",
  railOff: store.get("railOff", false),
  q: "",
  qIx: -1,
};

const I = {
  info: '<svg class="i" viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/><path d="M12 11v5M12 8h.01"/></svg>',
  close: '<svg class="i" viewBox="0 0 24 24"><path d="M6 6l12 12M18 6 6 18"/></svg>',
  copy: '<svg class="i" viewBox="0 0 24 24"><rect x="9" y="9" width="11" height="11" rx="2"/><path d="M5 15V5a2 2 0 0 1 2-2h10"/></svg>',
  check: '<svg class="i" viewBox="0 0 24 24"><path d="m5 12 5 5 9-10"/></svg>',
  warn: '<svg class="i" viewBox="0 0 24 24"><path d="M12 3 2 20h20z"/><path d="M12 10v4M12 17h.01"/></svg>',
  up: '<svg class="i" viewBox="0 0 24 24"><path d="m6 15 6-6 6 6"/></svg>',
  down: '<svg class="i" viewBox="0 0 24 24"><path d="m6 9 6 6 6-6"/></svg>',
  target: '<svg class="i" viewBox="0 0 24 24"><circle cx="12" cy="12" r="8"/><circle cx="12" cy="12" r="3"/></svg>',
  ext: '<svg class="i" viewBox="0 0 24 24"><path d="M14 4h6v6"/><path d="M20 4 10 14"/><path d="M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5"/></svg>',
  plus: '<svg class="i" viewBox="0 0 24 24"><path d="M12 5v14M5 12h14"/></svg>',
  minus: '<svg class="i" viewBox="0 0 24 24"><path d="M5 12h14"/></svg>',
  fit: '<svg class="i" viewBox="0 0 24 24"><path d="M4 9V4h5M15 4h5v5M20 15v5h-5M9 20H4v-5"/></svg>',
  sun: '<svg class="i" viewBox="0 0 24 24"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/></svg>',
  moon: '<svg class="i" viewBox="0 0 24 24"><path d="M20 14.5A8 8 0 0 1 9.5 4 8 8 0 1 0 20 14.5z"/></svg>',
  auto: '<svg class="i" viewBox="0 0 24 24"><circle cx="12" cy="12" r="8"/><path d="M12 4a8 8 0 0 1 0 16z" fill="currentColor"/></svg>',
  github: '<svg viewBox="0 0 16 16" aria-hidden="true"><path fill="currentColor" d="M8 0C3.58 0 0 3.58 0 8c0 3.54 2.29 6.53 5.47 7.59.4.07.55-.17.55-.38 0-.19-.01-.82-.01-1.49-2.01.37-2.53-.49-2.69-.94-.09-.23-.48-.94-.82-1.13-.28-.15-.68-.52-.01-.53.63-.01 1.08.58 1.23.82.72 1.21 1.87.87 2.33.66.07-.52.28-.87.51-1.07-1.78-.2-3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82A7.65 7.65 0 0 1 8 4.84c.68 0 1.36.09 2 .26 1.53-1.04 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.27.82 2.15 0 3.07-1.87 3.75-3.65 3.95.29.25.54.73.54 1.48 0 1.07-.01 1.93-.01 2.2 0 .21.15.46.55.38A8.01 8.01 0 0 0 16 8c0-4.42-3.58-8-8-8z"/></svg>',
  star: '<svg viewBox="0 0 16 16" aria-hidden="true"><path fill="currentColor" d="M8 .25a.75.75 0 0 1 .673.418l1.882 3.815 4.21.612a.75.75 0 0 1 .416 1.279l-3.046 2.97.719 4.192a.75.75 0 0 1-1.088.791L8 12.347l-3.766 1.98a.75.75 0 0 1-1.088-.79l.72-4.194L.818 6.374a.75.75 0 0 1 .416-1.28l4.21-.611L7.327.668A.75.75 0 0 1 8 .25z"/></svg>',
  fork: '<svg viewBox="0 0 16 16" aria-hidden="true"><path fill="currentColor" d="M5 5.372v.878c0 .414.336.75.75.75h4.5a.75.75 0 0 0 .75-.75v-.878a2.25 2.25 0 1 1 1.5 0v.878a2.25 2.25 0 0 1-2.25 2.25h-1.5v2.128a2.251 2.251 0 1 1-1.5 0V8.5h-1.5A2.25 2.25 0 0 1 3.5 6.25v-.878a2.25 2.25 0 1 1 1.5 0ZM5 3.25a.75.75 0 1 0-1.5 0 .75.75 0 0 0 1.5 0Zm6.5.75a.75.75 0 1 0 0-1.5.75.75 0 0 0 0 1.5Zm-3 8.75a.75.75 0 1 0-1.5 0 .75.75 0 0 0 1.5 0Z"/></svg>',
  doc: '<svg class="i" viewBox="0 0 24 24"><path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5"/><path d="M9 13h6M9 17h6"/></svg>',
  back: '<svg class="i" viewBox="0 0 24 24"><path d="M14 6l-6 6 6 6"/></svg>',
};

const $ = (sel, el) => (el || document).querySelector(sel);
const $$ = (sel, el) => Array.from((el || document).querySelectorAll(sel));
const MOD = /Mac|iPhone|iPad/.test(navigator.platform || "") ? "⌘" : "Ctrl"; // 提示文案里的修饰键
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const r1 = (n) => Math.round(n * 10) / 10;

/* ---------- 主题与配色 ---------- */

function isDark() { return document.documentElement.dataset.theme === "dark"; }

function buildDomainIndex() {
  const n = {};
  DATA.patents.forEach((p) => { const k = p.domain || "未分类"; n[k] = (n[k] || 0) + 1; });
  DOMAIN_KEYS = Object.keys(n).sort((a, b) => n[b] - n[a] || a.localeCompare(b, "zh"));
  DOMAIN_IX = {};
  DOMAIN_KEYS.forEach((k, i) => { DOMAIN_IX[k] = i; });
  const style = document.getElementById("domain-css") || Object.assign(document.createElement("style"), { id: "domain-css" });
  const slots = (list) => list.map((c, i) => `--c${i}:${c}`).join(";");
  const alias = DOMAIN_KEYS.map((_, i) => `--d${i}:var(--c${i % CAT_COLORS.length})`).join(";");
  style.textContent = `:root{${slots(CAT_COLORS)};${alias}}[data-theme="dark"]{${slots(CAT_COLORS_DARK)}}`;
  if (!style.parentNode) document.head.appendChild(style);
}

const domainIx = (name) => DOMAIN_IX[name || "未分类"] ?? 0;
/* 领域色：同一领域在各视图同色 */
const domainVar = (name) => `var(--d${domainIx(name)})`;
const catVar = (i) => `var(--c${i % CAT_COLORS.length})`;

function cssColor(name) {
  const key = (isDark() ? "d:" : "l:") + name;
  if (colorCache[key]) return colorCache[key];
  const v = getComputedStyle(document.documentElement).getPropertyValue(name).trim();
  let out = [128, 128, 128];
  const hex = v.match(/^#([0-9a-f]{2})([0-9a-f]{2})([0-9a-f]{2})$/i);
  if (hex) out = [1, 2, 3].map((i) => parseInt(hex[i], 16));
  else {
    const m = v.match(/^rgba?\(([^)]+)\)$/);
    const p = (m ? m[1] : v).split(/[,\s/]+/).filter(Boolean).map(Number);
    if (p.length >= 3 && p.every((x) => Number.isFinite(x))) out = p.slice(0, 3);
  }
  colorCache[key] = out;
  return out;
}
const rgb = (c, a) => (a == null ? `rgb(${c[0]},${c[1]},${c[2]})` : `rgba(${c[0]},${c[1]},${c[2]},${a})`);

function assigneePalette(counts) {
  const ranked = Object.entries(counts).sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0], "zh"));
  const lump = ranked.length > ASG_KEEP + 1;
  const keep = ranked.slice(0, lump ? ASG_KEEP : ranked.length);
  const rest = lump ? ranked.slice(ASG_KEEP) : [];
  const colorOf = {};
  keep.forEach(([name], i) => { colorOf[name] = catVar(i); });
  if (rest.length) colorOf[ASG_OTHER] = "var(--other)";
  const names = keep.map((r) => r[0]).concat(rest.length ? [ASG_OTHER] : []);
  const bucket = (name) => (colorOf[name] ? name : ASG_OTHER);
  return { colorOf, bucket, names, rest };
}

/* ---------- 文本 ---------- */

function mdInline(s) {
  let t = esc(s);
  t = t.replace(/`([^`]+)`/g, "<code>$1</code>");
  t = t.replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
  t = t.replace(/__([^_]+)__/g, "<strong>$1</strong>");
  t = t.replace(/(^|[^*])\*([^*\n]+)\*(?!\*)/g, "$1<em>$2</em>");
  return t;
}

function plainText(s, n) {
  const t = String(s ?? "")
    .replace(/\*\*([^*]+)\*\*/g, "$1")
    .replace(/__([^_]+)__/g, "$1")
    .replace(/\*([^*]+)\*/g, "$1")
    .replace(/`([^`]+)`/g, "$1");
  return n ? t.slice(0, n) : t;
}

function shortLabel(s, n) {
  const t = String(s || "");
  return t.length > n ? t.slice(0, n - 1) + "…" : t;
}

function folderName(path) {
  return String(path || "").replace(/\\/g, "/").split("/").filter(Boolean).pop() || "";
}

/* 术语表里的 [[Research/术语/xx 会带出路径和反斜杠，只留最后一段 */
function cleanTerm(t) {
  const raw = String(t ?? "").trim();
  const parts = raw.replace(/\[\[|\]\]/g, "").split(/[\\/]/).map((x) => x.trim()).filter(Boolean);
  return parts.pop() || raw;
}

function patentTitle(p) {
  return (p.invention_title || String(p.title || "").replace(/^专利解读[:：]\s*/, "") || p.pub || "").trim();
}

function patentKind(pub) {
  const s = String(pub || "").toUpperCase().replace(/\s/g, "");
  if (/U\d?$/.test(s)) return "实用新型";
  if (/S$/.test(s)) return "外观设计";
  if (/^CN/.test(s)) {
    if (/B\d?$/.test(s)) return "发明授权";
    if (/A\d?$/.test(s)) return "发明申请";
    return "中国专利";
  }
  if (/^(US|EP|WO|JP|KR)/.test(s)) return "国外专利";
  return "";
}

function shortAssignee(name) {
  return String(name || "")
    .replace(/股份有限公司|有限责任公司|有限公司|集团有限公司/g, "")
    .replace(/（.*?）|\(.*?\)/g, "")
    .trim()
    .slice(0, 12) || "未标";
}

/* ---------- IPC ---------- */

function ipcPrefix(p) {
  const c = (p && p.ipc_codes && p.ipc_codes[0]) || (p && p.ipc) || "";
  const s = String(c).replace(/\s/g, "").toUpperCase();
  const m = s.match(/^([A-HY]\d{2}[A-Z])/);
  return m ? m[1] : AXIS_OTHER;
}

function ipcPrefixesOf(p) {
  const codes = (p.ipc_codes && p.ipc_codes.length ? p.ipc_codes : [p.ipc]).filter(Boolean);
  const out = [...new Set(codes.map((c) => ipcPrefix({ ipc_codes: [c], ipc: c })))];
  return out.length ? out : [AXIS_OTHER];
}

function ipcZhTitle(code) {
  if (!code || code === AXIS_OTHER) return "";
  const t = (DATA.ipc_titles || {})[code];
  return typeof t === "string" ? t.trim() : "";
}

function ipcAxisLabel(code) {
  const zh = ipcZhTitle(code);
  return zh ? `${code} ${zh}` : code;
}

/* ---------- 取数 ---------- */

function yearOf(p) {
  const d = String(p.filing_date || p.publication_date || "").slice(0, 4);
  return /^\d{4}$/.test(d) ? d : "未标年";
}

const firstAssignee = (p) => (p.assignees && p.assignees[0]) || "未标申请人";
const findPub = (pub) => DATA.patents.find((p) => p.pub === pub);
const hasSemantic = () => DATA.patents.some((p) => typeof p.x === "number" && typeof p.y === "number");

function domainCatalog() {
  if (Array.isArray(DATA.domains) && DATA.domains.length) return DATA.domains;
  const map = new Map();
  DATA.patents.forEach((p) => {
    const name = p.domain || "未分类";
    const id = p.domain_id || name;
    const row = map.get(id) || { id, name, count: 0 };
    row.count += 1;
    map.set(id, row);
  });
  return [...map.values()].sort((a, b) => b.count - a.count || a.name.localeCompare(b.name, "zh"));
}

function currentDomain() {
  if (!S.domain) return null;
  return domainCatalog().find((d) => d.id === S.domain || d.name === S.domain) || null;
}

/* 领域筛选对所有视图生效；地形另用全库铺底、领域外淡出 */
function viewPatents() {
  if (!S.domain) return DATA.patents;
  const d = currentDomain();
  if (!d) return DATA.patents;
  return DATA.patents.filter((p) => (p.domain_id || "") === d.id || (p.domain || "未分类") === d.name);
}

function countAssignees(patents) {
  const asg = {};
  patents.forEach((p) => { const a = firstAssignee(p); asg[a] = (asg[a] || 0) + 1; });
  return asg;
}

function yearSpanLabel(patents) {
  const years = patents
    .map((p) => parseInt(yearOf(p), 10))
    .filter((y) => Number.isFinite(y) && y > 1900);
  if (!years.length) return "—";
  const min = Math.min(...years);
  const max = Math.max(...years);
  return min === max ? String(min) : `${min}–${max}`;
}

function ipcTop(patents, n) {
  const c = {};
  patents.forEach((p) => ipcPrefixesOf(p).forEach((k) => { c[k] = (c[k] || 0) + 1; }));
  return Object.entries(c)
    .filter(([k]) => k !== AXIS_OTHER)
    .sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]))
    .slice(0, n)
    .map(([code, m]) => ({ code, n: m, zh: ipcZhTitle(code) }));
}

/* 库内引证边：两端都已读才算 */
function citeStats(patents) {
  const pubs = new Set(patents.map((p) => p.pub));
  const edges = new Set();
  let withCite = 0;
  patents.forEach((p) => {
    const cited = (p.cited_pubs || []).filter((c) => pubs.has(c));
    if ((p.cited_pubs || []).length) withCite += 1;
    cited.forEach((c) => edges.add([p.pub, c].sort().join("|")));
  });
  return { edges: [...edges].map((k) => k.split("|")), withCite };
}

function formatCount(n) {
  if (!Number.isFinite(n)) return "";
  if (n >= 10000) return `${(n / 1000).toFixed(n % 1000 ? 1 : 0).replace(/\.0$/, "")}k`;
  if (n >= 1000) return `${(n / 1000).toFixed(1).replace(/\.0$/, "")}k`;
  return String(n);
}

/* ---------- SVG ---------- */

function donutSlice(cx, cy, r0, r1, a0, a1) {
  const large = a1 - a0 > Math.PI ? 1 : 0;
  const p = (r, a) => [cx + r * Math.cos(a), cy + r * Math.sin(a)];
  const [x0, y0] = p(r1, a0);
  const [x1, y1] = p(r1, a1);
  const [x2, y2] = p(r0, a1);
  const [x3, y3] = p(r0, a0);
  return `M ${x0} ${y0} A ${r1} ${r1} 0 ${large} 1 ${x1} ${y1} L ${x2} ${y2} A ${r0} ${r0} 0 ${large} 0 ${x3} ${y3} Z`;
}

/* 环形图：segs = [{ n, color }] */
function ringSvg(segs, opts) {
  const o = opts || {};
  const size = o.size || 92;
  const R = o.r || 34;
  const w = o.w || 10;
  const c = size / 2;
  const live = segs.filter((x) => x.n > 0);
  const total = live.reduce((s, x) => s + x.n, 0) || 1;
  const L = 2 * Math.PI * R;
  const gap = live.length > 1 ? 2 : 0;
  let off = 0;
  const arcs = live.map((x) => {
    const len = (L * x.n) / total;
    const el = `<circle cx="${c}" cy="${c}" r="${R}" fill="none" style="stroke:${x.color}" stroke-width="${w}" stroke-dasharray="${Math.max(len - gap, 0.4).toFixed(2)} ${L.toFixed(2)}" stroke-dashoffset="${(-off).toFixed(2)}" transform="rotate(-90 ${c} ${c})"/>`;
    off += len;
    return el;
  }).join("");
  const mid = c + (o.sub ? -3 : 5);
  return `<svg class="ring" viewBox="0 0 ${size} ${size}" aria-hidden="true"><circle cx="${c}" cy="${c}" r="${R}" fill="none" style="stroke:var(--line)" stroke-width="${w}"/>${arcs}<text x="${c}" y="${mid}" text-anchor="middle" style="font:600 ${o.big || 16}px var(--font);fill:var(--ink)">${esc(o.center ?? total)}</text>${o.sub ? `<text x="${c}" y="${c + 14}" text-anchor="middle" style="font-size:10.5px;fill:var(--ink-3)">${esc(o.sub)}</text>` : ""}</svg>`;
}

function mapPoint(p, w, h, pad) {
  const x = pad + (typeof p.x === "number" ? p.x : 0.5) * (w - 2 * pad);
  const y = pad + (typeof p.y === "number" ? p.y : 0.5) * (h - 2 * pad);
  return { x, y };
}

function clearSvg() {
  const svg = $("#chart");
  while (svg.firstChild) svg.removeChild(svg.firstChild);
  return svg;
}

function svgEl(name, attrs) {
  const el = document.createElementNS("http://www.w3.org/2000/svg", name);
  Object.entries(attrs).forEach(([k, v]) => el.setAttribute(k, v));
  return el;
}

/* SVG 的 viewBox 就是视口像素；屏幕坐标扣掉相机（.cam）的平移缩放即是图内坐标 */
function svgPoint(svg, ev) {
  const r = svg.closest(".viewport").getBoundingClientRect();
  return { x: (ev.clientX - r.left - camState.x) / camState.k, y: (ev.clientY - r.top - camState.y) / camState.k };
}
