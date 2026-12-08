(function () {
'use strict';

const D = JSON.parse(document.getElementById('fence-data').textContent);
const $ = (s, el) => (el || document).querySelector(s);
const $$ = (s, el) => Array.from((el || document).querySelectorAll(s));
const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

const ZH = D.dict || {};
const CLS_ZH = Object.assign({}, ZH.role, ZH.n_class);
const CLS_HINT = ZH.n_class_hint || {};
const CLASS_ORDER = (ZH.order && ZH.order.n_class) || Object.keys(ZH.n_class || {});
const TYPE_ZH = ZH.patent_type || {};
const TYPE_SHORT = ZH.patent_type_short || {};
const BATCH_ZH = ZH.batch || {};
const BATCHES = (ZH.order && ZH.order.batch) || Object.keys(BATCH_ZH);
const ST = {};
Object.keys(ZH.route_status || {}).forEach(k => {
  ST[k] = { zh: ZH.route_status[k], long: (ZH.route_status_long || {})[k] || ZH.route_status[k] };
});
const ST_ORDER = (ZH.order && ZH.order.route_status) || Object.keys(ST);
const ST_RANK = { idle: -1, blocked: 0, planned: 1, pending: 2, open: 3 };
const DENS = ZH.density || {};
const DENS_SHORT = ZH.density_short || {};
const COM = ZH.commercial || {};
const SOURCE_ZH = ZH.source_kind || {};
const EX = ZH.existing || {};
const VIEWS = ((ZH.order && ZH.order.view) || Object.keys(ZH.view || {})).map(id => ({ id, name: (ZH.view || {})[id] || id }));

const I = {
  info: '<svg class="i" viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/><path d="M12 11v5M12 8h.01"/></svg>',
  close: '<svg class="i" viewBox="0 0 24 24"><path d="M6 6l12 12M18 6 6 18"/></svg>',
  copy: '<svg class="i" viewBox="0 0 24 24"><rect x="9" y="9" width="11" height="11" rx="2"/><path d="M5 15V5a2 2 0 0 1 2-2h10"/></svg>',
  check: '<svg class="i" viewBox="0 0 24 24"><path d="m5 12 5 5 9-10"/></svg>',
  x: '<svg class="i" viewBox="0 0 24 24"><path d="M6 6l12 12M18 6 6 18"/></svg>',
  warn: '<svg class="i" viewBox="0 0 24 24"><path d="M12 3 2 20h20z"/><path d="M12 10v4M12 17h.01"/></svg>',
  caret: '<svg class="i" viewBox="0 0 24 24"><path d="m6 9 6 6 6-6"/></svg>',
  target: '<svg class="i" viewBox="0 0 24 24"><circle cx="12" cy="12" r="8"/><circle cx="12" cy="12" r="3"/></svg>',
  flask: '<svg class="i" viewBox="0 0 24 24"><path d="M9 3h6M10 3v6l-5 9a2 2 0 0 0 1.7 3h10.6a2 2 0 0 0 1.7-3l-5-9V3"/><path d="M7.5 15h9"/></svg>',
  reset: '<svg class="i" viewBox="0 0 24 24"><path d="M3 12a9 9 0 1 0 3-6.7"/><path d="M3 4v5h5"/></svg>',
  shield: '<svg class="i" viewBox="0 0 24 24"><path d="M12 3 4 6v6c0 4.5 3.4 8.3 8 9 4.6-.7 8-4.5 8-9V6z"/></svg>',
  sun: '<svg class="i" viewBox="0 0 24 24"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/></svg>',
  moon: '<svg class="i" viewBox="0 0 24 24"><path d="M20 14.5A8 8 0 0 1 9.5 4 8 8 0 1 0 20 14.5z"/></svg>',
  auto: '<svg class="i" viewBox="0 0 24 24"><circle cx="12" cy="12" r="8"/><path d="M12 4a8 8 0 0 1 0 16z" fill="currentColor"/></svg>',
  github: '<svg viewBox="0 0 16 16" aria-hidden="true"><path fill="currentColor" d="M8 0C3.58 0 0 3.58 0 8c0 3.54 2.29 6.53 5.47 7.59.4.07.55-.17.55-.38 0-.19-.01-.82-.01-1.49-2.01.37-2.53-.49-2.69-.94-.09-.23-.48-.94-.82-1.13-.28-.15-.68-.52-.01-.53.63-.01 1.08.58 1.23.82.72 1.21 1.87.87 2.33.66.07-.52.28-.87.51-1.07-1.78-.2-3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82A7.65 7.65 0 0 1 8 4.84c.68 0 1.36.09 2 .26 1.53-1.04 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.27.82 2.15 0 3.07-1.87 3.75-3.65 3.95.29.25.54.73.54 1.48 0 1.07-.01 1.93-.01 2.2 0 .21.15.46.55.38A8.01 8.01 0 0 0 16 8c0-4.42-3.58-8-8-8z"/></svg>',
  star: '<svg viewBox="0 0 16 16" aria-hidden="true"><path fill="currentColor" d="M8 .25a.75.75 0 0 1 .673.418l1.882 3.815 4.21.612a.75.75 0 0 1 .416 1.279l-3.046 2.97.719 4.192a.75.75 0 0 1-1.088.791L8 12.347l-3.766 1.98a.75.75 0 0 1-1.088-.79l.72-4.194L.818 6.374a.75.75 0 0 1 .416-1.28l4.21-.611L7.327.668A.75.75 0 0 1 8 .25z"/></svg>',
  fork: '<svg viewBox="0 0 16 16" aria-hidden="true"><path fill="currentColor" d="M5 5.372v.878c0 .414.336.75.75.75h4.5a.75.75 0 0 0 .75-.75v-.878a2.25 2.25 0 1 1 1.5 0v.878a2.25 2.25 0 0 1-2.25 2.25h-1.5v2.128a2.251 2.251 0 1 1 -1.5 0V8.5h-1.5A2.25 2.25 0 0 1 3.5 6.25v-.878a2.25 2.25 0 1 1 1.5 0ZM5 3.25a.75.75 0 1 0-1.5 0 .75.75 0 0 0 1.5 0Zm6.5.75a.75.75 0 1 0 0-1.5 .75.75 0 0 0 0 1.5Zm-3 8.75a.75.75 0 1 0-1.5 0 .75.75 0 0 0 1.5 0Z"/></svg>'
};

const store = {
  get(k, d) { try { const v = localStorage.getItem('pf:' + k); return v == null ? d : JSON.parse(v); } catch (e) { return d; } },
  set(k, v) { try { localStorage.setItem('pf:' + k, JSON.stringify(v)); } catch (e) { /* file:// 下部分浏览器禁用存储 */ } }
};

const nodes = D.nodes;
const nodeById = Object.fromEntries(nodes.map(n => [n.id, n]));
const cores = nodes.filter(n => n.role === 'core');
const sats = nodes.filter(n => n.role === 'satellite');
const deps = D.deps;
const depById = Object.fromEntries(deps.map(d => [d.id, d]));
const routes = D.routes;
const routeById = Object.fromEntries(routes.map(r => [r.id, r]));
const featById = Object.fromEntries(D.features.map(f => [f.id, f]));
const MX = D.matrix;
const meanById = Object.fromEntries(MX.means.map(m => [m.id, m]));
const effById = Object.fromEntries(MX.effects.map(e => [e.id, e]));
const byBatch = (a, b) => BATCHES.indexOf(a.batch) - BATCHES.indexOf(b.batch) || a.id.localeCompare(b.id, 'zh', { numeric: true });

const S = {
  view: VIEWS.some(v => v.id === store.get('view', 'ring')) ? store.get('view', 'ring') : 'ring',
  batch: new Set(BATCHES),
  whatif: false,
  off: new Set(),
  sel: null,
  rst: new Set(ST_ORDER),
  drawn: false
};

/* ---------- 规则 ---------- */

function batchOf(id) {
  if (nodeById[id]) return nodeById[id].batch;
  const d = depById[id];
  return d && nodeById[d.core] ? nodeById[d.core].batch : 'now';
}
function isOff(id) {
  if (S.off.has(id)) return true;
  const d = depById[id];
  if (!d) return false;
  return S.off.has(d.core) || (d.parent !== d.core && isOff(d.parent));
}
function statusOf(r) {
  const act = r.blockers.filter(b => !isOff(b.id));
  if (act.some(b => b.batch === 'now')) return 'blocked';
  if (act.length) return 'planned';
  if (r.commercial === 'unknown') return 'pending';
  if (r.commercial === 'no') return 'idle';
  return 'open';
}
function leaked(r) { return S.whatif && ST_RANK[statusOf(r)] > ST_RANK[r.status]; }
function activeBlocker(r) { return r.blockers.find(b => !isOff(b.id)) || null; }
function routesBlockedBy(id) {
  const ids = new Set([id]);
  if (nodeById[id] && nodeById[id].role === 'core') deps.filter(d => d.core === id).forEach(d => ids.add(d.id));
  return routes.filter(r => r.blockers.some(b => ids.has(b.id)));
}
// 已挡：挡住它的本轮节点全是既有核心时，是「权要已经挡住」，不是「本轮提交后才挡住」。
function statusLong(r) {
  const st = statusOf(r);
  if (st !== 'blocked') return ST[st].long;
  const nowB = r.blockers.filter(b => !isOff(b.id) && b.batch === 'now');
  return nowB.length && nowB.every(b => nodeById[b.id] && nodeById[b.id].existing) ? (EX.blocked_by_core || ST[st].long) : ST[st].long;
}
function coverage() {
  const c = { blocked: 0, planned: 0, open: 0, pending: 0, idle: 0 };
  routes.forEach(r => { c[statusOf(r)]++; });
  c.considered = routes.length - c.idle;
  return c;
}
function nowNodes() { return nodes.filter(n => n.batch === 'now' && !n.existing); }
function nodeTitle(id) {
  if (nodeById[id]) return nodeById[id].title;
  if (depById[id]) return depById[id].text;
  return id;
}
function clsOf(id) {
  if (nodeById[id]) return nodeById[id].cls;
  return 'core';
}

/* ---------- 小部件 ---------- */

function nid(id) {
  const n = nodeById[id];
  if (n) return `<span class="nid k-${n.cls} ${n.batch === 'now' ? '' : n.batch}">${esc(id)}</span>`;
  return `<span class="nid k-core next">${esc(id)}</span>`;
}
function ptype(t) { return `<span class="ptype">${TYPE_ZH[t] || t}</span>`; }
function batchTag(b) { return `<span class="tg ${b === 'now' ? 's-blocked' : b === 'next' ? 's-planned' : 's-pending'}">${BATCH_ZH[b]}</span>`; }
function stTag(st) { return `<span class="tg s-${st}">${ST[st].zh}</span>`; }
// 既有核心（已申请 / 已授权）不按批次显示；disclosure_md 是这一件写出后的交底稿路径。
function batchTagOf(id, b) { const n = nodeById[id]; return n && n.existing ? `<span class="tg k k-core">${EX.core_tag || ''}</span>` : batchTag(b); }
function disclosureTag(n) { return n.disclosure_md ? '<span class="tg s-blocked">已出稿</span>' : ''; }
function clsTag(cls) { return `<span class="tg k k-${cls}">${CLS_ZH[cls]}</span>`; }
function routePill(r) {
  const st = statusOf(r);
  return `<button class="pill s-${st}" data-route="${r.id}" title="${esc(r.path)}"><span class="sw"></span>${r.id}</button>`;
}
function idPill(id) {
  if (routeById[id]) return routePill(routeById[id]);
  const cls = clsOf(id);
  const attr = nodeById[id] ? `data-node="${id}"` : `data-dep="${id}"`;
  return `<button class="pill k-${cls}" ${attr} title="${esc(nodeTitle(id))}"><span class="sw"></span>${esc(id)}</button>`;
}
function cellPill(key) {
  const [m, e] = key.split('|');
  const c = MX.cells[key];
  return `<button class="pill" data-cell="${key}" title="${esc((meanById[m] || {}).label)} × ${esc((effById[e] || {}).label)}">${esc(m)}×${esc(e)} · ${DENS_SHORT[c.density] || ''}</button>`;
}
function formatCount(n) {
  if (!Number.isFinite(n)) return '';
  if (n >= 1000) return (n / 1000).toFixed(1).replace(/\.0$/, '') + 'k';
  return String(n);
}
function wrapText(text, n) {
  const out = [];
  let s = String(text || '');
  while (s.length > n) { out.push(s.slice(0, n)); s = s.slice(n); }
  if (s) out.push(s);
  return out;
}
function short(text, n) { const s = String(text || ''); return s.length > n ? s.slice(0, n - 1) + '…' : s; }

/* ---------- 顶部 ---------- */

function renderHead() {
  const m = D.meta;
  $('#h-title').textContent = m.case_title;
  const nowN = nowNodes().length;
  const exN = cores.filter(c => c.existing).length;
  $('#h-meta').innerHTML = [
    '<span class="chip-scene">保护型 1+N</span>',
    `<span>核心 ${cores.length}${exN ? `（已申请 ${exN}）` : ''} · 外围 ${sats.length}</span>`,
    `<span>本轮 ${nowN} 件</span>`,
    `<span>绕行路线 ${routes.length} 条</span>`,
    `<span>生成于 ${esc(m.generated)}</span>`
  ].join('');
  $('#notice').innerHTML = `${I.info}<span><b>立项草案，不是价值评估或法律意见。</b>${esc(m.geography_note)}本页只作展示；确认写哪几件，请在对话里回复。</span><span class="grow"></span><span class="hint">点任意节点看详情 · <kbd>1</kbd>–<kbd>5</kbd> 切换页签 · <kbd>W</kbd> 推演</span>`;
  renderRepo();
  themeIcon();
}

function renderRepo() {
  const repo = D.meta.repo || {};
  const box = $('#gh');
  if (!repo.url) { box.hidden = true; return; }
  const stars = formatCount(repo.stars);
  const forks = formatCount(repo.forks);
  const starTitle = stars ? `生成时 ${repo.stars} stars，点击前往 Star` : 'Star 仓库';
  box.innerHTML = `<a class="gh-btn" href="${esc(repo.url)}" target="_blank" rel="noopener noreferrer" title="技能仓库">${I.github}<span class="gh-t">GitHub</span></a>`
    + `<a class="gh-btn star" href="${esc(repo.url)}/stargazers" target="_blank" rel="noopener noreferrer" title="${esc(starTitle)}">${I.star}<span>${stars || 'Star'}</span></a>`
    + `<a class="gh-btn" href="${esc(repo.url)}/fork" target="_blank" rel="noopener noreferrer" title="Fork 仓库">${I.fork}<span>${forks || 'Fork'}</span></a>`;
  box.hidden = false;
}

function donut(c) {
  const segs = [['blocked', c.blocked], ['planned', c.planned], ['pending', c.pending], ['open', c.open]];
  const total = segs.reduce((s, x) => s + x[1], 0) || 1;
  const R = 36;
  const L = 2 * Math.PI * R;
  let off = 0;
  const arcs = segs.filter(x => x[1]).map(([st, v]) => {
    const len = L * v / total;
    const gap = segs.filter(x => x[1]).length > 1 ? 2 : 0;
    const el = `<circle class="s-${st}" cx="46" cy="46" r="${R}" fill="none" style="stroke:var(--s)" stroke-width="11" stroke-dasharray="${Math.max(len - gap, 0.1)} ${L}" stroke-dashoffset="${-off}" transform="rotate(-90 46 46)"/>`;
    off += len;
    return el;
  }).join('');
  return `<svg viewBox="0 0 92 92" aria-hidden="true"><circle cx="46" cy="46" r="${R}" fill="none" style="stroke:var(--line)" stroke-width="11"/>${arcs}<text x="46" y="51" text-anchor="middle" style="font:600 15px var(--font);fill:var(--ink)">${Math.round(100 * c.blocked / (c.considered || 1))}%</text></svg>`;
}

function renderSummary() {
  const c = coverage();
  const cov = `<div class="card"><div class="card-h">${I.shield}绕行路线覆盖<span class="r">${S.whatif ? '<span class="tg s-planned">推演中</span>' : ''}</span></div>`
    + `<div class="cov">${donut(c)}<div><div class="big">${c.blocked}<small>/ ${c.considered} 条已挡</small></div>`
    + `<div class="sub">竞品商业上会走或尚不清楚的绕行路线里，被挡住的比例。</div>`
    + `<div class="cov-list">${['blocked', 'planned', 'open', 'pending'].map(st => `<span class="s-${st}"><i class="sw"></i>${ST[st].zh} ${c[st]}</span>`).join('')}</div></div></div></div>`;
  const now = nowNodes();
  const rest = BATCHES.slice(1).map(b => `${BATCH_ZH[b]} ${nodes.filter(n => n.batch === b).length} 件`).join(' · ');
  const nowCard = `<div class="card"><div class="card-h">本轮要写 · ${now.length} 件</div>`
    + `<div class="now-list">${now.map(n => `<button class="now-row" data-node="${n.id}">${nid(n.id)}${ptype(n.type)}<span class="t">${esc(n.title)}</span></button>`).join('') || '<div class="prose"><p>本轮没有要写的节点。</p></div>'}</div>`
    + `<div class="cov-list" style="grid-template-columns:1fr">${rest}</div></div>`;
  let verdict = '<div class="card"><div class="card-h">立项校验</div><div class="verdict s-pending"><span class="mark">' + I.info + '</span><div><b>尚未评分</b><p>评分后回写本页。</p></div></div></div>';
  if (D.score) {
    const tier = D.score.tier;
    const st = tier === 'open' ? 'blocked' : tier === 'borderline' ? 'planned' : 'open';
    const icon = tier === 'open' ? I.check : tier === 'borderline' ? I.warn : I.x;
    const title = tier === 'open' ? '推荐分件' : tier === 'borderline' ? '临界，不推荐拆多件' : '不推荐做 1+N';
    const bars = ['legal', 'technical', 'economic', 'fence'].map(g => {
      const e = D.score.earned[g] || 0;
      const mx = D.score.max[g] || 1;
      const zh = { legal: '法律', technical: '技术', economic: '经济', fence: '围栏' }[g];
      return `<span>${zh}</span><span class="bar ${g === 'fence' ? 'fence' : ''}"><i style="width:${Math.round(100 * e / mx)}%"></i></span><span class="mono">${e}/${mx}</span>`;
    }).join('');
    verdict = `<div class="card"><div class="card-h">立项校验</div><div class="verdict s-${st}"><span class="mark">${icon}</span><div><b>${title}</b><p>${esc(D.score.conclusion)}</p></div></div><div class="bars">${bars}</div></div>`;
  }
  const filing = `<div class="card filing"><div class="card-h">${I.warn}提交顺序</div><p>${esc(D.meta.filing_note || '本轮各件建议同日提交。')}</p><p>${esc(D.meta.geography_note)}</p><p style="opacity:.8">仅作提示，具体由代理人定。</p></div>`;
  $('#summary').innerHTML = cov + nowCard + verdict + filing;
}

function renderTabs() {
  $('#tabs').innerHTML = VIEWS.map((v, i) => `<button class="tab${S.view === v.id ? ' on' : ''}" data-view="${v.id}" role="tab">${v.name}<kbd>${i + 1}</kbd></button>`).join('');
}

function renderFilters() {
  let h = '';
  if (['ring', 'tree', 'matrix'].includes(S.view)) {
    h += `<div class="fgroup"><span class="lbl">批次</span>${BATCHES.map(b => `<button class="chip${S.batch.has(b) ? ' on' : ' off'}" data-batch="${b}">${BATCH_ZH[b]} ${nodes.filter(n => n.batch === b && !n.existing).length}</button>`).join('')}</div>`;
  }
  if (S.view === 'routes') {
    const c = coverage();
    h += `<div class="fgroup"><span class="lbl">状态</span>${ST_ORDER.filter(st => c[st]).map(st => `<button class="chip${S.rst.has(st) ? ' on' : ' off'}" data-rst="${st}"><span class="sw s-${st}"></span>${ST[st].zh} ${c[st]}</button>`).join('')}</div>`;
  }
  if (['ring', 'tree'].includes(S.view)) {
    h += `<div class="fgroup"><button class="chip warn${S.whatif ? ' on' : ''}" data-act="whatif" title="临时去掉某件，看哪条绕行路线会漏出">${I.flask}推演</button></div>`;
  }
  $('#filters').innerHTML = h;
  const bar = $('#whatif-bar');
  bar.hidden = !S.whatif;
  if (S.whatif) {
    const offs = [...S.off];
    bar.innerHTML = `${I.flask}<span><b>推演模式：</b>点保护圈或族树里的外围、从属或核心，临时去掉它，看哪条绕行路线会漏出。只是推演，不改变方案。</span><span class="grow"></span>`
      + (offs.length ? `<span>已去掉：</span>${offs.map(id => `<button class="pill" data-unoff="${id}">${esc(id)} ×</button>`).join('')}<button class="btn sm" data-act="reset">${I.reset}复位</button>` : '')
      + `<button class="btn sm" data-act="whatif">退出推演</button>`;
  }
}

/* ---------- 保护圈 ---------- */

const G = { center: 76, coreR: 112, depR: 166, bandIn: 232, bandOut: 294, satR: 263, satLabelR: 328, tailR: 428, node: 28, bead: 16 };
const rad = a => (a * Math.PI) / 180;
const norm = a => ((a % 360) + 360) % 360;
const cdist = (a, b) => { const d = Math.abs(norm(a) - norm(b)); return Math.min(d, 360 - d); };
const P = (r, a) => ({ x: +(r * Math.sin(rad(a))).toFixed(2), y: +(-r * Math.cos(rad(a))).toFixed(2) });
const inSec = (a, s0, s1) => (s1 - s0 >= 360 ? true : norm(a) >= s0 && norm(a) <= s1);

function arc(r, a0, a1, sweep) {
  const p0 = P(r, a0);
  const p1 = P(r, a1);
  const large = Math.abs(a1 - a0) > 180 ? 1 : 0;
  return `M${p0.x} ${p0.y} A${r} ${r} 0 ${large} ${sweep == null ? 1 : sweep} ${p1.x} ${p1.y}`;
}
function band(r0, r1, a0, a1) {
  const o0 = P(r1, a0), o1 = P(r1, a1), i1 = P(r0, a1), i0 = P(r0, a0);
  const large = a1 - a0 > 180 ? 1 : 0;
  return `M${o0.x} ${o0.y} A${r1} ${r1} 0 ${large} 1 ${o1.x} ${o1.y} L${i1.x} ${i1.y} A${r0} ${r0} 0 ${large} 0 ${i0.x} ${i0.y} Z`;
}
function pickSlot(target, used, gap, bad) {
  for (let step = 0; step <= 72; step++) {
    for (const sign of step ? [1, -1] : [1]) {
      const a = norm(target + sign * step * 5);
      if (!bad(a) && used.every(u => cdist(a, u) >= gap)) return a;
    }
  }
  return norm(target);
}
function widestGap(used, s0, s1, bad) {
  let best = s0 + (s1 - s0) / 2;
  let bestD = -1;
  for (let a = s0; a <= s1; a += 5) {
    if (bad(a)) continue;
    const d = used.length ? Math.min(...used.map(u => cdist(a, u))) : 999;
    if (d > bestD) { bestD = d; best = a; }
  }
  return best;
}

let LAYOUT = null;
function layoutRing() {
  if (LAYOUT) return LAYOUT;
  const L = { sat: {}, route: {}, dep: {}, sectors: [], cores: [] };
  CLASS_ORDER.forEach((cls, k) => {
    const a0 = k * 90 + 5;
    const a1 = (k + 1) * 90 - 5;
    const list = sats.filter(n => n.cls === cls).sort(byBatch);
    L.sectors.push({ cls, a0, a1, list });
    list.forEach((n, i) => { L.sat[n.id] = a0 + (a1 - a0) * (i + 0.5) / list.length; });
  });
  cores.forEach((c, i) => L.cores.push({ id: c.id, s0: (i * 360) / cores.length, s1: ((i + 1) * 360) / cores.length }));
  const satA = Object.values(L.sat);
  const nearSat = a => satA.some(s => cdist(a, s) < 13);
  const perSat = {};
  const groups = {};
  routes.forEach(r => {
    const sat = r.blockers.find(b => b.kind === 'sat');
    if (sat && L.sat[sat.id] != null) {
      const k = (perSat[sat.id] = (perSat[sat.id] || 0) + 1);
      L.route[r.id] = { a: L.sat[sat.id] + ([0, -9, 9, -18, 18][k - 1] || 0), anchor: 'sat', by: sat.id };
      return;
    }
    const b = r.blockers.find(x => x.kind === 'dep') || r.blockers.find(x => x.kind === 'core');
    const key = b ? (b.kind === 'core' ? b.id : depById[b.id].core) : '_free';
    (groups[key] = groups[key] || []).push(r);
  });
  const used = [];
  const keys = Object.keys(groups).sort((a, b) => (a === '_free') - (b === '_free'));
  keys.forEach(key => {
    const sec = L.cores.find(c => c.id === key) || { s0: 0, s1: 360 };
    groups[key].forEach(r => {
      const bad = a => nearSat(a) || !inSec(a, sec.s0, sec.s1);
      const target = widestGap(used, sec.s0, sec.s1, bad);
      const a = pickSlot(target, used, 18, bad);
      used.push(a);
      const b = r.blockers.find(x => x.kind === 'dep') || r.blockers.find(x => x.kind === 'core');
      L.route[r.id] = { a, anchor: b ? b.kind : 'free', by: b ? b.id : '' };
    });
  });
  const beadUsed = routes.filter(r => L.route[r.id].anchor !== 'sat' && L.route[r.id].anchor !== 'dep').map(r => L.route[r.id].a);
  deps.forEach(d => {
    const r = routes.find(x => L.route[x.id].by === d.id);
    if (r) { L.dep[d.id] = L.route[r.id].a; beadUsed.push(L.dep[d.id]); }
  });
  let rest = deps.filter(d => L.dep[d.id] == null);
  for (let guard = 0; rest.length && guard < 20; guard++) {
    rest = rest.filter(d => {
      const sec = L.cores.find(c => c.id === d.core) || { s0: 0, s1: 360 };
      const bad = a => !inSec(a, sec.s0, sec.s1);
      let target;
      if (depById[d.parent]) {
        if (L.dep[d.parent] == null) return true;
        target = L.dep[d.parent] + 15;
      } else {
        target = widestGap(beadUsed, sec.s0, sec.s1, bad);
      }
      const a = pickSlot(target, beadUsed, 14, bad);
      L.dep[d.id] = a;
      beadUsed.push(a);
      return false;
    });
  }
  LAYOUT = L;
  return L;
}

function routeEnd(r, st) {
  const L = layoutRing();
  const lay = L.route[r.id];
  if (st === 'open') return { r: G.center + 4, kind: 'open' };
  if (st === 'pending' || st === 'idle') return { r: G.bandOut + 36, kind: 'pending' };
  const b = activeBlocker(r);
  const kind = b ? b.kind : lay.anchor;
  if (kind === 'sat') return { r: G.satR + G.node + 6, kind: 'wall' };
  if (kind === 'dep') return { r: G.depR + G.bead + 6, kind: 'wall' };
  return { r: G.coreR + 10, kind: 'wall' };
}

function anchorOf(a, dist) {
  const s = Math.sin(rad(a));
  const c = Math.cos(rad(a));
  const anchor = s > 0.28 ? 'start' : s < -0.28 ? 'end' : 'middle';
  const dy = c > 0.6 ? -2 : c < -0.6 ? dist : 5;
  return { anchor, dy };
}

function ringSvg(opts) {
  const o = opts || {};
  const L = layoutRing();
  const parts = [];
  parts.push(`<defs>
    <marker id="ah-open" viewBox="0 0 10 10" refX="7" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 0 L10 5 L0 10 z" style="fill:var(--st-open)"/></marker>
    <radialGradient id="g-center" cx="50%" cy="45%" r="60%"><stop offset="0%" style="stop-color:var(--panel)"/><stop offset="100%" style="stop-color:var(--c-core-soft)"/></radialGradient>
  </defs>`);
  // 外围扇区
  L.sectors.forEach(sec => {
    const empty = !sec.list.length;
    parts.push(`<path class="k-${sec.cls}" d="${band(G.bandIn, G.bandOut, sec.a0, sec.a1)}" style="fill:var(--k);fill-opacity:${empty ? 0.03 : 0.08};stroke:var(--k);stroke-opacity:${empty ? 0.25 : 0.4};stroke-width:1.2${empty ? ';stroke-dasharray:4 4' : ''}"/>`);
    const mid = (sec.a0 + sec.a1) / 2;
    const bottom = mid > 90 && mid < 270;
    const id = `sp-${sec.cls}${o.print ? '-p' : ''}`;
    const r = bottom ? G.bandIn - 3 : G.bandIn - 13;
    parts.push(`<path id="${id}" d="${bottom ? arc(r, sec.a1 - 2, sec.a0 + 2, 0) : arc(r, sec.a0 + 2, sec.a1 - 2, 1)}" fill="none"/>`);
    const label = `${CLS_ZH[sec.cls]} · ${empty ? '暂无' : sec.list.length + ' 件'}`;
    parts.push(`<text class="sec-label k-${sec.cls}" style="fill:var(--k);opacity:${empty ? 0.55 : 1}"><textPath href="#${id}" startOffset="50%" text-anchor="middle">${label}</textPath></text>`);
  });
  // 从属环
  parts.push(`<circle r="${G.depR}" fill="none" style="stroke:var(--c-core);stroke-opacity:.35" stroke-width="1.4" stroke-dasharray="3 5"/>`);
  deps.forEach(d => {
    if (!depById[d.parent] || L.dep[d.parent] == null || L.dep[d.id] == null) return;
    const a0 = Math.min(L.dep[d.parent], L.dep[d.id]);
    const a1 = Math.max(L.dep[d.parent], L.dep[d.id]);
    parts.push(`<path class="dimmable" data-ids="${d.id} ${d.parent}" d="${arc(G.depR, a0, a1, 1)}" fill="none" style="stroke:var(--c-core);stroke-opacity:.55" stroke-width="3"/>`);
  });
  // 中心与核心墙
  parts.push(`<circle r="${G.center}" style="fill:url(#g-center);stroke:var(--line-2)" stroke-width="1"/>`);
  const target = String(D.meta.protect_target || D.meta.case_title).split(/\s*·\s*/);
  const lines = [];
  target.forEach((t, i) => wrapText(t, i === 0 ? 7 : 11).forEach(s => lines.push({ s, big: i === 0 })));
  const lh = lines.map(l => (l.big ? 19 : 15));
  let y = -((lh.reduce((a, b) => a + b, 0) + 16) / 2) + 12;
  parts.push(`<text text-anchor="middle" y="${y}" style="font-size:11px;fill:var(--ink-3);letter-spacing:.12em">保护对象</text>`);
  y += 20;
  lines.forEach((l, i) => {
    parts.push(`<text text-anchor="middle" y="${y}" style="font-size:${l.big ? 15 : 11.5}px;font-weight:${l.big ? 700 : 500};fill:var(--ink)">${esc(l.s)}</text>`);
    y += lh[i];
  });
  L.cores.forEach(c => {
    const n = nodeById[c.id];
    const st = isOff(c.id) ? ' off-node' : '';
    const dim = S.batch.has(n.batch) ? '' : ' batch-dim';
    const full = c.s1 - c.s0 >= 360;
    const d = full ? '' : arc(G.coreR, c.s0 + 3, c.s1 - 3, 1);
    const shape = full
      ? `<circle class="ring-hit" r="${G.coreR}" fill="none" style="stroke:var(--c-core)" stroke-width="15"/>`
      : `<path class="ring-hit" d="${d}" fill="none" style="stroke:var(--c-core)" stroke-width="15" stroke-linecap="round"/>`;
    const tid = `tp-${c.id}${o.print ? '-p' : ''}`;
    const tmid = full ? 0 : (c.s0 + c.s1) / 2;
    const text = `${c.id} 独权 · ${n.independent.map(f => f.id).join(' + ') || '必要特征'}`;
    parts.push(`<g class="g-node dimmable${st}${dim}" data-node="${c.id}" data-ids="${c.id}" tabindex="0" data-tip="core">
      <circle class="pulse" r="${G.coreR}" fill="none" style="stroke:var(--c-core);stroke-opacity:.18" stroke-width="26"/>
      ${shape}
      <path id="${tid}" d="${arc(G.coreR - 4, tmid - 62, tmid + 62, 1)}" fill="none"/>
      <text style="font-size:11px;font-weight:700;fill:var(--panel);letter-spacing:.04em"><textPath href="#${tid}" startOffset="50%" text-anchor="middle">${esc(text)}</textPath></text>
    </g>`);
  });
  // 从属珠
  deps.forEach(d => {
    const a = L.dep[d.id];
    if (a == null) return;
    const p = P(G.depR, a);
    const st = isOff(d.id) ? ' off-node' : '';
    const dim = S.batch.has(batchOf(d.id)) ? '' : ' batch-dim';
    parts.push(`<g class="g-node dimmable${st}${dim}" data-dep="${d.id}" data-ids="${d.id}" tabindex="0" transform="translate(${p.x} ${p.y})">
      <circle class="ring-hit" r="${G.bead}" style="fill:var(--panel);stroke:var(--c-core)" stroke-width="2.2"/>
      <text text-anchor="middle" y="4.5" style="font:700 12px var(--mono);fill:var(--c-core)">${esc(d.id)}</text>
    </g>`);
  });
  // 绕行路线
  const ordered = routes.slice().sort((a, b) => ST_RANK[statusOf(a)] - ST_RANK[statusOf(b)]);
  ordered.forEach((r, i) => {
    const lay = L.route[r.id];
    const st = statusOf(r);
    const end = routeEnd(r, st);
    const a = lay.a;
    const p0 = P(G.tailR, a);
    const p1 = P(end.r, a);
    const len = Math.hypot(p1.x - p0.x, p1.y - p0.y).toFixed(1);
    const anim = !o.print && !S.drawn ? ' draw' : '';
    const dim = r.blockers.length && r.blockers.every(b => !S.batch.has(b.batch)) ? ' batch-dim' : '';
    const deco = [];
    if (end.kind === 'wall') {
      const t = { x: Math.cos(rad(a)), y: Math.sin(rad(a)) };
      const q0 = { x: p1.x + t.x * 11, y: p1.y + t.y * 11 };
      const q1 = { x: p1.x - t.x * 11, y: p1.y - t.y * 11 };
      deco.push(`<path d="M${q0.x.toFixed(1)} ${q0.y.toFixed(1)} L${q1.x.toFixed(1)} ${q1.y.toFixed(1)}" style="stroke:var(--s)" stroke-width="4" stroke-linecap="round"${st === 'planned' ? ' stroke-dasharray="3 3"' : ''}/>`);
    } else if (end.kind === 'pending') {
      deco.push(`<circle cx="${p1.x}" cy="${p1.y}" r="10" style="fill:var(--panel);stroke:var(--s)" stroke-width="1.8"/><text x="${p1.x}" y="${p1.y + 4.5}" text-anchor="middle" style="font:700 12px var(--font);fill:var(--s)">?</text>`);
    }
    const lab = anchorOf(a, 16);
    const lp = P(G.tailR + 14, a);
    const tail = r.label || r.move_zh;
    const lk = leaked(r) ? ' leak' : '';
    parts.push(`<g class="g-route dimmable s-${st}${dim}${lk}" data-route="${r.id}" data-ids="${r.id}" data-tip="route">
      <path d="M${p0.x} ${p0.y} L${p1.x} ${p1.y}" fill="none" stroke="transparent" stroke-width="16"/>
      <path class="r-path ${st}${anim}" style="--len:${len};--delay:${(i * 0.08).toFixed(2)}s" d="M${p0.x} ${p0.y} L${p1.x} ${p1.y}"${st === 'open' ? ' marker-end="url(#ah-open)"' : ''}/>
      <path class="r-flow" style="stroke:var(--s)" d="M${p0.x} ${p0.y} L${p1.x} ${p1.y}"/>
      ${deco.join('')}
      <circle cx="${p0.x}" cy="${p0.y}" r="5" style="fill:var(--panel);stroke:var(--s)" stroke-width="2"/>
      <text class="r-label ${st}" x="${lp.x}" y="${lp.y + lab.dy}" text-anchor="${lab.anchor}"><tspan class="rid">${r.id}</tspan> ${esc(tail)}${st === 'open' ? ' · 可绕开' : ''}</text>
    </g>`);
  });
  // 外围节点
  L.sectors.forEach(sec => sec.list.forEach(n => {
    const a = L.sat[n.id];
    const p = P(G.satR, a);
    const st = isOff(n.id) ? ' off-node' : '';
    const dim = S.batch.has(n.batch) ? '' : ' batch-dim';
    const fill = n.batch === 'now' ? 'var(--k)' : n.batch === 'next' ? 'var(--panel)' : 'var(--d-unchecked)';
    const stroke = n.batch === 'reserve' ? 'var(--line-2)' : 'var(--k)';
    const ink = n.batch === 'now' ? 'var(--panel)' : n.batch === 'next' ? 'var(--k)' : 'var(--ink-3)';
    const lab = anchorOf(a, 18);
    const lp = P(G.satLabelR, a);
    parts.push(`<g class="g-node dimmable k-${n.cls}${st}${dim}" data-node="${n.id}" data-ids="${n.id}" tabindex="0" data-tip="node">
      <g transform="translate(${p.x} ${p.y})">
        <circle class="ring-hit" r="${G.node}" style="fill:${fill};stroke:${stroke}" stroke-width="2.4"${n.batch === 'next' ? ' stroke-dasharray="5 4"' : ''}/>
        <text text-anchor="middle" y="1" style="font:700 15px var(--mono);fill:${ink}">${esc(n.id)}</text>
        <text text-anchor="middle" y="15" style="font-size:10px;fill:${ink};opacity:.9">${TYPE_SHORT[n.type] || ''}</text>
      </g>
      <text class="n-label${n.batch === 'now' ? '' : ' muted'}" x="${lp.x}" y="${lp.y + lab.dy}" text-anchor="${lab.anchor}">${esc(short(n.title, 12))}${n.batch === 'now' ? '' : `（${BATCH_ZH[n.batch]}）`}</text>
    </g>`);
  }));
  const vb = o.print ? '-560 -505 1120 1010' : '-575 -510 1150 1020';
  return `<svg viewBox="${vb}" role="img" aria-label="保护圈">${parts.join('')}</svg>`;
}

function renderRing() {
  const c = coverage();
  const groups = ST_ORDER.filter(st => c[st]).map(st => {
    const list = routes.filter(r => statusOf(r) === st);
    return `<div class="rgroup-h s-${st}"><span class="sw"></span>${ST[st].zh} ${list.length}<small>${ST[st].long}</small></div>`
      + list.map(r => {
        const by = r.blockers.filter(b => !isOff(b.id)).map(b => idPill(b.id)).join('');
        const lk = leaked(r) ? ' leak' : '';
        return `<div class="rrow s-${st}${lk}" data-route="${r.id}" role="button" tabindex="0"><span class="rid">${r.id}</span><span class="rp">${esc(r.path)}</span><span class="rb"><span class="tg s-pending">${esc(r.move_zh)} ${esc(r.feature)}</span>${by ? '由 ' + by : (st === 'open' ? '<span>无人挡</span>' : '')}</span></div>`;
      }).join('');
  }).join('');
  $('#view').innerHTML = `<div class="ring-wrap">
    <div class="ring-stage" id="ring-stage">${ringSvg()}
      <div class="ring-legend">
        <span class="s-blocked"><i></i>停在墙上：已挡住</span>
        <span class="s-planned"><i class="dash"></i>停在虚线节点：下轮挡</span>
        <span class="s-open"><i class="dash"></i>直达中心：可绕开</span>
        <span class="s-pending"><i class="dot"></i>停在圈外问号：待核</span>
      </div>
    </div>
    <div class="side">
      <div class="card"><div class="card-h">绕行路线 · ${routes.length} 条</div><div class="rlist">${groups}</div></div>
      <div class="card"><div class="card-h">怎么读这张图</div><div class="prose">
        <p>中心是要保护的技术效果。从内往外依次是核心独权、从属退路、四类外围。</p>
        <p>每条箭头是竞品可能的一种绕法（替换、省略、等同、变劣）。箭头停在哪道墙，就是被谁挡住；红色虚线直达中心，表示目前没有专利挡住。</p>
        <p>外围实心为本轮，虚线为下轮，灰色为储备。</p>
      </div></div>
    </div>
  </div>`;
  S.drawn = true;
  applyHighlight();
}

/* ---------- 族树 ---------- */

function treeDep(d) {
  const kids = deps.filter(x => x.parent === d.id);
  const blocks = routes.filter(r => r.blockers.some(b => b.id === d.id));
  const card = `<div class="tn dep${isOff(d.id) ? ' dimmed' : ''}${selCls('dep', d.id)}" data-dep="${d.id}" role="button" tabindex="0"><span class="tn-top"><span class="nid k-core next">${esc(d.id)}</span>${d.note ? `<span class="tg s-planned">${esc(d.note)}</span>` : ''}</span><span class="tn-t">${esc(d.text)}</span>${blocks.length ? `<span class="tn-m">挡 ${blocks.map(routePill).join('')}</span>` : ''}</div>`;
  return `<li class="bi">${card}${kids.length ? `<ul class="br">${kids.map(treeDep).join('')}</ul>` : ''}</li>`;
}

function treeSat(n) {
  const blocks = routes.filter(r => r.blockers.some(b => b.id === n.id));
  const dim = (!S.batch.has(n.batch) || isOff(n.id)) ? ' dimmed' : '';
  const meta = [];
  if (blocks.length) meta.push(`挡 ${blocks.map(routePill).join('')}`);
  if (n.density) meta.push(`<span class="tg ${n.density === 'dense' ? 's-open' : n.density === 'sparse' ? 's-blocked' : 's-pending'}">${DENS[n.density]}</span>`);
  if (!n.material_ok) meta.push('<span class="tg s-planned">材料不够</span>');
  meta.push(disclosureTag(n));
  return `<li class="bi"><div class="tn k-${n.cls} b-${n.batch}${dim}${selCls('node', n.id)}" data-node="${n.id}" role="button" tabindex="0"><span class="tn-top">${nid(n.id)}${ptype(n.type)}${batchTagOf(n.id, n.batch)}</span><span class="tn-t">${esc(n.title)}</span><span class="tn-d">${esc(short(n.distinct || n.necessary, 46))}</span>${meta.length ? `<span class="tn-m">${meta.join('')}</span>` : ''}</div></li>`;
}

// 根卡片（核心件）与第一个分支（核心）对齐，而不是整棵树的中点：外围一多，中点就在首屏之外。
function alignRoot() {
  const tree = $('#view .tree');
  if (!tree) return;
  const first = tree.querySelector(':scope > ul.br > li.bi');
  const root = tree.querySelector('.tn.root');
  if (!first || !root) return;
  const h = first.getBoundingClientRect().height;
  const rh = root.getBoundingClientRect().height;
  if (!h || !rh) return;
  tree.style.setProperty('--stub', (h / 2).toFixed(1) + 'px');
  tree.style.setProperty('--root-mt', Math.max(0, (h - rh) / 2).toFixed(1) + 'px');
}
function renderTree() {
  const coreLis = cores.map(c => {
    const top = deps.filter(d => d.parent === c.id);
    const blocks = routes.filter(r => r.blockers.some(b => b.id === c.id));
    const ind = `<li class="bi"><div class="tn ind"><span class="tn-top"><span class="tg k k-core">独权必要特征</span></span><ul class="feat">${c.independent.map(f => `<li><b class="mono">${esc(f.id)}</b> ${esc(f.text)}</li>`).join('') || `<li>${esc(c.necessary)}</li>`}</ul></div></li>`;
    const card = `<div class="tn core k-core b-${c.batch}${isOff(c.id) ? ' dimmed' : ''}${selCls('node', c.id)}" data-node="${c.id}" role="button" tabindex="0"><span class="tn-top">${nid(c.id)}${ptype(c.type)}${batchTagOf(c.id, c.batch)}${disclosureTag(c)}</span><span class="tn-t">${esc(c.title)}</span><span class="tn-d">从属退路 ${deps.filter(d => d.core === c.id).length} 条</span>${blocks.length ? `<span class="tn-m">独权挡 ${blocks.map(routePill).join('')}</span>` : ''}<span class="tgl" data-tgl role="button" aria-label="收起">${I.caret}</span></div>`;
    return `<li class="bi" style="--tl:var(--c-core)">${card}<ul class="br">${ind}${top.map(treeDep).join('')}</ul></li>`;
  }).join('');
  const groupLis = CLASS_ORDER.map(cls => {
    const list = sats.filter(n => n.cls === cls).sort(byBatch);
    const nowN = list.filter(n => n.batch === 'now').length;
    const card = `<div class="tn grp k-${cls}"><span class="tn-t">${CLS_ZH[cls]} · ${list.length ? list.length + ' 件' : '暂无'}</span><span class="tn-d">${list.length ? `本轮 ${nowN} 件 · ` : ''}${CLS_HINT[cls]}</span>${list.length ? `<span class="tgl" data-tgl role="button" aria-label="收起">${I.caret}</span>` : ''}</div>`;
    return `<li class="bi" style="--tl:var(--c-${cls})">${card}${list.length ? `<ul class="br">${list.map(treeSat).join('')}</ul>` : ''}</li>`;
  }).join('');
  const core0 = cores[0] || {};
  const slim = (core0.slim || []).map(s => `<div><span>${esc(s.item)}</span><span class="arrow">→</span>${s.to ? idPill(s.to) : ''}<span class="muted">${esc(s.how)}</span></div>`).join('');
  const root = `<div class="tn root"><span class="tn-top"><span class="tg k k-core">${SOURCE_ZH[D.meta.source_kind] || '核心件'}</span></span><span class="tn-t">${esc(D.meta.case_title)}</span><span class="tn-d mono">${esc(D.meta.source)}</span>${slim ? `<div class="slim"><b style="font-size:11.5px;color:var(--ink-3)">从核心件拿掉，去向：</b>${slim}</div>` : ''}</div>`;
  $('#view').innerHTML = `<div class="tree-wrap">
    <div class="tree-tools">
      <span class="lg"><span class="nid k-improve">P</span>本轮</span>
      <span class="lg"><span class="nid k-improve next">P</span>下轮</span>
      <span class="lg"><span class="nid k-improve reserve">P</span>储备</span>
      <span class="lg">· 连线颜色 = 外围类别 · 点卡片看详情 · 右侧圆钮可收起分支</span>
    </div>
    <div class="tree">${root}<ul class="br">${coreLis}${groupLis}</ul></div>
  </div>`;
  alignRoot();
}

/* ---------- 绕行路线 ---------- */

function renderRoutes() {
  const feats = D.features.map(f => {
    const inInd = cores.some(c => c.independent.some(x => x.id === f.id));
    return `<div class="gate"><b class="mono">${esc(f.id)}</b><span>${esc(f.text)}</span><span class="v">${inInd ? '<span class="tg k k-core">留在独权</span>' : '<span class="tg s-planned">已下放从属</span>'}</span></div>`;
  }).join('');
  const list = routes.filter(r => S.rst.has(statusOf(r))).sort((a, b) => ST_ORDER.indexOf(statusOf(a)) - ST_ORDER.indexOf(statusOf(b)) || a.id.localeCompare(b.id, 'zh', { numeric: true }));
  const rows = list.map(r => {
    const st = statusOf(r);
    const by = r.blockers.filter(b => !isOff(b.id));
    return `<tr class="click${selCls('route', r.id, 'sel')}" data-route="${r.id}"><td class="st s-${st}"><b class="mono">${r.id}</b></td><td><span class="mono">${esc(r.feature)}</span><div class="muted">${esc(short(r.feature_text, 22))}</div></td><td>${esc(r.move_zh)}</td><td>${esc(r.path)}</td><td>${COM[r.commercial] || r.commercial}</td><td>${esc(r.disp_zh)}</td><td>${stTag(st)}</td><td><div class="chips">${by.map(b => idPill(b.id)).join('') || '<span class="muted">—</span>'}</div></td><td class="muted">${esc(r.note)}</td></tr>`;
  }).join('');
  $('#view').innerHTML = `<div class="card" style="margin-top:14px"><div class="card-h">突围逐条针对的核心必要特征</div>${feats}</div>
    <div class="tbl-wrap"><table class="ct"><thead><tr><th>路线</th><th>针对特征</th><th>绕法</th><th>竞品可能怎么做</th><th>商业上会走</th><th>处置</th><th>状态</th><th>由谁挡</th><th>说明</th></tr></thead><tbody>${rows || '<tr><td colspan="9" class="muted">没有符合筛选的路线。</td></tr>'}</tbody></table></div>`;
}

/* ---------- 功效矩阵 ---------- */

function renderMatrix() {
  const counts = { dense: 0, sparse: 0, unchecked: 0 };
  Object.values(MX.cells).forEach(c => { counts[c.density] = (counts[c.density] || 0) + 1; });
  const head = `<tr><th class="corner">手段 \\ 功效</th>${MX.effects.map(e => `<th>${esc(e.label)}<div class="mono" style="font-size:10.5px;color:var(--ink-3)">${esc(e.id)}</div></th>`).join('')}</tr>`;
  const rows = MX.means.map(m => `<tr><th class="rh">${esc(m.label)} <span class="mono" style="font-size:10.5px;color:var(--ink-3)">${esc(m.id)}</span></th>${MX.effects.map(e => {
    const key = m.id + '|' + e.id;
    const c = MX.cells[key];
    if (!c) return '<td><div class="mcell na" title="未列入矩阵">—</div></td>';
    const n = nodeById[c.node];
    const dim = n && !S.batch.has(n.batch) ? ' dimmed' : '';
    return `<td><button class="mcell ${c.density}${dim}${selCls('cell', key, 'sel')}" data-cell="${key}"><span>${DENS_SHORT[c.density]}</span>${c.hits != null ? `<span class="h">命中 ${c.hits}</span>` : ''}${n ? nid(n.id) : ''}</button></td>`;
  }).join('')}</tr>`).join('');
  $('#view').innerHTML = `<div class="mx-wrap">
    <div class="card"><table class="mx"><thead>${head}</thead><tbody>${rows}</tbody></table></div>
    <div class="side">
      <div class="card"><div class="card-h">图例</div><div class="mx-legend">
        <div class="row"><span class="blk" style="background:var(--d-dense)"></span>公开方案已较多（壁垒区）· ${counts.dense} 格</div>
        <div class="row"><span class="blk" style="background:var(--d-sparse)"></span>仍有落点空间（机会区）· ${counts.sparse} 格</div>
        <div class="row"><span class="blk" style="background:var(--d-unchecked)"></span>尚未检索 · ${counts.unchecked} 格</div>
        <div class="row"><span class="blk mcell na" style="height:18px"></span>未列入矩阵</div>
      </div></div>
      <div class="card"><div class="card-h">读法</div><div class="prose">
        <p>行是手段，列是交底里写过的技术效果；格子里的编号是落在这一格的节点。</p>
        <p>公开方案已较多的格子，这一轮不展开。没跑检索的格子标「尚未检索」，不能当作空白或蓝海。</p>
        <p>点格子可看检索词、命中数和代表公开号。</p>
      </div></div>
    </div>
  </div>`;
}

/* ---------- 立项校验 ---------- */

function renderCheck() {
  if (!D.score) {
    $('#view').innerHTML = '<div class="card" style="margin-top:14px"><div class="prose"><p><b>尚未评分。</b>按 score.md 作答并写入 scorecard.yaml 后重新生成本页。</p></div></div>';
    return;
  }
  const sc = D.score;
  const rows = sc.rows.map(r => `<tr><td>${esc(r.group_zh)}</td><td class="mono">${esc(r.id)}</td><td>${esc(r.prompt)}</td><td>${r.score == null ? '<span class="score">未决</span>' : `<span class="score s${r.score}">${r.score}</span>`}</td><td class="muted">${esc(r.evidence)}</td></tr>`).join('');
  const gates = sc.gates.map(g => `<div class="gate"><span class="${g.ok ? 'ok' : 'no'}">${g.ok ? I.check : I.x}</span><span>${esc(g.label)}</span><span class="v">${esc(g.value)}</span></div>`).join('');
  const c = coverage();
  const tier = sc.tier;
  const st = tier === 'open' ? 'blocked' : tier === 'borderline' ? 'planned' : 'open';
  $('#view').innerHTML = `<div class="check-grid">
    <div class="tbl-wrap" style="margin-top:0"><table class="ct"><thead><tr><th style="width:56px">维</th><th style="width:52px">题号</th><th>题意</th><th style="width:64px">得分</th><th>依据</th></tr></thead><tbody>${rows}</tbody></table></div>
    <div class="side" style="position:static;max-height:none">
      <div class="card"><div class="card-h">结论</div><div class="verdict s-${st}"><span class="mark">${tier === 'open' ? I.check : tier === 'borderline' ? I.warn : I.x}</span><div><b>${esc(sc.conclusion)}</b><p>本表检查保护型 1+N 能不能拆开写，不是高价值专利认定，也不是国知局统计口径。法律、技术分只说明稿件质量，不作为分件门槛。</p></div></div></div>
      <div class="card"><div class="card-h">分件门槛</div>${gates}</div>
      <div class="card"><div class="card-h">${I.shield}覆盖计数</div><div class="prose"><p>绕行路线 ${routes.length} 条：已挡 ${c.blocked}，下轮挡 ${c.planned}，未挡 ${c.open}，待核 ${c.pending}${c.idle ? `，商业上不会走 ${c.idle}` : ''}。</p><p>覆盖计数只说明哪些绕法已有专利去挡，不是授权率，也不是价值分。</p></div></div>
    </div>
  </div>`;
}

/* ---------- 视图 ---------- */

function renderView() {
  if (S.view === 'ring') renderRing();
  else if (S.view === 'tree') renderTree();
  else if (S.view === 'routes') renderRoutes();
  else if (S.view === 'matrix') renderMatrix();
  else renderCheck();
}

function renderAll() {
  renderSummary();
  renderTabs();
  renderFilters();
  renderView();
  if (S.sel) renderDrawer();
}

function setView(v) {
  S.view = v;
  store.set('view', v);
  renderTabs();
  renderFilters();
  renderView();
  window.scrollTo({ top: Math.min(window.scrollY, $('#summary').offsetTop + $('#summary').offsetHeight - 8) });
}

function selCls(t, id, cls) { return S.sel && S.sel.t === t && S.sel.id === id ? ' ' + (cls || 'sel') : ''; }

/* ---------- 高亮 ---------- */

function relatedIds(t, id) {
  const H = new Set([id]);
  if (t === 'node') {
    routesBlockedBy(id).forEach(r => H.add(r.id));
    if (nodeById[id] && nodeById[id].role === 'core') deps.filter(d => d.core === id).forEach(d => H.add(d.id));
  } else if (t === 'dep') {
    routes.filter(r => r.blockers.some(b => b.id === id)).forEach(r => H.add(r.id));
    let p = depById[id];
    while (p) { H.add(p.parent); p = depById[p.parent]; }
  } else if (t === 'route') {
    (routeById[id] ? routeById[id].blockers : []).forEach(b => H.add(b.id));
  } else if (t === 'cell') {
    const c = MX.cells[id];
    if (c && c.node) H.add(c.node);
  }
  return H;
}

let hover = null;
function applyHighlight() {
  const svg = $('#ring-stage svg');
  if (!svg) return;
  const focus = hover || S.sel;
  $$('.dimmable', svg).forEach(el => el.classList.remove('hl'));
  $$('.rrow').forEach(el => el.classList.remove('hl'));
  if (!focus || focus.t === 'cell') { svg.classList.remove('svg-dim'); return; }
  const H = relatedIds(focus.t, focus.id);
  svg.classList.add('svg-dim');
  $$('.dimmable', svg).forEach(el => {
    if ((el.dataset.ids || '').split(' ').some(x => H.has(x))) el.classList.add('hl');
  });
  $$('.rrow').forEach(el => { if (H.has(el.dataset.route)) el.classList.add('hl'); });
}

/* ---------- 抽屉 ---------- */

function select(t, id) {
  S.sel = { t, id };
  renderDrawer();
  document.body.classList.add('drawer-open');
  $('#drawer').classList.add('open');
  refreshSelection();
}

function closeDrawer() {
  S.sel = null;
  $('#drawer').classList.remove('open');
  document.body.classList.remove('drawer-open');
  refreshSelection();
}

function refreshSelection() {
  if (S.view === 'ring') applyHighlight();
  else if (S.view !== 'check') renderView();
}

function sec(h, body) { return `<div class="sec"><div class="sec-h">${h}</div>${body}</div>`; }
function routeRows(list) {
  return `<div class="rlist">${list.map(r => {
    const st = statusOf(r);
    return `<button class="rrow s-${st}" data-route="${r.id}"><span class="rid">${r.id}</span><span class="rp">${esc(r.path)}</span><span class="rb">${stTag(st)}<span class="tg s-pending">${esc(r.move_zh)} ${esc(r.feature)}</span></span></button>`;
  }).join('')}</div>`;
}

function drawerNode(n) {
  const head = `<div class="dr-title"><div class="top">${nid(n.id)}${clsTag(n.cls)}${ptype(n.type)}${batchTagOf(n.id, n.batch)}</div><h2>${esc(n.title)}</h2></div>`;
  let b = '';
  if (n.existing) b += `<div class="callout" style="margin-bottom:14px">${I.info}<span>核心已申请或已授权，本轮不重写；这里只作保护圈中心与从属骨架的参照。</span></div>`;
  if (!n.existing && n.batch !== 'now' && n.trigger) b += `<div class="callout" style="margin-bottom:14px">${I.info}<span>${BATCH_ZH[n.batch]}：${esc(n.trigger)}</span></div>`;
  if (!n.material_ok) b += `<div class="callout" style="margin-bottom:14px">${I.warn}<span>材料不够，这一轮不写；补齐后再立项。</span></div>`;
  b += sec('必要特征', `<div class="box k k-${n.cls}">${esc(n.necessary)}</div>`);
  if (n.role === 'core') {
    if (n.independent.length) b += sec('独权必要特征', `<div class="dep-tree">${n.independent.map(f => `<div class="d"><b class="mono">${esc(f.id)}</b><span class="t">${esc(f.text)}</span></div>`).join('')}</div>`);
    const lv = d => { let k = 0; let p = depById[d.parent]; while (p) { k++; p = depById[p.parent]; } return k; };
    const walk = pid => deps.filter(d => d.parent === pid).flatMap(d => [d, ...walk(d.id)]);
    const list = walk(n.id);
    if (list.length) b += sec(`从属退路 · ${list.length} 条`, `<div class="dep-tree">${list.map(d => {
      const bl = routes.filter(r => r.blockers.some(x => x.id === d.id));
      return `<div class="d" style="--lv:${lv(d)}"><button class="pill k-core" data-dep="${d.id}"><span class="sw"></span>${esc(d.id)}</button><span class="t">${esc(d.text)}${d.note ? ` <span class="tg s-planned">${esc(d.note)}</span>` : ''}</span>${bl.map(routePill).join('')}</div>`;
    }).join('')}</div>`);
    if (n.slim.length || n.slim_note) b += sec('从首篇拿掉', `<div class="dep-tree">${n.slim.map(s => `<div class="d"><span class="t">${esc(s.item)}</span><span class="muted">${esc(s.how)}</span>${s.to ? idPill(s.to) : ''}</div>`).join('') || `<div class="box">${esc(n.slim_note)}</div>`}</div>`);
  } else if (n.distinct) {
    b += sec('与核心的差异', `<div class="box">${esc(n.distinct)}</div>`);
  }
  if (n.why) b += sec(n.existing ? '核心件说明' : n.batch === 'now' ? '为何单独立项' : '为何先放下', `<div class="box">${esc(n.why)}</div>`);
  const bl = routesBlockedBy(n.id);
  b += sec(`挡住的绕行路线 · ${bl.length}`, bl.length ? routeRows(bl) : `<div class="prose"><p>${n.cls === 'scenario' || n.cls === 'chain' || n.cls === 'improve' ? '这件是延伸保护，不对应具体绕行路线。' : '暂未对应绕行路线。'}</p></div>`);
  if (n.cells.length) b += sec('功效矩阵中的位置', `<div class="chips">${n.cells.map(cellPill).join('')}</div>`);
  if (n.disclosure_md) b += sec('交底稿', `<div class="box mono" style="word-break:break-all">${esc(n.disclosure_md)}</div>`);
  b += `<div class="actions" style="display:flex;gap:8px;flex-wrap:wrap;padding-top:12px;border-top:1px solid var(--line)"><button class="btn sm" data-act="locate">${I.target}在保护圈中定位</button><button class="btn sm" data-act="copy-node">${I.copy}复制本件说明</button></div>`;
  return { head, body: b };
}

function drawerDep(d) {
  const core = nodeById[d.core];
  const head = `<div class="dr-title"><div class="top"><span class="nid k-core next">${esc(d.id)}</span>${clsTag('core')}<span class="tg s-pending">从属退路</span></div><h2>${esc(d.text)}</h2></div>`;
  let b = sec('所属核心', `<div class="chips">${idPill(d.core)}<span>${esc(core ? core.title : '')}</span></div>`);
  if (d.parent !== d.core) b += sec('上一级从属', `<div class="chips">${idPill(d.parent)}<span>${esc(nodeTitle(d.parent))}</span></div>`);
  if (d.note) b += sec('说明', `<div class="box">${esc(d.note)}</div>`);
  const bl = routes.filter(r => r.blockers.some(x => x.id === d.id));
  b += sec(`挡住的绕行路线 · ${bl.length}`, bl.length ? routeRows(bl) : '<div class="prose"><p>这条是退路，不对应具体绕行路线；独权被挑战时可退守到这里。</p></div>');
  return { head, body: b };
}

function drawerRoute(r) {
  const st = statusOf(r);
  const head = `<div class="dr-title"><div class="top"><span class="nid k-core next">${esc(r.id)}</span>${stTag(st)}<span class="tg s-pending">${esc(r.move_zh)}</span></div><h2>${esc(r.path)}</h2></div>`;
  let b = '';
  if (leaked(r)) b += `<div class="callout" style="margin-bottom:14px">${I.warn}<span>推演中去掉了原本挡住它的节点，这条路线现在${ST[st].zh}。</span></div>`;
  b += `<div class="sec"><dl class="kv"><dt>针对特征</dt><dd><b class="mono">${esc(r.feature)}</b> ${esc(r.feature_text)}</dd><dt>绕法</dt><dd>${esc(r.move_zh)}</dd><dt>商业上会走</dt><dd>${COM[r.commercial] || r.commercial}</dd><dt>处置</dt><dd>${esc(r.disp_zh)}</dd><dt>当前状态</dt><dd>${ST[st].zh}：${statusLong(r)}</dd></dl></div>`;
  const by = r.blockers;
  b += sec('由谁挡', by.length ? `<div class="dep-tree">${by.map(x => `<div class="d">${idPill(x.id)}<span class="t">${esc(nodeTitle(x.id))}</span>${batchTagOf(x.id, x.batch)}${isOff(x.id) ? '<span class="tg s-open">推演中已去掉</span>' : ''}</div>`).join('')}</div>` : '<div class="prose"><p>没有专利挡这条路线。</p></div>');
  if (r.note) b += sec('说明', `<div class="box s s-${st}">${esc(r.note)}</div>`);
  return { head, body: b };
}

function drawerCell(key) {
  const [m, e] = key.split('|');
  const c = MX.cells[key];
  const head = `<div class="dr-title"><div class="top"><span class="tg s-pending mono">${esc(m)} × ${esc(e)}</span><span class="tg ${c.density === 'dense' ? 's-open' : c.density === 'sparse' ? 's-blocked' : 's-pending'}">${DENS[c.density]}</span></div><h2>${esc((meanById[m] || {}).label)} × ${esc((effById[e] || {}).label)}</h2></div>`;
  let b = '';
  if (c.density === 'unchecked') b += `<div class="callout" style="margin-bottom:14px">${I.info}<span>这一格没跑检索，不能当作空白或蓝海。</span></div>`;
  b += `<div class="sec"><dl class="kv"><dt>检索词</dt><dd class="mono">${esc(c.query) || '—'}</dd><dt>命中</dt><dd>${c.hits == null ? '—' : c.hits + ' 条'}</dd><dt>对应节点</dt><dd>${c.node ? idPill(c.node) + ' ' + esc(nodeTitle(c.node)) : '—'}</dd></dl></div>`;
  if (c.pubs.length) b += sec('代表公开号', `<div class="chips">${c.pubs.map(p => `<span class="pill" style="cursor:default">${esc(p)}</span>`).join('')}</div>`);
  if (c.note) b += sec('判断', `<div class="box">${esc(c.note)}</div>`);
  return { head, body: b };
}

function renderDrawer() {
  if (!S.sel) return;
  const { t, id } = S.sel;
  let out;
  if (t === 'node' && nodeById[id]) out = drawerNode(nodeById[id]);
  else if (t === 'dep' && depById[id]) out = drawerDep(depById[id]);
  else if (t === 'route' && routeById[id]) out = drawerRoute(routeById[id]);
  else if (t === 'cell' && MX.cells[id]) out = drawerCell(id);
  else return closeDrawer();
  $('#dr-head').innerHTML = out.head + `<button class="btn icon sm" data-act="close" title="关闭（Esc）">${I.close}</button>`;
  $('#dr-body').innerHTML = out.body;
  $('#dr-body').scrollTop = 0;
}

/* ---------- 推演 ---------- */

function toggleWhatif() {
  S.whatif = !S.whatif;
  if (!S.whatif) S.off.clear();
  renderSummary();
  renderFilters();
  renderView();
  if (S.sel) renderDrawer();
  toast(S.whatif ? '推演模式：点节点临时去掉它' : '已退出推演');
}

function toggleOff(id) {
  if (S.off.has(id)) S.off.delete(id); else S.off.add(id);
  const leakN = routes.filter(leaked).length;
  renderSummary();
  renderFilters();
  renderView();
  if (S.sel) renderDrawer();
  toast(S.off.has(id) ? `已去掉 ${id}${leakN ? `，${leakN} 条路线变差` : '，没有路线受影响'}` : `已恢复 ${id}`);
}

/* ---------- 打印 ---------- */

function buildPrint() {
  const m = D.meta;
  const c = coverage();
  const nodeRows = nodes.slice().sort((a, b) => (a.role === 'core' ? -1 : 0) - (b.role === 'core' ? -1 : 0) || byBatch(a, b)).map(n => `<tr><td>${esc(n.id)}</td><td>${CLS_ZH[n.cls]}</td><td>${TYPE_ZH[n.type] || n.type}</td><td>${n.existing ? (EX.yes || '') : BATCH_ZH[n.batch]}</td><td>${esc(n.title)}</td><td>${esc(n.necessary)}</td><td>${routesBlockedBy(n.id).map(r => r.id).join('、') || '—'}</td><td class="mono">${esc(n.disclosure_md || '—')}</td></tr>`).join('');
  const routeRowsP = routes.map(r => `<tr><td>${r.id}</td><td>${esc(r.feature)} ${esc(r.move_zh)}</td><td>${esc(r.path)}</td><td>${ST[r.status].zh}</td><td>${r.blockers.map(b => b.id).join('、') || '—'}</td></tr>`).join('');
  const sc = D.score;
  $('#print-root').innerHTML = `<div class="p-head"><h1>专利布局 · 保护型 1+N · ${esc(m.case_title)}</h1><p>生成于 ${esc(m.generated)} · ${esc(m.disclaimer)}</p></div>
    <div class="p-sec"><h2>结论</h2><p>${sc ? esc(sc.conclusion) : '尚未评分。'} 绕行路线 ${routes.length} 条：已挡 ${c.blocked}，下轮挡 ${c.planned}，未挡 ${c.open}，待核 ${c.pending}。</p><p>${esc(m.filing_note)}</p></div>
    <div class="p-sec p-ring">${ringSvg({ print: true })}</div>
    <div class="p-sec"><h2>节点</h2><table class="p-table"><thead><tr><th>编号</th><th>类别</th><th>类型</th><th>批次</th><th>标题</th><th>必要特征</th><th>挡住路线</th><th>交底稿</th></tr></thead><tbody>${nodeRows}</tbody></table></div>
    <div class="p-sec"><h2>绕行路线</h2><table class="p-table"><thead><tr><th>路线</th><th>针对</th><th>竞品可能怎么做</th><th>状态</th><th>由谁挡</th></tr></thead><tbody>${routeRowsP}</tbody></table></div>
    ${sc ? `<div class="p-sec"><h2>分件门槛</h2><table class="p-table"><tbody>${sc.gates.map(g => `<tr><td>${esc(g.label)}</td><td>${esc(g.value)}</td><td>${g.ok ? '满足' : '不满足'}</td></tr>`).join('')}</tbody></table></div>` : ''}`;
}

/* ---------- 杂项 ---------- */

function toast(msg) {
  const t = $('#toast');
  t.textContent = msg;
  t.classList.add('show');
  clearTimeout(toast.timer);
  toast.timer = setTimeout(() => t.classList.remove('show'), 1800);
}

function copyText(text, ok) {
  const fallback = () => {
    const ta = document.createElement('textarea');
    ta.value = text;
    ta.style.position = 'fixed';
    ta.style.opacity = '0';
    document.body.appendChild(ta);
    ta.select();
    try { document.execCommand('copy'); toast(ok); } catch (e) { toast('复制失败，请手动选择文字'); }
    ta.remove();
  };
  if (navigator.clipboard && window.isSecureContext) navigator.clipboard.writeText(text).then(() => toast(ok), fallback);
  else fallback();
}

function nodeText(n) {
  const lines = [`${n.id}（${CLS_ZH[n.cls]} · ${TYPE_ZH[n.type] || n.type} · ${n.existing ? (EX.core_tag || '') : BATCH_ZH[n.batch]}）${n.title}`, `必要特征：${n.necessary}`];
  if (n.existing) lines.push('核心已申请或已授权，本轮不重写。');
  if (n.disclosure_md) lines.push(`交底稿：${n.disclosure_md}`);
  if (n.distinct) lines.push(`与核心的差异：${n.distinct}`);
  if (n.why) lines.push(`${n.batch === 'now' ? '为何单独立项' : '为何先放下'}：${n.why}`);
  const bl = routesBlockedBy(n.id);
  if (bl.length) lines.push(`挡住：${bl.map(r => `${r.id} ${r.path}`).join('；')}`);
  return lines.join('\n');
}

function themeIcon() {
  const pref = store.get('theme', 'auto');
  $('#btn-theme').innerHTML = pref === 'dark' ? I.moon : pref === 'light' ? I.sun : I.auto;
  $('#btn-theme').title = '明暗：' + ({ auto: '跟随系统', light: '浅色', dark: '深色' }[pref]);
}
function cycleTheme() {
  const next = { auto: 'light', light: 'dark', dark: 'auto' }[store.get('theme', 'auto')];
  store.set('theme', next);
  const dark = next === 'dark' || (next === 'auto' && window.matchMedia && matchMedia('(prefers-color-scheme: dark)').matches);
  document.documentElement.dataset.theme = dark ? 'dark' : 'light';
  themeIcon();
}

function showTip(el, ev) {
  const tip = $('#tip');
  let h = '';
  if (el.dataset.route) {
    const r = routeById[el.dataset.route];
    const st = statusOf(r);
    h = `<b>${r.id} · ${esc(r.path)}</b><div class="m">${esc(r.move_zh)} ${esc(r.feature)} · ${ST[st].zh}${r.blockers.length ? ' · 由 ' + r.blockers.filter(b => !isOff(b.id)).map(b => b.id).join('、') + ' 挡' : ''}</div>`;
  } else if (el.dataset.node) {
    const n = nodeById[el.dataset.node];
    h = `<b>${n.id} · ${esc(n.title)}</b><div class="m">${CLS_ZH[n.cls]} · ${TYPE_ZH[n.type] || ''} · ${n.existing ? (EX.core_tag || '') : BATCH_ZH[n.batch]}</div><div>${esc(short(n.necessary, 60))}</div>`;
  } else if (el.dataset.dep) {
    const d = depById[el.dataset.dep];
    h = `<b>${d.id} · 从属退路</b><div>${esc(d.text)}</div>`;
  }
  if (!h) return;
  tip.innerHTML = h + (S.whatif ? '<div class="m">推演中：点击临时去掉 / 恢复</div>' : '');
  tip.hidden = false;
  moveTip(ev);
}
function moveTip(ev) {
  const tip = $('#tip');
  if (tip.hidden) return;
  const w = tip.offsetWidth;
  const hgt = tip.offsetHeight;
  let x = ev.clientX + 14;
  let y = ev.clientY + 14;
  if (x + w > window.innerWidth - 8) x = ev.clientX - w - 14;
  if (y + hgt > window.innerHeight - 8) y = ev.clientY - hgt - 14;
  tip.style.left = x + 'px';
  tip.style.top = y + 'px';
}

/* ---------- 事件 ---------- */

function bind() {
  document.addEventListener('click', ev => {
    const t = ev.target;
    const tgl = t.closest('[data-tgl]');
    if (tgl) {
      ev.stopPropagation();
      tgl.closest('li').classList.toggle('collapsed');
      alignRoot();
      return;
    }
    const act = t.closest('[data-act]');
    if (act) {
      const a = act.dataset.act;
      if (a === 'whatif') toggleWhatif();
      else if (a === 'reset') { S.off.clear(); renderAll(); }
      else if (a === 'close') closeDrawer();
      else if (a === 'locate' && S.sel) { setView('ring'); applyHighlight(); }
      else if (a === 'copy-node' && S.sel && nodeById[S.sel.id]) copyText(nodeText(nodeById[S.sel.id]), '已复制本件说明');
      return;
    }
    const v = t.closest('[data-view]');
    if (v) { setView(v.dataset.view); return; }
    const bt = t.closest('[data-batch]');
    if (bt) {
      const b = bt.dataset.batch;
      if (S.batch.has(b) && S.batch.size > 1) S.batch.delete(b); else S.batch.add(b);
      renderFilters();
      renderView();
      return;
    }
    const rs = t.closest('[data-rst]');
    if (rs) {
      const st = rs.dataset.rst;
      if (S.rst.has(st) && S.rst.size > 1) S.rst.delete(st); else S.rst.add(st);
      renderFilters();
      renderView();
      return;
    }
    const un = t.closest('[data-unoff]');
    if (un) { toggleOff(un.dataset.unoff); return; }
    const hit = t.closest('[data-route],[data-dep],[data-node],[data-cell]');
    if (!hit) return;
    const ds = hit.dataset;
    if (S.whatif && (ds.node || ds.dep) && !hit.classList.contains('pill') && t.closest('#ring-stage, .tree')) {
      toggleOff(ds.node || ds.dep);
      return;
    }
    if (ds.route) select('route', ds.route);
    else if (ds.dep) select('dep', ds.dep);
    else if (ds.node) select('node', ds.node);
    else if (ds.cell) select('cell', ds.cell);
  });
  document.addEventListener('mouseover', ev => {
    const el = ev.target.closest('#ring-stage [data-route], #ring-stage [data-node], #ring-stage [data-dep], .rrow[data-route]');
    if (!el) return;
    const t = el.dataset.route ? 'route' : el.dataset.node ? 'node' : 'dep';
    const id = el.dataset.route || el.dataset.node || el.dataset.dep;
    if (!hover || hover.id !== id) {
      hover = { t, id };
      applyHighlight();
    }
    if (el.closest('#ring-stage')) showTip(el, ev);
  });
  document.addEventListener('mouseout', ev => {
    const el = ev.target.closest('#ring-stage [data-route], #ring-stage [data-node], #ring-stage [data-dep], .rrow[data-route]');
    if (!el || (ev.relatedTarget && el.contains(ev.relatedTarget))) return;
    hover = null;
    $('#tip').hidden = true;
    applyHighlight();
  });
  document.addEventListener('mousemove', moveTip);
  document.addEventListener('keydown', ev => {
    if (ev.target.matches('input, textarea')) return;
    if (ev.key === 'Escape') {
      if (S.sel) closeDrawer();
      else if (S.whatif) toggleWhatif();
      return;
    }
    if (ev.key >= '1' && ev.key <= String(VIEWS.length) && !ev.ctrlKey && !ev.metaKey && !ev.altKey) { setView(VIEWS[+ev.key - 1].id); return; }
    if ((ev.key === 'w' || ev.key === 'W') && !ev.ctrlKey && !ev.metaKey) { if (!['ring', 'tree'].includes(S.view)) setView('ring'); toggleWhatif(); return; }
    if ((ev.key === 'Enter' || ev.key === ' ') && ev.target.matches('.g-node, [role="button"]:not(button)')) {
      ev.preventDefault();
      ev.target.dispatchEvent(new MouseEvent('click', { bubbles: true }));
    }
  });
  $('#btn-theme').addEventListener('click', cycleTheme);
  $('#btn-print').addEventListener('click', () => { buildPrint(); window.print(); });
  window.addEventListener('beforeprint', buildPrint);
}

renderHead();
renderAll();
bind();
$('#app').hidden = false;
})();
