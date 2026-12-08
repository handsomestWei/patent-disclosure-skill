(function () {
'use strict';

const D = JSON.parse(document.getElementById('policy-data').textContent);
const $ = (s, el) => (el || document).querySelector(s);
const $$ = (s, el) => Array.from((el || document).querySelectorAll(s));
const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const arr = v => (Array.isArray(v) ? v : v == null || v === '' ? [] : [v]);

['sources', 'calendar', 'impacts', 'application_impacts', 'rejects', 'candidates', 'ledger', 'checks', 'attention', 'quality'].forEach(k => { D[k] = arr(D[k]); });

const M = D.meta;
const TODAY = M.brief_date;
const DAY = 86400000;
const TRACKS = ['审查工具', '申请客体', '程序通识', '实用新型', '外观设计'];
const TK = { '审查工具': 'tool', '申请客体': 'subj', '程序通识': 'proc', '实用新型': 'um', '外观设计': 'design' };
const AFFECTS = ['交底', '申请', '解读', '答复', '仅背景'];
const FETCH = { verified: ['已核原文', 'ok'], listed: ['仅列表', 'muted'], attach: ['附件待抽取', 'pend'], failed: ['抓取失败', 'bad'] };
const STK = { 现行有效: 'ok', 已被修改: 'warn', 部分失效: 'warn', 尚未生效: 'pend', 已废止: 'bad', 失效: 'bad', 未收录: 'none' };
const RES_ZH = { pass: '通过', warn: '待改', fail: '不过', info: '提示' };
const VIEWS = [
  { id: 'overview', name: '概览' },
  { id: 'sources', name: '观点↔信源' },
  { id: 'calendar', name: '施行日历' },
  { id: 'impacts', name: '交底影响' },
  { id: 'app', name: '申请影响' },
  { id: 'rejects', name: '另议' },
  { id: 'evolve', name: '进化附录' }
];
const HOME = { s: 'sources', c: 'calendar', i: 'impacts', k: 'impacts', a: 'app', x: 'rejects', e: 'evolve', r: 'evolve' };

const I = {
  info: '<svg class="i" viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/><path d="M12 11v5M12 8h.01"/></svg>',
  close: '<svg class="i" viewBox="0 0 24 24"><path d="M6 6l12 12M18 6 6 18"/></svg>',
  copy: '<svg class="i" viewBox="0 0 24 24"><rect x="9" y="9" width="11" height="11" rx="2"/><path d="M5 15V5a2 2 0 0 1 2-2h10"/></svg>',
  check: '<svg class="i" viewBox="0 0 24 24"><path d="m5 12 5 5 9-10"/></svg>',
  x: '<svg class="i" viewBox="0 0 24 24"><path d="M6 6l12 12M18 6 6 18"/></svg>',
  warn: '<svg class="i" viewBox="0 0 24 24"><path d="M12 3 2 20h20z"/><path d="M12 10v4M12 17h.01"/></svg>',
  caret: '<svg class="i" viewBox="0 0 24 24"><path d="m6 9 6 6 6-6"/></svg>',
  reset: '<svg class="i" viewBox="0 0 24 24"><path d="M3 12a9 9 0 1 0 3-6.7"/><path d="M3 4v5h5"/></svg>',
  target: '<svg class="i" viewBox="0 0 24 24"><circle cx="12" cy="12" r="8"/><circle cx="12" cy="12" r="3"/></svg>',
  ext: '<svg class="i" viewBox="0 0 24 24"><path d="M14 4h6v6M20 4l-9 9"/><path d="M19 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V6a1 1 0 0 1 1-1h5"/></svg>',
  locate: '<svg class="i" viewBox="0 0 24 24"><circle cx="12" cy="12" r="7"/><path d="M12 2v3M12 19v3M2 12h3M19 12h3"/></svg>',
  sun: '<svg class="i" viewBox="0 0 24 24"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/></svg>',
  moon: '<svg class="i" viewBox="0 0 24 24"><path d="M20 14.5A8 8 0 0 1 9.5 4 8 8 0 1 0 20 14.5z"/></svg>',
  auto: '<svg class="i" viewBox="0 0 24 24"><circle cx="12" cy="12" r="8"/><path d="M12 4a8 8 0 0 1 0 16z" fill="currentColor"/></svg>',
  github: '<svg viewBox="0 0 16 16" aria-hidden="true"><path fill="currentColor" d="M8 0C3.58 0 0 3.58 0 8c0 3.54 2.29 6.53 5.47 7.59.4.07.55-.17.55-.38 0-.19-.01-.82-.01-1.49-2.01.37-2.53-.49-2.69-.94-.09-.23-.48-.94-.82-1.13-.28-.15-.68-.52-.01-.53.63-.01 1.08.58 1.23.82.72 1.21 1.87.87 2.33.66.07-.52.28-.87.51-1.07-1.78-.2-3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82A7.65 7.65 0 0 1 8 4.84c.68 0 1.36.09 2 .26 1.53-1.04 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.27.82 2.15 0 3.07-1.87 3.75-3.65 3.95.29.25.54.73.54 1.48 0 1.07-.01 1.93-.01 2.2 0 .21.15.46.55.38A8.01 8.01 0 0 0 16 8c0-4.42-3.58-8-8-8z"/></svg>',
  star: '<svg viewBox="0 0 16 16" aria-hidden="true"><path fill="currentColor" d="M8 .25a.75.75 0 0 1 .673.418l1.882 3.815 4.21.612a.75.75 0 0 1 .416 1.279l-3.046 2.97.719 4.192a.75.75 0 0 1-1.088.791L8 12.347l-3.766 1.98a.75.75 0 0 1-1.088-.79l.72-4.194L.818 6.374a.75.75 0 0 1 .416-1.28l4.21-.611L7.327.668A.75.75 0 0 1 8 .25z"/></svg>',
  fork: '<svg viewBox="0 0 16 16" aria-hidden="true"><path fill="currentColor" d="M5 5.372v.878c0 .414.336.75.75.75h4.5a.75.75 0 0 0 .75-.75v-.878a2.25 2.25 0 1 1 1.5 0v.878a2.25 2.25 0 0 1-2.25 2.25h-1.5v2.128a2.251 2.251 0 1 1-1.5 0V8.5h-1.5A2.25 2.25 0 0 1 3.5 6.25v-.878a2.25 2.25 0 1 1 1.5 0ZM5 3.25a.75.75 0 1 0-1.5 0 .75.75 0 0 0 1.5 0Zm6.5.75a.75.75 0 1 0 0-1.5.75.75 0 0 0 0 1.5Zm-3 8.75a.75.75 0 1 0-1.5 0 .75.75 0 0 0 1.5 0Z"/></svg>'
};

const store = {
  get(k, d) { try { const v = localStorage.getItem('pp:' + k); return v == null ? d : JSON.parse(v); } catch (e) { return d; } },
  set(k, v) { try { localStorage.setItem('pp:' + k, JSON.stringify(v)); } catch (e) { /* file:// 下部分浏览器禁用存储 */ } }
};

/* ---------- 索引 ---------- */

const ENT = {};
[['s', D.sources], ['c', D.calendar], ['i', D.impacts], ['a', D.application_impacts], ['x', D.rejects], ['e', D.candidates], ['r', D.ledger], ['k', D.checks]].forEach(([t, list]) => list.forEach(d => { ENT[t + d.id] = d; }));
const get = (t, id) => ENT[t + id];

const S = {
  view: 'overview',
  q: '',
  track: new Set(),
  layer: new Set(),
  delta: new Set(),
  eff: new Set(),
  grp: {},
  sel: null,
  whatif: false,
  whatifDate: ''
};

/* ---------- 日期与状态 ---------- */

const dnum = s => { const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(s || '')); return m ? Date.UTC(+m[1], +m[2] - 1, +m[3]) : NaN; };
const daysBetween = (a, b) => Math.round((dnum(b) - dnum(a)) / DAY);
const today = () => (S.whatif && S.whatifDate ? S.whatifDate : TODAY);
const effState = s => (s.effective_on ? (s.effective_on <= today() ? '已施行' : '未施行') : '无施行日');

function calStatus(c) {
  if (c.status === '已废止') return '已废止';
  if (c.effective_on && c.effective_on > today()) return '尚未生效';
  if (c.status === '尚未生效') return '现行有效';
  return c.status || '现行有效';
}

function calDayText(x) {
  if (!isFinite(x.days)) return '';
  if (x.st === '尚未生效') return '还有 ' + x.days + ' 天';
  if (x.st === '已废止') return '已废止';
  return '已施行 ' + Math.abs(x.days) + ' 天';
}

const calOf = sid => D.calendar.filter(c => arr(c.source_ids).includes(sid));
function dependents(sid) {
  const has = x => arr(x.depends_on).includes(sid);
  return { i: D.impacts.filter(has), a: D.application_impacts.filter(has), x: D.rejects.filter(has), e: D.candidates.filter(has) };
}

/* E* 门禁：B 源不得单独支撑；未施行不得当硬性要求；未核原文不得采纳 */
function gate(e) {
  if (e.demo) return { k: 'demo', zh: '示意条目', why: '虚构的演示条目，不可采纳' };
  const srcs = arr(e.depends_on).map(id => get('s', id)).filter(Boolean);
  const strong = srcs.filter(s => s.evidence_level === 'A' && s.layer === 'A' && s.delta !== '已废止');
  if (!srcs.length) return { k: 'bonly', zh: '无依赖信源', why: 'E* 必须至少依赖一条 A 级信源' };
  if (!strong.length) return { k: 'bonly', zh: '仅 B 源', why: '发布会、答问、典型案例不得单独支撑改技能' };
  const inforce = strong.filter(s => !s.effective_on || s.effective_on <= today());
  if (!inforce.length) return { k: 'pending', zh: '信源未施行', why: '已公布未施行的规则不得写成当前硬性要求' };
  if (!inforce.some(s => s.fetch_status === 'verified')) return { k: 'attach', zh: '信源未核原文', why: '正文在附件里，须先抽取并核对原文' };
  return { k: 'ok', zh: '可采纳', why: '' };
}

const GATE_CLS = { ok: 'f-ok', bonly: 'f-bad', pending: 'f-pend', attach: 'f-warn', demo: 'f-none' };

/* ---------- 筛选 ---------- */

const matchQ = fields => { const q = S.q.trim().toLowerCase(); return !q || fields.some(f => String(f == null ? '' : f).toLowerCase().includes(q)); };
const noFilter = () => !S.track.size && !S.layer.size && !S.delta.size && !S.eff.size && !S.q.trim();

function srcPass(s) {
  if (S.track.size && !S.track.has(s.track)) return false;
  if (S.layer.size && !S.layer.has(s.layer)) return false;
  if (S.delta.size && !S.delta.has(s.delta)) return false;
  if (S.eff.size && !S.eff.has(effState(s))) return false;
  return matchQ([s.id, s.claim, s.source_title, s.source_url, s.instrument, s.section, s.excerpt]);
}
const visibleSources = () => D.sources.filter(srcPass);

function depPass(x) {
  if (noFilter()) return true;
  if (arr(x.depends_on).some(id => { const s = get('s', id); return s && srcPass(s); })) return true;
  return !!S.q.trim() && matchQ([x.id, x.topic, x.item, x.writing_advice, x.draft_fit, x.action, x.reason]);
}

/* ---------- 小构件 ---------- */

function hl(text) {
  const t = String(text == null ? '' : text);
  const q = S.q.trim();
  if (!q) return esc(t);
  const i = t.toLowerCase().indexOf(q.toLowerCase());
  if (i < 0) return esc(t);
  return esc(t.slice(0, i)) + '<b class="hit">' + esc(t.slice(i, i + q.length)) + '</b>' + esc(t.slice(i + q.length));
}
const DEMO = '<span class="tag demo" title="虚构的演示条目，请勿引用">示意</span>';
const demoTag = d => (d && d.demo ? DEMO : '');
const idPill = (t, id, cur) => `<span class="idp id-${t}${cur ? ' cur' : ''}">${esc(id)}</span>`;
const idBtn = (t, id, title) => `<button class="idp id-${t}" data-open="${t}|${esc(id)}"${title ? ` title="${esc(title)}"` : ''}>${esc(id)}</button>`;
const idLine = (t, id, body) => `<div class="idline">${idPill(t, id)}<div class="idbody">${body}</div></div>`;
const tag = (cls, text) => `<span class="tag ${cls}">${esc(text)}</span>`;
const trackTag = tr => tag('k k-' + TK[tr], tr);
const stTag = (status, hollow) => `<span class="tag st f-${STK[status] || 'none'}${hollow ? ' hollow' : ''}">${esc(status)}</span>`;
const deltaTag = d => ({ 新出现: '<span class="badge-d new">新出现</span>', 仍有效: '<span class="badge-d keep">仍有效</span>', 已废止: '<span class="badge-d gone">已废止</span>' }[d] || tag('out', String(d)));
const FETCH_OF = s => (s.demo ? ['虚构示意', 'none'] : (FETCH[s.fetch_status] || FETCH.listed));
const fetchTag = s => { const f = FETCH_OF(s); return `<span class="fs ${f[1]}">${f[0]}</span>`; };
const srcPills = ids => arr(ids).map(id => idBtn('s', id, get('s', id) ? `${id} · ${get('s', id).layer} 层 · ${get('s', id).claim}` : id)).join('') || '<span class="muted">—</span>';
const shortPath = p => String(p).replace(/^skills\/patent-disclosure\//, '').replace(/^skills\/patent-application\//, '申请包/');
const filePills = files => arr(files).map(f => `<button class="fp" data-act="copy-file" data-file="${esc(f)}" data-tip="${esc(f)}（点击复制路径）">${esc(shortPath(f))}</button>`).join('') || '<span class="muted">—</span>';
const sec = (h, body) => `<div class="sec"><div class="sec-h">${h}</div>${body}</div>`;
const kv = rows => `<dl class="kv">${rows.map(([k, v]) => `<dt>${esc(k)}</dt><dd>${v == null || v === '' ? '—' : v}</dd>`).join('')}</dl>`;
const isSel = (t, id) => (S.sel && S.sel.t === t && S.sel.id === id ? ' sel' : '');
const emptyHtml = (title, sub) => `<div class="empty"><b>${esc(title)}</b>${esc(sub)}<div><button class="btn sm" data-act="reset">${I.reset}清除筛选</button></div></div>`;
const shortDraft = () => String(M.draft_path || '').split('/').pop().replace(/_\d{14}\.md$/, '');

function fitHtml(x) {
  if (!M.draft_path) return '<span class="muted">无本稿</span>';
  if (!x.draft_fit) return '<span class="muted">无本稿</span>';
  const k = x.fit || 'mid';
  if (k === 'na') return `<div class="fit na">${esc(x.draft_fit)}</div>`;
  return `<div class="fit ${k}">${esc(x.draft_fit)}</div>`;
}

function dateCell(s) {
  const out = [];
  if (s.signed_on) out.push(`<div><span class="lab">署名</span>${esc(s.signed_on)}</div>`);
  if (s.published_on) out.push(`<div><span class="lab">${s.signed_on ? '挂网' : '发布'}</span>${esc(s.published_on)}</div>`);
  if (s.effective_on) out.push(`<div><span class="lab">施行</span><b>${esc(s.effective_on)}</b></div>`);
  return out.join('') || '<span class="muted">—</span>';
}

/* ---------- 顶栏、提示条、概要 ---------- */

function renderHead() {
  $('#h-title').innerHTML = `<span class="mono">${esc(M.id)}</span>`;
  $('#h-meta').innerHTML = [['时间窗', M.time_window], ['范围', M.scope], ['上次', M.previous_id], ['状态', M.status]]
    .map(([k, v]) => `<span>${esc(k)} <b>${esc(v)}</b></span>`).join('') + (M.demo ? '<span class="chip-scene demo">演示数据</span>' : '');
}

function formatCount(n) {
  if (!Number.isFinite(n)) return '';
  if (n >= 1000) return (n / 1000).toFixed(1).replace(/\.0$/, '') + 'k';
  return String(n);
}

function renderRepo() {
  const r = M.repo || {};
  const gh = $('#gh');
  if (!r.url) { gh.hidden = true; return; }
  const stars = formatCount(r.stars);
  const forks = formatCount(r.forks);
  const starTitle = stars ? `生成时 ${r.stars} stars，点击前往 Star` : 'Star 仓库';
  gh.hidden = false;
  gh.innerHTML = `<a class="gh-btn" href="${esc(r.url)}" target="_blank" rel="noopener noreferrer" title="技能仓库">${I.github}<span class="gh-t">GitHub</span></a>`
    + `<a class="gh-btn star" href="${esc(r.url)}/stargazers" target="_blank" rel="noopener noreferrer" title="${esc(starTitle)}">${I.star}<span>${stars || 'Star'}</span></a>`
    + `<a class="gh-btn" href="${esc(r.url)}/fork" target="_blank" rel="noopener noreferrer" title="Fork 仓库">${I.fork}<span>${forks || 'Fork'}</span></a>`;
}

function renderNotice() {
  const H = D.seed_health || { total: 0, items: [] };
  const bad = H.items.filter(x => x.status !== 'ok').length;
  $('#notice').innerHTML = `${I.info}<span>法规解读 ≠ 法律意见。<b>本页为政策简报，未改任何技能文件。</b>${M.demo ? ' <b>标「示意」的条目为虚构演示数据，请勿引用。</b>' : ''}</span><span class="grow"></span>` +
    (H.total ? `<button class="seed${bad ? ' bad' : ''}" data-act="seeds" title="查看种子健康">${bad ? I.warn : I.target} 种子 ${H.total - bad}/${H.total} 正常${bad ? ' · ' + bad + ' 个异常' : ''}</button>` : '') +
    `<span class="hint">页签 <kbd>1</kbd>–<kbd>7</kbd> · 搜索 <kbd>/</kbd> · 施行日推演 <kbd>W</kbd></span>`;
}

function renderSummary() {
  const F = D.funnel || { stages: [] };
  const max = Math.max(1, ...F.stages.map(s => s.n));
  const funnel = F.stages.map(s => `<div class="fn-row"><span>${esc(s.k)}</span><span class="fn-bar"><i style="width:${Math.max(2, s.n / max * 100).toFixed(1)}%"></i></span><b>${s.n}</b></div>`).join('');
  const cals = D.calendar.map(c => ({ c, st: calStatus(c), days: c.effective_on ? daysBetween(today(), c.effective_on) : NaN })).sort((a, b) => Math.abs(a.days) - Math.abs(b.days));
  const live = st => cals.filter(x => x.st === st);
  const inWin = cals.filter(x => (x.st === '现行有效' || x.st === '已被修改' || x.st === '部分失效') && x.c.effective_on >= M.window_start && x.c.effective_on <= today()).length;
  const calCard = `<div class="big-row"><span class="n">${inWin}<small>项窗内新施行</small></span></div>
    <div class="legend"><span class="f-ok"><i class="sw"></i>现行有效 ${live('现行有效').length}</span><span class="f-warn"><i class="sw"></i>已被修改 ${live('已被修改').length}</span><span class="f-pend"><i class="sw hollow"></i>尚未生效 ${live('尚未生效').length}</span></div>
    <div class="cal-list">${cals.slice(0, 3).map(x => `<button class="cal-item" data-open="c|${esc(x.c.id)}">${idPill('c', x.c.id)}<span class="t">${esc(x.c.short || x.c.instrument)}${demoTag(x.c)}</span><span class="d f-${STK[x.st]}" style="color:var(--s);font-weight:600">${esc(x.c.effective_on)} · ${esc(calDayText(x))}</span></button>`).join('')}</div>`;
  const warns = D.checks.filter(k => k.result === 'warn' || k.result === 'fail').length;
  const okN = D.candidates.filter(e => gate(e).k === 'ok').length;
  const cntCard = `<div class="cnt-grid">
      <button class="cnt" data-view="sources">观点信源 <b>${D.sources.length}</b></button>
      <button class="cnt" data-view="calendar">日历条目 <b>${D.calendar.length}</b></button>
      <button class="cnt" data-view="impacts">交底影响 <b>${D.impacts.length}</b></button>
      <button class="cnt" data-view="app">申请影响 <b>${D.application_impacts.length}</b></button>
      <button class="cnt" data-view="rejects">另议 <b>${D.rejects.length}</b></button>
      <button class="cnt" data-act="goto-checks">本稿待办 <b class="${warns ? 'warn' : ''}">${warns}</b></button>
      <button class="cnt" data-view="evolve">可采纳 E* <b>${okN}</b></button>
      <button class="cnt" data-view="evolve">受限 E* <b>${D.candidates.length - okN}</b></button></div>`;
  const att = D.attention.slice(0, 4).map((a, i) => `<button class="att" ${a.goto ? `data-open="${esc(a.goto)}"` : a.act ? `data-act="${esc(a.act)}"` : ''}><span class="n">${i + 1}</span><span>${esc(a.text)}</span><span class="go">${a.sources && a.sources.length ? `依据 ${esc(a.sources.join('、'))} →` : '查看 →'}</span></button>`).join('');
  $('#summary').innerHTML = `
    <div class="card"><div class="card-h">信源漏斗</div>${funnel}${F.note ? `<p class="fn-note">${esc(F.note)}</p>` : ''}</div>
    <div class="card"><div class="card-h">施行日历<span class="r">按距今天数</span></div>${calCard}</div>
    <div class="card"><div class="card-h">影响计数</div>${cntCard}</div>
    <div class="card att-card"><div class="card-h">${I.warn}需要关注<span class="r">结论优先</span></div><div class="att-list">${att}</div></div>`;
}

/* ---------- 工具栏 ---------- */

function tabCount(v) {
  const n = (a, b) => `<span class="n">${a}${a === b ? '' : '/' + b}</span>`;
  if (v === 'sources') return n(visibleSources().length, D.sources.length);
  if (v === 'calendar') return `<span class="n">${D.calendar.length}</span>`;
  if (v === 'impacts') return n(D.impacts.filter(depPass).length, D.impacts.length);
  if (v === 'app') return n(D.application_impacts.filter(depPass).length, D.application_impacts.length);
  if (v === 'rejects') return n(D.rejects.filter(depPass).length, D.rejects.length);
  if (v === 'evolve') return n(D.candidates.filter(depPass).length, D.candidates.length);
  return '';
}

function renderTabs() {
  $('#tabs').innerHTML = VIEWS.map((v, i) => `<button class="tab${S.view === v.id ? ' on' : ''}" data-view="${v.id}" role="tab" aria-selected="${S.view === v.id}">${esc(v.name)}<kbd>${i + 1}</kbd>${tabCount(v.id)}</button>`).join('');
}

function chipGroup(label, key, set, items) {
  return `<div class="fgroup"><span class="lbl">${esc(label)}</span>${items.map(it => `<button class="chip${set.has(it.v) ? ' on' : ''}${it.cls ? ' ' + it.cls : ''}" data-f="${key}" data-v="${esc(it.v)}">${it.sw ? `<i class="sw ${it.sw}"></i>` : ''}${esc(it.k)}<span class="n">${it.n}</span></button>`).join('')}</div>`;
}

function renderFilters() {
  const cnt = f => D.sources.filter(f).length;
  let h = '';
  const withTrack = ['sources', 'impacts', 'app', 'rejects'].includes(S.view);
  if (withTrack) {
    h += chipGroup('轨道', 'track', S.track, TRACKS.map(tr => ({ v: tr, k: tr, n: cnt(s => s.track === tr), sw: 'k-' + TK[tr] })));
    if (S.view === 'sources') {
      h += chipGroup('层', 'layer', S.layer, ['A', 'B', '另议'].map(l => ({ v: l, k: l === '另议' ? '另议' : l + ' 层', n: cnt(s => s.layer === l) })));
      h += chipGroup('增量', 'delta', S.delta, ['新出现', '仍有效', '已废止'].map(d => ({ v: d, k: d, n: cnt(s => s.delta === d) })));
    }
  }
  if (S.view === 'sources' || S.view === 'calendar') {
    const effN = st => D.sources.filter(s => effState(s) === st).length;
    h += chipGroup('施行', 'eff', S.eff, ['已施行', '未施行'].map(st => ({ v: st, k: st, n: effN(st), cls: st === '未施行' ? 'pend' : '' })));
  }
  const active = !noFilter();
  $('#filters').innerHTML = h + (active ? `<button class="chip" data-act="reset">${I.reset}重置</button>` : '') +
    `<span class="rcount">${S.view === 'sources' ? `显示 ${visibleSources().length} / ${D.sources.length}` : active ? '已筛选' : ''}</span>`;
}

function renderWhatifBar() {
  const bar = $('#whatif-bar');
  if (!S.whatif) { bar.hidden = true; return; }
  bar.hidden = false;
  const d = today();
  let changed = 0;
  D.calendar.forEach(c => { if (c.effective_on && (c.effective_on <= TODAY) !== (c.effective_on <= d)) changed++; });
  const sum = d === TODAY ? '与简报日相比没有变化。' : d > TODAY ? `另有 <b>${changed}</b> 项届时已施行，可作为当前硬性要求。` : `<b>${changed}</b> 项当时尚未施行，不得写成硬性要求。`;
  bar.innerHTML = `<label>假设简报日为 <input id="wf-date" type="date" min="${esc(M.window_start || '2024-01-01')}" max="2028-12-31" value="${esc(d)}"></label><span class="grow">${I.target} 推演：在这一天写交底，哪些规则已经生效。<span class="sum">${sum}</span></span><button class="btn sm" data-act="whatif-off">退出推演</button>`;
}

/* ---------- 时间轴 ---------- */

function timelineSvg() {
  const items = D.calendar.map(c => ({ c, st: calStatus(c), days: c.effective_on ? daysBetween(today(), c.effective_on) : NaN })).sort((a, b) => (a.c.effective_on || '').localeCompare(b.c.effective_on || ''));
  const W = 1000, L = 250, R = 172, rowH = 46, top = 38;
  const pub = c => c.published_on || c.signed_on || c.effective_on;
  // 横轴只从「本窗内施行」的条目最早的公布日起画；更早的基线条目贴左边显示，免得把近期的条形压扁
  const live = items.filter(it => it.c.effective_on && it.c.effective_on >= M.window_start);
  const s0 = live.length ? Math.min(...live.map(it => dnum(pub(it.c)))) : dnum(M.window_start);
  const f0 = new Date(s0 - 34 * DAY);
  const t0 = Date.UTC(f0.getUTCFullYear(), f0.getUTCMonth(), 1);
  const t1 = Math.max(...items.map(it => dnum(it.c.effective_on)).filter(Number.isFinite).concat([dnum(TODAY)])) + 80 * DAY;
  const x = d => L + (dnum(d) - t0) / (t1 - t0) * (W - L - R);
  const H = top + items.length * rowH + 22;
  let h = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="施行日历时间轴">`;
  const d0 = new Date(t0), d1 = new Date(t1);
  for (let y = d0.getUTCFullYear(); y <= d1.getUTCFullYear(); y++) {
    for (let m = 0; m < 12; m += 3) {
      const dd = y + '-' + String(m + 1).padStart(2, '0') + '-01';
      if (dnum(dd) < t0 || dnum(dd) > t1) continue;
      const xx = x(dd), jan = m === 0;
      h += `<line class="tl-axis" x1="${xx.toFixed(1)}" y1="${top - 14}" x2="${xx.toFixed(1)}" y2="${H - 20}"/><text class="tl-tick" x="${(xx + 4).toFixed(1)}" y="${H - 6}">${jan ? y : String(y).slice(2) + '.' + String(m + 1).padStart(2, '0')}</text>`;
    }
  }
  const tx = Math.min(Math.max(x(today()), L), W - R);
  h += `<line class="tl-today" x1="${tx.toFixed(1)}" y1="${top - 22}" x2="${tx.toFixed(1)}" y2="${H - 20}"/><text class="tl-today-lbl" x="${tx.toFixed(1)}" y="${top - 26}" text-anchor="middle">${S.whatif ? '推演日 ' : '今天 '}${today()}</text>`;
  items.forEach((it, i) => {
    const c = it.c, yy = top + i * rowH + 16, k = STK[it.st] || 'none';
    const p = pub(c), early = p && dnum(p) < t0, off = c.effective_on && dnum(c.effective_on) < t0;
    const x0 = early || off ? L + 12 : x(p), x1 = off ? L + 12 : x(c.effective_on);
    const sup = arr(c.supersedes).join('、');
    h += `<g class="tl-row f-${k}" data-open="c|${esc(c.id)}" tabindex="0" role="button" aria-label="${esc(c.id + ' ' + c.instrument)}">`;
    h += `<text class="tl-label" x="8" y="${yy}"><tspan class="rid">${esc(c.id)}</tspan> ${esc(c.short || c.instrument)}${c.demo ? ' · 示意' : ''}</text>`;
    if (sup) h += `<text class="tl-sub" x="8" y="${yy + 13}">替代 ${esc(sup)}</text>`;
    h += `<rect x="${L}" y="${yy - 18}" width="${W - L}" height="${rowH - 2}" fill="transparent"/>`;
    if (early || off) h += `<text class="tl-edge" x="${L - 2}" y="${yy + 4}">◂</text>`;
    if (off) {
      h += `<circle class="tl-ring" cx="${x1.toFixed(1)}" cy="${yy}" r="6"/>`;
      h += `<text class="tl-note" x="${(x1 + 11).toFixed(1)}" y="${yy + 4}">${esc(c.effective_on)} · ${esc(calDayText(it))} · 早于图示范围</text>`;
    } else {
      h += `<rect class="tl-rect" x="${Math.min(x0, x1).toFixed(1)}" y="${yy - 5}" width="${Math.max(x1 - x0, 3).toFixed(1)}" height="10" rx="5"/>`;
      h += `<circle class="tl-ring" cx="${x0.toFixed(1)}" cy="${yy}" r="5"/>`;
      h += `<circle class="tl-dot" cx="${x1.toFixed(1)}" cy="${yy}" r="6"/>`;
      h += `<text class="tl-note" x="${(x1 + 11).toFixed(1)}" y="${yy + 4}">${esc(c.effective_on)} · ${esc(calDayText(it))}</text>`;
    }
    h += `</g>`;
  });
  return h + '</svg>';
}

/* ---------- 概览 ---------- */

function matrixHtml() {
  const cnt = {};
  D.sources.forEach(s => arr(s.affects).forEach(a => { cnt[s.track + '|' + a] = (cnt[s.track + '|' + a] || 0) + 1; }));
  let h = '<table class="mx"><thead><tr><th class="corner">轨道 \\ 影响面</th>' + AFFECTS.map(a => `<th>${esc(a)}</th>`).join('') + '</tr></thead><tbody>';
  TRACKS.forEach(tr => {
    h += `<tr><th class="rh k-${TK[tr]}"><i class="sw"></i>${esc(tr)}</th>`;
    AFFECTS.forEach(a => {
      const n = cnt[tr + '|' + a] || 0;
      h += `<td><button class="mcell ${n >= 3 ? 'dense' : n ? 'sparse' : 'unchecked'}" data-mx="${esc(tr)}"${n ? ` title="${esc(tr)} → ${esc(a)}：${n} 条，点击筛选"` : ' disabled'}>${n || '·'}</button></td>`;
    });
    h += '</tr>';
  });
  return h + '</tbody></table><div class="mx-legend"><span class="row"><i class="blk" style="background:var(--t-subj)"></i>3 条及以上</span><span class="row"><i class="blk" style="background:#F6C343"></i>1–2 条</span><span class="row"><i class="blk" style="background:var(--f-none-soft);box-shadow:inset 0 0 0 1px var(--line)"></i>无</span></div>';
}

function ledgerHtml(compact) {
  if (!D.ledger.length) return '<p class="card-b muted">还没有登记口径。</p>';
  const cnt = st => D.ledger.filter(r => r.status === st).length;
  const stale = D.ledger.filter(r => !r.verified_on).length;
  const head = compact
    ? `<div class="legend"><span class="f-ok"><i class="sw"></i>现行有效 ${cnt('现行有效')}</span><span class="f-warn"><i class="sw hollow"></i>已被修改 ${cnt('已被修改')}</span><span class="f-none"><i class="sw hollow"></i>未收录 ${cnt('未收录')}</span><span class="f-warn">从未核验 ${stale}</span></div>`
    : '';
  const rows = D.ledger.map(r => `<tr class="row${isSel('r', r.id)}" data-open="r|${r.id}" data-row="r|${r.id}">
      <td class="st">${idLine('r', r.id, `${esc(r.statement)}${compact ? '' : `<div class="muted">${esc(r.note || '')}</div>`}`)}</td>
      <td>${stTag(r.status, r.status === '未收录')}${r.issue ? `<div class="c2"><span class="gate f-warn" data-tip="${esc(r.issue)}">${I.warn}${esc(r.issue_short || '待核')}</span></div>` : ''}</td>
      ${compact ? '' : `<td class="muted">${esc(r.instrument || '—')}<br>${esc(r.section || '')}${r.effective_on ? ' · 施行 ' + esc(r.effective_on) : ''}</td>`}
      ${compact ? '' : `<td>${r.verified_on ? `<span class="fs ok">${esc(r.verified_on)}</span>` : '<span class="fs pend">从未核验</span>'}</td>`}
      ${compact ? '' : `<td class="files">${arr(r.embedded_in).length ? filePills(r.embedded_in) : '<span class="muted">技能内无对应口径</span>'}</td>`}
      ${compact ? '' : `<td><div class="rel">${srcPills(r.sources)}</div></td>`}
    </tr>`).join('');
  const cols = compact
    ? '<colgroup><col><col style="width:118px"></colgroup><thead><tr><th>口径</th><th>时效性</th></tr></thead>'
    : '<colgroup><col><col style="width:132px"><col style="width:150px"><col style="width:96px"><col style="width:190px"><col style="width:92px"></colgroup><thead><tr><th>口径</th><th>时效性</th><th>出处</th><th>核验</th><th>内嵌于</th><th>关联</th></tr></thead>';
  return head + `<div class="tbl-in-card tbl-scroll"><table class="ct">${cols}<tbody>${rows}</tbody></table></div>`;
}

function checksHtml(compact) {
  if (!D.checks.length) return '<p class="card-b muted">本稿没有体检项。</p>';
  const rows = D.checks.map(k => `<tr class="row${isSel('k', k.id)}" data-open="k|${k.id}" data-row="k|${k.id}">
      <td class="st">${idLine('k', k.id, `<b>${esc(k.topic)}</b><div class="muted">${esc(k.finding)}</div>`)}</td>
      <td><span class="res ${k.result}">${k.result === 'pass' ? I.check : k.result === 'info' ? I.info : I.warn}${RES_ZH[k.result] || esc(k.result)}</span></td>
      ${compact ? '' : `<td class="muted">${k.kind === '脚本' ? '脚本项' : '语义项'}</td>`}
      <td class="muted ell" data-tip="${esc(k.where)}">${esc(k.where)}</td>
      <td><div class="rel">${srcPills(k.sources)}</div></td>
    </tr>`).join('');
  const cols = compact
    ? '<colgroup><col><col style="width:70px"><col style="width:118px"><col style="width:104px"></colgroup><thead><tr><th>检查项 · 发现</th><th>结果</th><th>位置</th><th>依据</th></tr></thead>'
    : '<colgroup><col><col style="width:74px"><col style="width:60px"><col style="width:150px"><col style="width:110px"></colgroup><thead><tr><th>检查项 · 发现</th><th>结果</th><th>类型</th><th>位置</th><th>依据</th></tr></thead>';
  return `<div class="tbl-in-card tbl-scroll"><table class="ct">${cols}<tbody>${rows}</tbody></table></div>`;
}

function seedsHtml() {
  const H = D.seed_health;
  const bad = H.items.filter(x => x.status !== 'ok');
  const ZH = { ok: ['正常', 'ok'], 404: ['404', 'bad'], tls: ['需浏览器', 'warn'], empty: ['取不到条目', 'warn'], redirect: ['跳转未跟进', 'warn'], browser: ['需浏览器', 'warn'], failed: ['抓取失败', 'bad'], http: ['抓取失败', 'warn'] };
  if (!bad.length) return `<p class="card-b">${H.total} 个种子全部正常。</p>`;
  return `<p class="card-b">${H.total} 个种子中 ${bad.length} 个异常，其余 ${H.total - bad.length} 个正常（${esc(H.checked_at || '')}）。</p>
    <div class="tbl-in-card tbl-scroll"><table class="ct"><colgroup><col style="width:150px"><col style="width:104px"><col><col style="width:150px"></colgroup><thead><tr><th>种子</th><th>状态</th><th>说明</th><th>建议</th></tr></thead><tbody>${bad.map(x => { const z = ZH[x.status] || [x.status, 'warn']; return `<tr><td class="ell" data-tip="${esc(x.url)}"><a href="${esc(x.url)}" target="_blank" rel="noopener noreferrer">${esc(x.title)}</a></td><td><span class="fs ${z[1]}">${esc(z[0])}</span></td><td>${esc(x.note)}</td><td class="muted">${esc(x.fix || '')}</td></tr>`; }).join('')}</tbody></table></div>`;
}

function qualityHtml() {
  const fail = D.quality.filter(q => !q.ok).length;
  return `<div class="legend" style="margin:0 0 6px"><span class="${fail ? 'f-bad' : 'f-ok'}">${fail ? I.x + ' ' + fail + ' 项未过' : I.check + ' 全部通过'}</span><span class="muted">${D.quality.length - fail} / ${D.quality.length}</span></div>` +
    D.quality.map(q => `<div class="cal-item static" style="cursor:default"><span class="res ${q.ok ? 'pass' : 'fail'}">${q.ok ? I.check : I.x}${esc(q.k)}</span></div>`).join('');
}

function viewOverview() {
  const hasDraft = !!M.draft_path;
  const seeds = `<div class="card" id="seed-card"><div class="card-h">种子健康<span class="r">${D.seed_health.total} 个信源种子</span></div>${seedsHtml()}</div>`;
  const quality = `<div class="card"><div class="card-h">质量自检 · 全过制</div>${qualityHtml()}</div>`;
  const checks = hasDraft
    ? `<div class="card" id="checks-card"><div class="card-h">本稿体检<span class="r" data-tip="${esc(M.draft_path)}">${esc(shortDraft())}</span></div>${checksHtml(true)}</div>`
    : `<div class="card"><div class="card-h">本稿体检</div><p class="card-b muted">工作区没有交底定稿，本次未做体检。</p></div>`;
  return `<div class="card"><div class="card-h">施行时间轴<span class="r">空心圈 = 公布 · 实心点 = 施行 · 竖线 = ${S.whatif ? '推演日' : '今天'} · 点一行看详情</span></div>${timelineSvg()}</div>
    <div class="grid2">
      <div class="col"><div class="card"><div class="card-h">轨道 × 影响面<span class="r">点格子按轨道筛选</span></div>${matrixHtml()}</div>${quality}</div>
      <div class="col"><div class="card"><div class="card-h">口径台账<span class="r">技能里现有口径的出处与核验状态</span></div>${ledgerHtml(true)}<p class="fn-note">完整台账在「进化附录」页签。口径台账是进化附录的对照对象：先知道技能里现在写了什么，才知道该改哪一条。</p></div></div>
    </div>
    <div class="grid2"><div class="col">${checks}</div><div class="col">${seeds}</div></div>`;
}

/* ---------- 观点 ↔ 信源 ---------- */

function grpRow(tr, n, open) {
  return `<tr class="grp"><td colspan="4"><div class="grp-l k-${TK[tr]}"><button class="grp-btn" data-tgl="g|${esc(tr)}" aria-expanded="${open}" title="折叠 / 展开">${I.caret}</button>${trackTag(tr)}<b>${n} 条</b></div></td></tr>`;
}

function sourceRow(s) {
  const dep = dependents(s.id);
  const cls = s.delta === '新出现' ? 'd-new' : s.delta === '已废止' ? 'd-gone' : 'd-keep';
  const f = FETCH_OF(s);
  const rel = [...dep.i.map(x => ['i', x.id]), ...dep.a.map(x => ['a', x.id]), ...dep.e.map(x => ['e', x.id]), ...dep.x.map(x => ['x', x.id])].map(([t, id]) => idBtn(t, id)).join('');
  const chips = `${s.layer === 'A' ? tag('solid', 'A 层') : s.layer === 'B' ? tag('lay-b', 'B 层') : tag('out', '另议')}${s.evidence_level && s.evidence_level !== s.layer ? tag('out', '证据 ' + s.evidence_level) : ''}${deltaTag(s.delta)}`;
  return `<tr class="row ${cls}${isSel('s', s.id)}" data-open="s|${esc(s.id)}" data-row="s|${esc(s.id)}">
      <td class="st claim">${idLine('s', s.id, `<div class="chips">${chips}</div><div class="c1">${hl(s.claim)}</div><div class="c2">${s.instrument ? `<span class="mono">${hl(s.instrument)}</span>` : ''}${s.section ? `<span>${hl(s.section)}</span>` : ''}<span class="fs ${f[1]}">${f[0]}</span>${effState(s) === '无施行日' ? '' : `<span class="tag st f-${effState(s) === '已施行' ? 'ok' : 'pend'}">${effState(s)}</span>`}${demoTag(s)}</div>`)}</td>
      <td class="dates">${dateCell(s)}</td>
      <td class="src"><a class="t" href="${esc(s.source_url)}" target="_blank" rel="noopener noreferrer" data-tip="${esc(s.source_url)}">${esc(s.source_title)} ↗</a></td>
      <td><div class="rel">${rel || '<span class="muted">—</span>'}</div></td>
    </tr>`;
}

function viewSources() {
  const vis = visibleSources();
  if (!vis.length) return emptyHtml('没有符合条件的观点', '换个关键词，或清除筛选。');
  let rows = '';
  TRACKS.forEach(tr => {
    const list = vis.filter(s => s.track === tr);
    if (!list.length) return;
    const open = S.grp['g|' + tr] !== false;
    rows += grpRow(tr, list.length, open);
    if (!open) return;
    list.forEach(s => { rows += sourceRow(s); });
    const cov = (D.coverage || {})[tr];
    if (cov && noFilter()) rows += `<tr class="note"><td colspan="4">${esc(cov)}</td></tr>`;
  });
  return `<div class="tbl-wrap"><div class="tbl-scroll"><table class="ct src">
    <colgroup><col><col style="width:112px"><col style="width:200px"><col style="width:130px"></colgroup>
    <thead><tr><th>观点摘要</th><th>日期</th><th>信源</th><th>影响链 →</th></tr></thead><tbody>${rows}</tbody></table></div></div>`;
}

/* ---------- 施行日历 ---------- */

function viewCalendar() {
  const list = D.calendar.map(c => ({ c, st: calStatus(c), days: c.effective_on ? daysBetween(today(), c.effective_on) : NaN })).sort((a, b) => (a.c.effective_on || '').localeCompare(b.c.effective_on || ''));
  const shown = list.filter(x => !S.eff.size || S.eff.has(x.st === '尚未生效' ? '未施行' : '已施行'));
  const rows = shown.map(x => {
    const c = x.c, k = STK[x.st] || 'none';
    const hard = x.st === '已废止' ? '<span class="muted">—</span>' : x.st === '尚未生效' ? `<span class="res warn">${I.warn}否 · 尚未施行</span>` : '<span class="res pass">' + I.check + '可作当前要求</span>';
    const sub = [arr(c.supersedes).length ? '替代 ' + esc(c.supersedes.join('、')) : '', c.applies_to ? esc(c.applies_to) : ''].filter(Boolean).map(t => `<div>${t}</div>`).join('');
    return `<tr class="row f-${k}${isSel('c', c.id)}" data-open="c|${esc(c.id)}" data-row="c|${esc(c.id)}">
        <td class="st">${idLine('c', c.id, `<b>${esc(c.instrument)}</b>${demoTag(c)}<div class="muted">${esc(c.kind || '')}</div>`)}</td>
        <td class="dates">${esc(c.signed_on || '—')}</td>
        <td class="dates">${esc(c.published_on || '—')}</td>
        <td class="dates"><b>${esc(c.effective_on)}</b><div class="muted">${esc(calDayText(x))}</div></td>
        <td>${stTag(x.st)}</td>
        <td>${hard}</td>
        <td class="muted">${sub || '—'}</td>
        <td><div class="rel">${arr(c.source_ids).map(id => idBtn('s', id)).join('') || '<span class="muted">—</span>'}</div></td>
      </tr>`;
  }).join('');
  return `<div class="card"><div class="card-h">施行时间轴<span class="r">署名日、挂网日、施行日分开记；条形从挂网日画到施行日</span></div>${timelineSvg()}</div>
    <div class="tbl-wrap"><div class="tbl-scroll"><table class="ct">
      <colgroup><col><col style="width:92px"><col style="width:92px"><col style="width:112px"><col style="width:92px"><col style="width:124px"><col><col style="width:96px"></colgroup>
      <thead><tr><th>文件</th><th>署名</th><th>挂网</th><th>施行</th><th>时效性</th><th>当前硬性要求</th><th>替代 / 适用范围</th><th>关联信源</th></tr></thead><tbody>${rows}</tbody></table></div></div>`;
}

/* ---------- 影响、另议 ---------- */

function impactRow(x, t) {
  const pend = arr(x.depends_on).some(id => { const s = get('s', id); return s && s.effective_on && s.effective_on > today(); });
  const sc = { 高: 'f-bad', 中: 'f-warn', 低: 'f-ok' }[x.sev] || '';
  return `<tr class="row${sc ? ' ' + sc : ''}${isSel(t, x.id)}" data-open="${t}|${esc(x.id)}" data-row="${t}|${esc(x.id)}">
      <td class="st">${idLine(t, x.id, `<b>${esc(x.topic)}</b>${demoTag(x)}${pend ? `<div class="c2"><span class="fs pend">依赖信源尚未施行</span></div>` : ''}`)}</td>
      <td><div class="rel">${srcPills(x.depends_on)}</div></td>
      <td>${esc(x.writing_advice)}</td>
      <td>${fitHtml(x)}</td>
      <td class="files">${filePills(x.map_files)}</td>
    </tr>`;
}

function impactTable(list, t, head) {
  const rows = list.filter(depPass);
  const body = rows.length ? rows.map(x => impactRow(x, t)).join('') : `<tr><td colspan="5" class="muted" style="text-align:center;padding:32px">没有符合条件的影响项。</td></tr>`;
  return `<div class="tbl-wrap"><div class="tbl-scroll"><table class="ct">
    <colgroup><col style="width:210px"><col style="width:104px"><col><col style="width:250px"><col style="width:190px"></colgroup>
    <thead><tr><th>主题</th><th>依赖信源</th><th>${head}</th><th>对本稿</th><th>相关文件（仅说明）</th></tr></thead><tbody>${body}</tbody></table></div></div>`;
}

function viewImpacts() {
  const warns = D.checks.filter(k => k.result === 'warn' || k.result === 'fail').length;
  const draft = M.draft_path
    ? `<div class="card" id="checks-card" style="margin-top:14px"><div class="card-h">本稿体检<span class="r">${warns ? `<span class="f-warn">${warns} 项待改</span> · ` : ''}脚本项先跑，模型只解释语义项</span></div>${checksHtml(false)}<p class="fn-note">脚本项 = 可用正则或清单确定性检查的项；语义项 = 需要读正文判断的项。「没读到」不等于「没有」，未覆盖处不结论。</p></div>`
    : '';
  return draft + impactTable(D.impacts, 'i', '对交底写法');
}

function viewApp() {
  return `<p class="card-b muted" style="margin:14px 0 0">只说明，不改申请包。<b>${esc(M.application_draft_path ? '已对照申请产出：' + M.application_draft_path : '工作区暂无申请产出，「对本稿」列为空。')}</b></p>` + impactTable(D.application_impacts, 'a', '对申请文件写法');
}

function viewRejects() {
  const rows = D.rejects.filter(depPass);
  const body = rows.length ? rows.map(x => `<tr class="row${isSel('x', x.id)}" data-open="x|${esc(x.id)}" data-row="x|${esc(x.id)}">
      <td class="st">${idLine('x', x.id, `<b>${esc(x.item)}</b>`)}</td>
      <td>${tag('out', x.affects)}</td>
      <td>${esc(x.reason)}</td>
      <td><div class="rel">${srcPills(x.depends_on)}</div></td>
    </tr>`).join('') : `<tr><td colspan="4" class="muted" style="text-align:center;padding:32px">没有符合条件的另议项。</td></tr>`;
  const cases = D.sources.filter(s => s.case);
  const cards = cases.length ? `<div class="card" style="margin-top:14px"><div class="card-h">案例卡<span class="r">B 层 · 案例口径 ≠ 审查指南，只作对照</span></div><div class="case-grid">${cases.map(s => { const c = s.case; return `<div class="case"><h4>${idBtn('s', s.id)} ${esc(c.title)}</h4><dl class="kv">${[['专利号', esc(c.patent_no)], ['专利权人', esc(c.owner)], ['请求人', esc(c.requester)], ['审查决定', esc(c.decision)], ['结果', esc(c.outcome)], ['焦点', esc(c.focus)]].map(([k, v]) => `<dt>${k}</dt><dd>${v}</dd>`).join('')}</dl><p>${esc(c.point)}</p><button class="lnk more" data-open="s|${esc(s.id)}">查看信源详情 →</button></div>`; }).join('')}</div></div>` : '';
  return `<div class="tbl-wrap"><div class="tbl-scroll"><table class="ct">
    <colgroup><col style="width:220px"><col style="width:80px"><col><col style="width:150px"></colgroup>
    <thead><tr><th>项</th><th>影响面</th><th>理由 / 要点</th><th>关联</th></tr></thead><tbody>${body}</tbody></table></div></div>${cards}`;
}

/* ---------- 进化附录 ---------- */

function gateTag(g) {
  if (g.k === 'ok') return `<span class="gate f-ok">${I.check}${g.zh}</span>`;
  return `<span class="gate ${GATE_CLS[g.k] || 'f-warn'}" data-tip="${esc(g.why)}">${g.k === 'demo' ? I.info : I.warn}${g.zh}</span>`;
}

function viewEvolve() {
  const rows = D.candidates.filter(depPass).map(e => {
    const g = gate(e);
    return `<tr class="row${isSel('e', e.id)}" data-open="e|${esc(e.id)}" data-row="e|${esc(e.id)}">
        <td class="st">${idLine('e', e.id, esc(e.action))}</td>
        <td>${tag('out', e.affects)}${demoTag(e)}</td>
        <td><div class="rel">${srcPills(e.depends_on)}</div><div class="c2">${gateTag(g)}</div></td>
        <td class="files">${filePills(e.touch_files)}</td>
        <td>${esc(e.risk)}</td>
        <td>${tag(e.recommendation === '搁置' ? 'out' : 'st f-' + (g.k === 'ok' ? 'ok' : 'none'), e.recommendation)}</td>
      </tr>`;
  }).join('');
  const okN = D.candidates.filter(e => gate(e).k === 'ok').length;
  return `<div class="tbl-wrap"><div class="tbl-scroll"><table class="ct">
    <colgroup><col><col style="width:60px"><col style="width:150px"><col style="width:200px"><col style="width:150px"><col style="width:64px"></colgroup>
    <thead><tr><th>建议动作</th><th>影响面</th><th>依赖信源 · 门禁</th><th>可能改动的文件</th><th>风险 / 备注</th><th>建议</th></tr></thead><tbody>${rows}</tbody></table></div></div>
    <div class="card" style="margin-top:14px"><div class="card-h">口径台账<span class="r">${D.ledger.length} 条 · 可对照 E* ${okN} 条</span></div>${ledgerHtml(false)}<p class="fn-note">状态枚举沿用法律数据库的法规时效性：现行有效 / 已被修改 / 尚未生效 / 已废止；「未收录」表示官方已有口径而技能里没有对应规则。核验日为空的条目从未对照过官方原文。</p></div>`;
}

/* ---------- 视图切换 ---------- */

function renderView() {
  const v = S.view;
  $('#view').innerHTML = v === 'overview' ? viewOverview() : v === 'sources' ? viewSources() : v === 'calendar' ? viewCalendar() : v === 'impacts' ? viewImpacts() : v === 'app' ? viewApp() : v === 'rejects' ? viewRejects() : viewEvolve();
  markSelection();
}

function markSelection() {
  $$('#view tr.row').forEach(tr => tr.classList.toggle('sel', !!S.sel && tr.dataset.row === S.sel.t + '|' + S.sel.id));
}

function setView(v) {
  S.view = v;
  renderTabs(); renderFilters(); renderView();
  window.scrollTo({ top: 0 });
}

function clearFilters() {
  S.track.clear(); S.layer.clear(); S.delta.clear(); S.eff.clear();
  S.q = ''; $('#q').value = '';
}

function renderAll() {
  renderNotice(); renderSummary(); renderTabs(); renderFilters(); renderWhatifBar(); renderView();
  if (S.sel) renderDrawer();
}

function open(t, id) {
  const d = get(t, id);
  if (!d) return;
  if ((HOME[t] || 'overview') !== S.view) S.view = HOME[t] || 'overview';
  if (t === 's' && !srcPass(d)) clearFilters();
  S.sel = { t, id };
  renderTabs(); renderFilters(); renderView(); renderDrawer(); openDrawer();
  const el = $(`#view [data-row="${t}|${id}"]`);
  if (el) {
    el.scrollIntoView({ block: 'center', behavior: 'smooth' });
    el.classList.remove('flash');
    void el.offsetWidth;
    el.classList.add('flash');
  }
}

/* ---------- 抽屉 ---------- */

function openDrawer() { $('#drawer').classList.add('open'); document.body.classList.add('drawer-open'); }
function closeDrawer() { $('#drawer').classList.remove('open'); document.body.classList.remove('drawer-open'); S.sel = null; markSelection(); }

function depTree(s) {
  const dep = dependents(s.id);
  const rows = [
    ['信源', [idPill('s', s.id, true)]],
    ['施行日历', calOf(s.id).map(c => idBtn('c', c.id))],
    ['交底影响', dep.i.map(x => idBtn('i', x.id))],
    ['申请影响', dep.a.map(x => idBtn('a', x.id))],
    ['另议', dep.x.map(x => idBtn('x', x.id))],
    ['进化附录', dep.e.map(x => idBtn('e', x.id))]
  ];
  return `<div class="dep-tree">${rows.map(([k, v]) => `<div class="d"><span class="l">${k}</span><span class="rel">${v.join('') || '<span class="muted">—</span>'}</span></div>`).join('')}</div>`;
}

function citationText(s) {
  return `[${s.id}] ${s.source_title}. 国家知识产权局, ${s.signed_on || s.published_on || ''}. ${s.source_url}`;
}

function drawerSource(s) {
  const dep = dependents(s.id);
  const files = arr(s.map_files).length ? s.map_files : [...new Set([...dep.i, ...dep.a].flatMap(x => arr(x.map_files)))];
  return sec('信源', kv([
    ['层', s.layer === 'A' ? '<b>A 层</b>　局令、法律、细则、指南正文、官网公告；可进主表' : s.layer === 'B' ? '<b>B 层</b>　发布会、答问、典型案例、司法解释；不得单独支撑 E*' : '<b>另议</b>　只记，不写成全国硬性要求'],
    ['证据等级', esc(s.evidence_level || '—')], ['轨道', esc(s.track)], ['增量', esc(s.delta)], ['影响面', esc(arr(s.affects).join('、'))],
    ['文件', esc(s.instrument || '—')], ['章节', esc(s.section || '—')],
    ['署名日', esc(s.signed_on || '—')], ['挂网日', esc(s.published_on || '—')], ['施行日', s.effective_on ? `${esc(s.effective_on)}　${stTag(effState(s) === '已施行' ? '现行有效' : '尚未生效')}` : '—']
  ]))
    + sec('原文摘录', `<div class="box quote s f-${s.fetch_status === 'verified' ? 'ok' : s.demo ? 'none' : 'warn'}">${esc(s.excerpt)}</div><div class="sub-line">${fetchTag(s)}<span>抓取于 ${esc(s.fetched_at)}</span>${s.attachment ? `<span>${esc(s.attachment)}</span>` : ''}${demoTag(s)}</div>`)
    + (s.pending ? sec('待核', `<div class="callout">${I.warn}<div>${esc(s.pending)}</div></div>`) : '')
    + (s.case ? sec('案例卡', kv([['专利号', esc(s.case.patent_no)], ['专利权人', esc(s.case.owner)], ['请求人', esc(s.case.requester)], ['审查决定', esc(s.case.decision)], ['结果', esc(s.case.outcome)], ['争议焦点', esc(s.case.focus)]]) + `<div class="callout" style="margin-top:8px">${I.warn}<div>案例阐释标准，不能代替指南条文；司法与案例口径默认进另议。</div></div>`) : '')
    + sec('影响链', depTree(s))
    + sec('相关文件（仅对题，不等于授权修改）', `<div class="chips">${arr(files).map(f => `<button class="fp" data-act="copy-file" data-file="${esc(f)}" data-tip="${esc(f)}（点击复制路径）">${esc(f)}</button>`).join('') || '<span class="muted">主题映射表无对应行</span>'}</div>`)
    + `<div class="actions"><a class="btn" href="${esc(s.source_url)}" target="_blank" rel="noopener noreferrer">${I.ext}打开原文</a><button class="btn" data-act="copy-url">${I.copy}复制链接</button><button class="btn" data-act="copy-cite">复制引用</button><button class="btn" data-act="locate">${I.locate}在表中定位</button></div>`;
}

function drawerCal(c) {
  const st = calStatus(c);
  const days = c.effective_on ? daysBetween(today(), c.effective_on) : NaN;
  return sec('施行日历', kv([
    ['文件', `<b>${esc(c.instrument)}</b>${demoTag(c)}`], ['种类', esc(c.kind || '—')], ['署名日', esc(c.signed_on || '—')], ['挂网日', esc(c.published_on || '—')],
    ['施行日', `${esc(c.effective_on)}　${stTag(st)}`],
    ['距今', isNaN(days) ? '—' : days > 0 ? `还有 ${days} 天` : `已过去 ${-days} 天`],
    ['当前硬性要求', st === '已废止' ? '—' : st === '尚未生效' ? '<span class="f-warn">否 · 尚未施行，只能入日历</span>' : '<span class="f-ok">是</span>'],
    ['替代', esc(arr(c.supersedes).join('；') || '—')], ['适用范围 / 过渡', esc(c.applies_to || '—')], ['备注', esc(c.note || '—')]
  ]))
    + dateBox(c)
    + sec('关联信源', `<div class="chips">${arr(c.source_ids).map(id => idBtn('s', id)).join('') || '<span class="muted">—</span>'}</div>`)
    + `<div class="actions"><a class="btn" href="${esc(c.source_url)}" target="_blank" rel="noopener noreferrer">${I.ext}打开原文</a><button class="btn" data-act="copy-url" data-url="${esc(c.source_url)}">${I.copy}复制链接</button><button class="btn" data-act="locate">${I.locate}在日历中定位</button></div>`;
}

/* 三个日期分开摆：署名 → 挂网 → 施行，并给出公布到施行的间隔 */
function dateBox(c) {
  const p = c.published_on || c.signed_on;
  const gap = p && c.effective_on ? daysBetween(p, c.effective_on) : NaN;
  return `<div class="dates3 f-${STK[calStatus(c)]}"><div class="d3"><span>署名日</span><b>${esc(c.signed_on || '—')}</b></div><i>→</i><div class="d3"><span>挂网日</span><b>${esc(c.published_on || '—')}</b></div><i>→</i><div class="d3"><span>施行日</span><b>${esc(c.effective_on)}</b></div></div>
    <div class="sub-line" style="margin:0 0 18px"><span>${isNaN(gap) ? '' : '公布到施行相隔 ' + gap + ' 天'}</span>${stTag(calStatus(c))}</div>`;
}

function drawerImpact(x, t) {
  const files = arr(x.map_files);
  return sec(t === 'i' ? '对交底写法' : '对申请文件写法', kv([
    ['主题', `<b>${esc(x.topic)}</b>`],
    ['写法建议', esc(x.writing_advice)],
    ['对本稿', fitHtml(x)],
    ['影响等级', esc(x.sev || '—')]
  ]))
    + sec('依赖信源', `<div class="chips">${srcPills(x.depends_on)}</div>`)
    + sec('相关文件（仅说明，不改申请包）', `<div class="chips">${files.map(f => `<button class="fp" data-act="copy-file" data-file="${esc(f)}" data-tip="${esc(f)}（点击复制路径）">${esc(f)}</button>`).join('') || '<span class="muted">—</span>'}</div>`)
    + `<div class="actions"><button class="btn" data-act="copy-text" data-text="${esc(x.writing_advice)}">${I.copy}复制写法建议</button><button class="btn" data-act="locate">${I.locate}在表中定位</button></div>`;
}

function drawerReject(x) {
  return sec('另议', kv([['影响面', tag('out', x.affects)], ['项', `<b>${esc(x.item)}</b>`], ['理由 / 要点', esc(x.reason)]]))
    + sec('关联信源', `<div class="chips">${srcPills(x.depends_on)}</div>`)
    + `<div class="actions"><button class="btn" data-act="locate">${I.locate}在表中定位</button></div>`;
}

function drawerCand(e) {
  const g = gate(e);
  return sec('进化候选', kv([['影响面', tag('out', e.affects)], ['门禁', gateTag(g)], ['建议动作', esc(e.action)], ['风险 / 备注', esc(e.risk)], ['建议', esc(e.recommendation)]])
    + (g.k === 'ok' ? '' : `<div class="callout" style="margin-top:10px">${I.warn}<div>${esc(g.why)}</div></div>`))
    + sec('依赖信源', `<div class="chips">${srcPills(e.depends_on)}</div>`)
    + sec('可能改动的文件', `<div class="chips">${arr(e.touch_files).map(f => `<button class="fp" data-act="copy-file" data-file="${esc(f)}" data-tip="${esc(f)}（点击复制路径）">${esc(f)}</button>`).join('')}</div><p class="fn-note">须带包前缀、且落在交底包白名单内；禁止写入申请包。</p>`)
    + `<div class="actions"><button class="btn" data-act="locate">${I.locate}在表中定位</button></div>`;
}

function drawerLedger(r) {
  return sec('口径台账', kv([
    ['口径', `<b>${esc(r.statement)}</b>`], ['时效性', stTag(r.status, r.status === '未收录')], ['备注', esc(r.note || '—')],
    ['出处', [r.instrument, r.section, r.effective_on ? '施行 ' + r.effective_on : ''].filter(Boolean).map(esc).join(' · ') || '—'],
    ['最近核验', r.verified_on ? `<span class="f-ok">${esc(r.verified_on)}</span>` : '<span class="f-warn">从未核验</span>']
  ]))
    + (r.issue ? sec('待核', `<div class="callout">${I.warn}<div>${esc(r.issue)}</div></div>`) : '')
    + sec('内嵌于', `<div class="chips">${filePills(r.embedded_in)}</div>`)
    + sec('关联信源', `<div class="chips">${srcPills(r.sources)}</div>`)
    + `<div class="actions"><button class="btn" data-act="locate">${I.locate}在台账中定位</button></div>`;
}

function drawerCheck(k) {
  return sec('本稿体检', kv([
    ['检查项', `<b>${esc(k.topic)}</b>`], ['结果', `<span class="res ${k.result}">${k.result === 'pass' ? I.check : k.result === 'info' ? I.info : I.warn}${RES_ZH[k.result] || esc(k.result)}</span>`],
    ['类型', k.kind === '脚本' ? '脚本项（确定性）' : '语义项（模型判断，须人审）'], ['发现', esc(k.finding)], ['位置', esc(k.where)]
  ]))
    + sec('依据信源', `<div class="chips">${srcPills(k.sources)}</div>`)
    + `<div class="actions"><button class="btn" data-act="copy-text" data-text="${esc(k.topic + '：' + k.finding + '（' + k.where + '）')}">${I.copy}复制体检结论</button><button class="btn" data-act="locate">${I.locate}在体检表定位</button></div>`;
}

function renderDrawer() {
  if (!S.sel) return;
  const { t, id } = S.sel;
  const d = get(t, id);
  if (!d) return;
  const title = { s: d.source_title, c: d.instrument, i: d.topic, a: d.topic, x: d.item, e: d.action, r: d.statement, k: d.topic }[t];
  const tags = { s: [trackTag(d.track), d.layer === 'A' ? tag('solid', 'A 层') : d.layer === 'B' ? tag('lay-b', 'B 层') : tag('out', '另议'), deltaTag(d.delta)], c: [stTag(calStatus(d))], i: [tag('out', '交底')], a: [tag('out', '申请')], x: [tag('out', d.affects)], e: [tag('out', d.affects), gateTag(gate(d))], r: [stTag(d.status, d.status === '未收录')], k: [`<span class="res ${d.result}">${RES_ZH[d.result] || esc(d.result)}</span>`] }[t];
  $('#dr-head').innerHTML = `<div class="dr-title"><div class="top">${idPill(t, id, true)}${tags.join('')}${demoTag(d)}</div><h2>${esc(title)}</h2></div><button class="btn icon" data-act="close" title="关闭（Esc）">${I.close}</button>`;
  $('#dr-body').innerHTML = { s: drawerSource, c: drawerCal, i: x => drawerImpact(x, 'i'), a: x => drawerImpact(x, 'a'), x: drawerReject, e: drawerCand, r: drawerLedger, k: drawerCheck }[t](d);
  markSelection();
}

/* ---------- 推演 ---------- */

function toggleWhatif() {
  S.whatif = !S.whatif;
  S.whatifDate = S.whatif ? TODAY : '';
  document.body.classList.toggle('whatif', S.whatif);
  renderAll();
  toast(S.whatif ? '推演模式：改日期，看那天哪些规则已生效' : '已退出推演');
}

/* ---------- 打印 ---------- */

function pTable(head, rows) {
  return `<table class="p-table"><thead><tr>${head.map(h => `<th>${esc(h)}</th>`).join('')}</tr></thead><tbody>${rows.map(r => `<tr>${r.map(c => `<td>${c}</td>`).join('')}</tr>`).join('')}</tbody></table>`;
}
const pDemo = d => (d.demo ? ' <span class="p-demo">[示意]</span>' : '');

function buildPrint() {
  const d = x => esc(x || '—');
  const P = [`<div class="p-head"><h1>政策简报 ${esc(M.id)}</h1><p>生成于 ${esc(M.generated_at)} · 时间窗 ${esc(M.time_window)} · 范围 ${esc(M.scope)} · ${esc(M.status)} · 上次简报：${esc(M.previous_id)}</p><p>${esc(M.disclaimer)}${M.demo ? ' 本页为演示，标 [示意] 的条目为虚构数据。' : ''}</p></div>`];
  P.push(`<div class="p-sec"><h2>需要关注</h2>${D.attention.map(a => `<p class="p-li">· ${esc(a.text)}（依据 ${esc(a.sources.join('、'))}）</p>`).join('') || '<p class="p-li">无</p>'}</div>`);
  P.push(`<div class="p-sec"><h2>施行日历</h2>${pTable(['编号', '文件', '署名', '挂网', '施行', '时效性', '当前硬性要求', '替代 / 适用范围', '信源'], D.calendar.map(c => [esc(c.id), esc(c.instrument) + pDemo(c), d(c.signed_on), d(c.published_on), d(c.effective_on), esc(calStatus(c)), c.effective_on && c.effective_on <= TODAY && c.status !== '已废止' ? '可' : '否（尚未施行）', esc([arr(c.supersedes).length ? '替代 ' + c.supersedes.join('、') : '', c.applies_to || ''].filter(Boolean).join('；')), esc(c.source_url)]))}</div>`);
  P.push(`<div class="p-sec long"><h2>观点 ↔ 信源</h2>${pTable(['编号', '轨道', '层', '观点摘要', '发布 / 施行', '增量', '信源标题', '信源 URL'], D.sources.map(s => [esc(s.id), esc(s.track), esc(s.layer), esc(s.claim) + pDemo(s), esc([s.published_on, s.effective_on ? '施行 ' + s.effective_on : ''].filter(Boolean).join(' / ')), esc(s.delta), esc(s.source_title), esc(s.source_url)]))}</div>`);
  P.push(`<div class="p-sec long"><h2>对交底写法的影响</h2>${pTable(['编号', '依赖', '主题', '对交底写法', '对本稿', '相关文件'], D.impacts.map(x => [esc(x.id), esc(arr(x.depends_on).join('、')), esc(x.topic), esc(x.writing_advice), esc(x.draft_fit || '无本稿'), esc(arr(x.map_files).join('、'))]))}</div>`);
  P.push(`<div class="p-sec long"><h2>对申请文件写法的影响（不改申请包）</h2>${pTable(['编号', '依赖', '主题', '对申请文件写法', '相关文件'], D.application_impacts.map(x => [esc(x.id), esc(arr(x.depends_on).join('、')), esc(x.topic), esc(x.writing_advice), esc(arr(x.map_files).join('、'))]))}</div>`);
  if (D.checks.length) P.push(`<div class="p-sec"><h2>本稿体检</h2>${pTable(['编号', '结果', '类型', '检查项', '发现', '位置', '依据'], D.checks.map(k => [esc(k.id), RES_ZH[k.result] || esc(k.result), k.kind, esc(k.topic), esc(k.finding), esc(k.where), esc(arr(k.sources).join('、'))]))}</div>`);
  P.push(`<div class="p-sec long"><h2>另议</h2>${pTable(['编号', '影响面', '项', '理由 / 要点', '关联'], D.rejects.map(x => [esc(x.id), esc(x.affects), esc(x.item), esc(x.reason), esc(arr(x.depends_on).join('、'))]))}</div>`);
  P.push(`<div class="p-sec long"><h2>技能进化旁路（附录，默认不执行）</h2>${pTable(['编号', '影响面', '依赖', '门禁', '建议动作', '可能改动的文件', '建议'], D.candidates.map(e => [esc(e.id) + pDemo(e), esc(e.affects), esc(arr(e.depends_on).join('、')), esc(gate(e).zh), esc(e.action), esc(arr(e.touch_files).join('、')), esc(e.recommendation)]))}</div>`);
  P.push(`<div class="p-sec long"><h2>口径台账</h2>${pTable(['编号', '口径', '时效性', '出处', '最近核验', '内嵌于'], D.ledger.map(r => [esc(r.id), esc(r.statement), esc(r.status), esc([r.instrument, r.section, r.effective_on ? '施行 ' + r.effective_on : ''].filter(Boolean).join(' · ')), r.verified_on || '从未核验', esc(arr(r.embedded_in).join('、') || '技能内无对应口径')]))}</div>`);
  const bad = (D.seed_health.items || []).filter(x => x.status !== 'ok');
  P.push(`<div class="p-sec"><h2>种子健康</h2>${pTable(['种子', '状态', '说明', '建议'], bad.length ? bad.map(x => [esc(x.title), esc(x.status), esc(x.note), esc(x.fix || '')]) : [['全部正常', '', '', '']])}</div>`);
  $('#print-root').innerHTML = P.join('');
}

/* ---------- 杂项 ---------- */

function toast(msg) {
  const t = $('#toast');
  t.textContent = msg;
  t.classList.add('show');
  clearTimeout(toast.timer);
  toast.timer = setTimeout(() => t.classList.remove('show'), 2000);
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
  if (!text) { toast('没有可复制的内容'); return; }
  if (navigator.clipboard && window.isSecureContext) navigator.clipboard.writeText(text).then(() => toast(ok), fallback);
  else fallback();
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
  tip.textContent = el.dataset.tip;
  tip.hidden = false;
  moveTip(ev);
}
function moveTip(ev) {
  const tip = $('#tip');
  if (tip.hidden) return;
  const w = tip.offsetWidth, hgt = tip.offsetHeight;
  let x = ev.clientX + 14, y = ev.clientY + 14;
  if (x + w > window.innerWidth - 8) x = ev.clientX - w - 14;
  if (y + hgt > window.innerHeight - 8) y = ev.clientY - hgt - 14;
  tip.style.left = Math.max(4, x) + 'px';
  tip.style.top = Math.max(4, y) + 'px';
}

function scrollToCard(id) {
  const el = document.getElementById(id);
  if (el) el.scrollIntoView({ block: 'start', behavior: 'smooth' });
}

function doAct(name, el) {
  if (name === 'close') closeDrawer();
  else if (name === 'reset') { clearFilters(); renderAll(); }
  else if (name === 'seeds') { S.view = 'overview'; renderAll(); requestAnimationFrame(() => scrollToCard('seed-card')); }
  else if (name === 'goto-checks') { S.view = 'impacts'; renderAll(); requestAnimationFrame(() => { const el = document.getElementById('checks-card'); if (el) el.scrollIntoView({ block: 'start', behavior: 'smooth' }); }); }
  else if (name === 'whatif') toggleWhatif();
  else if (name === 'whatif-off') toggleWhatif();
  else if (name === 'copy-file') copyText(el.dataset.file, '已复制路径');
  else if (name === 'copy-text') copyText(el.dataset.text, '已复制');
  else if (name === 'copy-url') copyText(el.dataset.url || (S.sel && get('s', S.sel.id) ? get('s', S.sel.id).source_url : ''), '已复制链接');
  else if (name === 'copy-cite' && S.sel) copyText(citationText(get('s', S.sel.id)), '已复制引用');
  else if (name === 'locate' && S.sel) {
    const { t, id } = S.sel;
    const home = HOME[t] || 'overview';
    if (S.view !== home) S.view = home;
    if (t === 's' && !srcPass(get('s', id))) clearFilters();
    renderTabs(); renderFilters(); renderView();
    const row = $(`#view [data-row="${t}|${id}"]`);
    if (row) { row.scrollIntoView({ block: 'center', behavior: 'smooth' }); row.classList.remove('flash'); void row.offsetWidth; row.classList.add('flash'); }
  }
}

/* ---------- 事件 ---------- */

function bind() {
  document.addEventListener('click', ev => {
    const t = ev.target;
    const tgl = t.closest('[data-tgl]');
    if (tgl) {
      const key = tgl.dataset.tgl;
      S.grp[key] = tgl.getAttribute('aria-expanded') !== 'true';
      renderView();
      return;
    }
    const act = t.closest('[data-act]');
    if (act) { ev.stopPropagation(); doAct(act.dataset.act, act); return; }
    const f = t.closest('[data-f]');
    if (f) {
      const set = S[f.dataset.f], v = f.dataset.v;
      if (set.has(v) && set.size === 1) set.delete(v); else if (set.has(v)) set.delete(v); else set.add(v);
      renderTabs(); renderFilters(); renderView();
      return;
    }
    const mx = t.closest('[data-mx]');
    if (mx) { S.track = new Set([mx.dataset.mx]); S.view = 'sources'; renderTabs(); renderFilters(); renderView(); window.scrollTo({ top: 0 }); return; }
    const v = t.closest('[data-view]');
    if (v) { setView(v.dataset.view); return; }
    const hit = t.closest('[data-open]');
    if (hit && !t.closest('a')) { const [t2, id] = hit.dataset.open.split('|'); open(t2, id); }
  });
  let timer = null;
  document.addEventListener('input', ev => {
    if (ev.target.id === 'q') {
      S.q = ev.target.value;
      clearTimeout(timer);
      timer = setTimeout(() => { renderTabs(); renderFilters(); renderView(); }, 120);
    } else if (ev.target.id === 'wf-date') {
      S.whatifDate = ev.target.value || TODAY;
      renderSummary(); renderTabs(); renderFilters(); renderWhatifBar(); renderView();
      if (S.sel) renderDrawer();
    }
  });
  document.addEventListener('mouseover', ev => { const el = ev.target.closest('[data-tip]'); if (el) showTip(el, ev); });
  document.addEventListener('mouseout', ev => { const el = ev.target.closest('[data-tip]'); if (!el || (ev.relatedTarget && el.contains(ev.relatedTarget))) return; $('#tip').hidden = true; });
  document.addEventListener('mousemove', moveTip);
  document.addEventListener('keydown', ev => {
    if (ev.key === 'Escape') {
      if (ev.target.id === 'q') { ev.target.value = ''; S.q = ''; renderTabs(); renderFilters(); renderView(); return; }
      if (S.sel) { closeDrawer(); return; }
      if (S.whatif) toggleWhatif();
      return;
    }
    if (ev.target.matches('input, textarea')) return;
    if (ev.key === '/') { ev.preventDefault(); $('#q').focus(); return; }
    const n = parseInt(ev.key, 10);
    if (n >= 1 && n <= VIEWS.length && !ev.ctrlKey && !ev.metaKey && !ev.altKey) { setView(VIEWS[n - 1].id); return; }
    if ((ev.key === 'w' || ev.key === 'W') && !ev.ctrlKey && !ev.metaKey && !ev.altKey) { toggleWhatif(); return; }
    if ((ev.key === 'Enter' || ev.key === ' ') && ev.target.matches('.tl-row')) { ev.preventDefault(); ev.target.dispatchEvent(new MouseEvent('click', { bubbles: true })); }
  });
  $('#btn-theme').addEventListener('click', cycleTheme);
  $('#btn-print').addEventListener('click', () => { buildPrint(); window.print(); });
  window.addEventListener('beforeprint', buildPrint);
}

/* ---------- 启动 ---------- */

themeIcon();
renderHead();
renderRepo();
renderAll();
bind();
$('#app').hidden = false;
})();
