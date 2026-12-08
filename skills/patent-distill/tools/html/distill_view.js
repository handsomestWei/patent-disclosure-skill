(function () {
'use strict';

const D = JSON.parse(document.getElementById('distill-data').textContent);
const $ = (s, el) => (el || document).querySelector(s);
const $$ = (s, el) => Array.from((el || document).querySelectorAll(s));
const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

const DEST = D.dict.dest;
const LABEL = D.dict.label || {};
const DEST_ORDER = ['independent', 'dependent', 'spec', 'gap'];
const DEST_CLS = { independent: 'ind', dependent: 'dep', spec: 'spec', gap: 'gap' };
const TAG_CLS = (function () {
  const out = {};
  const add = (map, clsFor) => {
    Object.entries(map || {}).forEach(([k, v]) => {
      const cls = typeof clsFor === 'function' ? clsFor(k) : clsFor;
      if (k) out[k] = cls;
      if (v) out[v] = cls;
    });
  };
  add(D.dict.role, k => k === 'disclosure' ? 'ok' : String(k).indexOf('publication') === 0 ? 'spec' : 'ind');
  add(D.dict.strength, k => ({ strong: 'ok', weak: 'draft', observe: 'spec', none: 'muted' }[k] || 'muted'));
  add(D.dict.dest, k => DEST_CLS[k] || 'muted');
  add(D.dict.status, k => k === 'confirmed' ? 'ok' : 'draft');
  add(D.dict.type, 'val');
  add(D.dict.ownership, 'muted');
  add(D.dict.enum, 'val');
  return out;
})();
const STYLE_ORDER = [
  ['scope', '适用范围'],
  ['habits', '章节习惯'],
  ['taboo', '忌语与节奏'],
  ['nofact', '不写入的事实']
];
const NOTE_ORDER = [
  ['materials', '材料'],
  ['points', '点清单'],
  ['timeline', '时间轴']
];

const I = {
  info: '<svg class="i" viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/><path d="M12 11v5M12 8h.01"/></svg>',
  sun: '<svg class="i" viewBox="0 0 24 24"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/></svg>',
  moon: '<svg class="i" viewBox="0 0 24 24"><path d="M20 14.5A8 8 0 0 1 9.5 4 8 8 0 1 0 20 14.5z"/></svg>',
  auto: '<svg class="i" viewBox="0 0 24 24"><circle cx="12" cy="12" r="8"/><path d="M12 4a8 8 0 0 1 0 16z" fill="currentColor"/></svg>',
  warn: '<svg class="i" viewBox="0 0 24 24"><path d="M12 3 2 20h20z"/><path d="M12 10v4M12 17h.01"/></svg>',
  github: '<svg viewBox="0 0 16 16" aria-hidden="true"><path fill="currentColor" d="M8 0C3.58 0 0 3.58 0 8c0 3.54 2.29 6.53 5.47 7.59.4.07.55-.17.55-.38 0-.19-.01-.82-.01-1.49-2.01.37-2.53-.49-2.69-.94-.09-.23-.48-.94-.82-1.13-.28-.15-.68-.52-.01-.53.63-.01 1.08.58 1.23.82.72 1.21 1.87.87 2.33.66.07-.52.28-.87.51-1.07-1.78-.2-3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82A7.65 7.65 0 0 1 8 4.84c.68 0 1.36.09 2 .26 1.53-1.04 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.27.82 2.15 0 3.07-1.87 3.75-3.65 3.95.29.25.54.73.54 1.48 0 1.07-.01 1.93-.01 2.2 0 .21.15.46.55.38A8.01 8.01 0 0 0 16 8c0-4.42-3.58-8-8-8z"/></svg>',
  star: '<svg viewBox="0 0 16 16" aria-hidden="true"><path fill="currentColor" d="M8 .25a.75.75 0 0 1 .673.418l1.882 3.815 4.21.612a.75.75 0 0 1 .416 1.279l-3.046 2.97.719 4.192a.75.75 0 0 1-1.088.791L8 12.347l-3.766 1.98a.75.75 0 0 1-1.088-.79l.72-4.194L.818 6.374a.75.75 0 0 1 .416-1.28l4.21-.611L7.327.668A.75.75 0 0 1 8 .25z"/></svg>',
  fork: '<svg viewBox="0 0 16 16" aria-hidden="true"><path fill="currentColor" d="M5 5.372v.878c0 .414.336.75.75.75h4.5a.75.75 0 0 0 .75-.75v-.878a2.25 2.25 0 1 1 1.5 0v.878a2.25 2.25 0 0 1-2.25 2.25h-1.5v2.128a2.251 2.251 0 1 1-1.5 0V8.5h-1.5A2.25 2.25 0 0 1 3.5 6.25v-.878a2.25 2.25 0 1 1 1.5 0ZM5 3.25a.75.75 0 1 0-1.5 0 .75.75 0 0 0 1.5 0Zm6.5.75a.75.75 0 1 0 0-1.5.75.75 0 0 0 0 1.5Zm-3 8.75a.75.75 0 1 0-1.5 0 .75.75 0 0 0 1.5 0Z"/></svg>'
};

const store = {
  get(k, d) { try { const v = localStorage.getItem('pd:' + k); return v == null ? d : JSON.parse(v); } catch (e) { return d; } },
  set(k, v) { try { localStorage.setItem('pd:' + k, JSON.stringify(v)); } catch (e) { /* file:// */ } }
};

function views() {
  const out = [{ id: 'overview', name: '总览' }];
  if (D.style) out.push({ id: 'style', name: '文风' });
  if (D.cases && D.cases.length) out.push({ id: 'strategy', name: '思路' });
  return out;
}

const S = {
  view: 'overview',
  case: (D.cases[0] && D.cases[0].case_id) || '',
  dest: new Set(DEST_ORDER),
  q: ''
};

function formatCount(n) {
  if (!Number.isFinite(n)) return '';
  if (n >= 1000) return (n / 1000).toFixed(1).replace(/\.0$/, '') + 'k';
  return String(n);
}

function zh(text) {
  const raw = String(text == null ? '' : text);
  if (!raw) return raw;
  const trimmed = raw.trim();
  if (LABEL[trimmed]) return LABEL[trimmed];
  return raw.split(/(`[^`]+`)/).map((part, i) => {
    if (i % 2 === 1) return part;
    return part.replace(/[A-Za-z][A-Za-z0-9_]*/g, (m, offset, src) => {
      const word = LABEL[m];
      if (!word) return m;
      const before = src[offset - 1] || '';
      const after = src.charAt(offset + m.length);
      if (before === '.' || before === '/' || before === '\\' || after === '.' || after === '/' || after === '\\') return m;
      return word;
    });
  }).join('');
}

function hit(text) {
  const raw = String(text == null ? '' : text);
  const q = S.q.trim();
  if (!q) return esc(raw);
  const lower = raw.toLowerCase();
  const needle = q.toLowerCase();
  let i = 0, out = '';
  while (i < raw.length) {
    const at = lower.indexOf(needle, i);
    if (at < 0) { out += esc(raw.slice(i)); break; }
    out += esc(raw.slice(i, at)) + '<b class="hit">' + esc(raw.slice(at, at + q.length)) + '</b>';
    i = at + q.length;
  }
  return out;
}

function tokens(list) {
  return (list || []).map(t => {
    if (t.t === 'b') return '<b>' + hit(t.v) + '</b>';
    if (t.t === 'code') return '<code class="mono">' + hit(t.v) + '</code>';
    if (t.t === 'a') return '<a href="' + esc(t.href) + '">' + hit(t.v) + '</a>';
    return hit(t.v);
  }).join('');
}

function inline(text) {
  const raw = zh(String(text == null ? '' : text));
  return hit(raw).replace(/\*\*([^*]+)\*\*/g, '<b>$1</b>').replace(/`([^`]+)`/g, '<code class="mono">$1</code>');
}

function blocksHtml(blocks) {
  return (blocks || []).map(b => {
    const u = b.unstable ? ' unstable' : '';
    if (b.type === 'p') return '<p class="' + u.trim() + '">' + inline(b.text) + '</p>';
    if (b.type === 'list') {
      return '<ul>' + (b.items || []).map(item => '<li class="' + ((item || '').indexOf('不稳定') >= 0 ? 'unstable' : '') + '">' + inline(item) + '</li>').join('') + '</ul>';
    }
    if (b.type === 'h') return '<div class="sec-h">' + hit(b.text) + '</div>';
    if (b.type === 'table') return tableHtml(b, false);
    return '';
  }).join('');
}

function destTags(dests) {
  return (dests || []).map(d => '<span class="tg ' + (DEST_CLS[d] || 'muted') + '">' + esc(DEST[d] || d) + '</span>').join('');
}

function chip(text, cls) {
  return '<span class="tg ' + (cls || 'muted') + '">' + hit(text) + '</span>';
}

function enumHeader(h) {
  const t = String(zh(h) || h).replace(/\s+/g, '');
  return /^(角色|强度|去向|状态|类型|专利类型)$/.test(t);
}

function enumChips(text) {
  const raw = zh(String(text == null ? '' : text)).trim();
  if (!raw || raw === '—') return '';
  if (TAG_CLS[raw]) return chip(raw, TAG_CLS[raw]);
  const bits = raw.split(/[、,，]/).map(s => s.trim()).filter(Boolean);
  if (bits.length > 1 && bits.every(b => TAG_CLS[b])) {
    return '<div class="pills">' + bits.map(b => chip(b, TAG_CLS[b])).join('') + '</div>';
  }
  return inline(text);
}

function tableHtml(table, filterDest) {
  if (!table || !(table.headers || []).length) return '<p class="sub">没有解析到对照表。请看原始「点与权要对照」小节。</p>';
  const heads = table.headers;
  const rows = table.rows || [];
  const dests = table.row_dests || rows.map(() => []);
  const hasDest = dests.some(ds => ds && ds.length);
  const enumCol = heads.map(enumHeader);
  const th = heads.map((h, j) => '<th class="' + (enumCol[j] ? 'enum' : '') + '">' + hit(zh(h)) + '</th>').join('')
    + (hasDest ? '<th class="enum">去向</th>' : '');
  const trs = rows.map((row, i) => {
    const ds = dests[i] || [];
    const show = !filterDest || !ds.length || ds.some(d => S.dest.has(d));
    const tds = row.map((c, j) => {
      const empty = !c || c === '—';
      const tagged = j > 0 && (enumCol[j] || TAG_CLS[zh(String(c || '')).trim()]);
      const body = j === 0 ? '<div class="point">' + inline(c) + '</div>' : (tagged || enumCol[j] ? enumChips(c) : inline(c));
      return '<td class="' + (empty ? 'empty' : '') + (enumCol[j] ? ' enum' : '') + '">' + body + '</td>';
    }).join('');
    return '<tr class="' + (show ? '' : 'dim') + '">' + tds + (hasDest ? '<td class="enum"><div class="pills">' + destTags(ds) + '</div></td>' : '') + '</tr>';
  }).join('');
  return '<div class="tbl-wrap"><table class="ct"><thead><tr>' + th + '</tr></thead><tbody>' + trs + '</tbody></table></div>';
}

function statusTg(status) {
  return '<span class="tg ' + (status === 'confirmed' ? 'ok' : 'draft') + '">' + esc(status === 'confirmed' ? '已确认' : '未确认') + '</span>';
}

function currentCase() {
  return D.cases.find(c => c.case_id === S.case) || D.cases[0] || null;
}

function renderHead() {
  const m = D.meta;
  $('#h-title').innerHTML = '<span class="mono">' + esc(m.batch_id) + '</span> 专利蒸馏';
  $('#h-meta').innerHTML = '<span class="chip-scene">' + esc(m.patent_type_zh || '—') + '</span>'
    + '<span>' + esc(m.generated) + '</span>'
    + (D.style ? '<span>文风 ' + esc(D.style.status_zh) + '</span>' : '')
    + (m.case_count ? '<span>' + m.case_count + ' 件思路</span>' : '');
  $('#notice').innerHTML = I.info + '<span>' + esc(m.disclaimer) + '</span><span class="grow"></span>'
    + (m.sample_over_hint ? '<b>样本 ' + m.sample_count + ' 份，超过参考上限 ' + m.style_sample_hint + '</b>' : '');
  renderRepo();
  themeIcon();
}

function renderRepo() {
  const repo = D.meta.repo || {};
  const box = $('#gh');
  if (!repo.url) { box.hidden = true; return; }
  const stars = formatCount(repo.stars);
  const forks = formatCount(repo.forks);
  const starTitle = stars ? '生成时 ' + repo.stars + ' stars，点击前往 Star' : 'Star 仓库';
  box.innerHTML = '<a class="gh-btn" href="' + esc(repo.url) + '" target="_blank" rel="noopener noreferrer" title="技能仓库">' + I.github + '<span class="gh-t">GitHub</span></a>'
    + '<a class="gh-btn star" href="' + esc(repo.url) + '/stargazers" target="_blank" rel="noopener noreferrer" title="' + esc(starTitle) + '">' + I.star + '<span>' + (stars || 'Star') + '</span></a>'
    + '<a class="gh-btn" href="' + esc(repo.url) + '/fork" target="_blank" rel="noopener noreferrer" title="Fork 仓库">' + I.fork + '<span>' + (forks || 'Fork') + '</span></a>';
  box.hidden = false;
}

function renderSummary() {
  const m = D.meta;
  const c0 = D.cases[0];
  const dest = D.cases.reduce((acc, c) => {
    DEST_ORDER.forEach(k => { acc[k] = (acc[k] || 0) + ((c.dest_counts || {})[k] || 0); });
    return acc;
  }, {});
  const draft = (D.style && D.style.status !== 'confirmed') || D.cases.some(c => c.status !== 'confirmed');
  $('#summary').innerHTML =
    '<div class="card"><div class="card-h">档案</div><div class="stat">' + esc(m.patent_type_zh || '—') + '<small>' + esc(m.batch_id) + '</small></div>'
    + '<div class="sub">' + (D.style ? '文风已合并' : '本文风未启用') + ' · ' + (m.case_count ? m.case_count + ' 件思路' : '本批无案件') + '</div></div>'
    + '<div class="card ' + (D.style ? '' : '') + '"><div class="card-h">文风' + (D.style ? '<span class="r">' + statusTg(D.style.status) + '</span>' : '') + '</div>'
    + (D.style ? '<div class="stat">' + D.style.sample_count + '<small>份申请样本</small></div><div class="sub">' + (D.style.industry ? (D.style.industry_confirmed ? '行业已确认：' : '建议行业：') + esc(D.style.industry) : '行业未确认') + '</div>'
      : '<div class="sub">本批没有申请文件合并文风。</div>') + '</div>'
    + '<div class="card"><div class="card-h">权要切法' + (c0 ? '<span class="r">' + statusTg(c0.status) + '</span>' : '') + '</div>'
    + '<div class="stat">' + (c0 ? esc(c0.strength_zh) : '—') + '<small>' + (c0 && c0.callable ? '可调用 playbook' : '观察档') + '</small></div>'
    + '<div class="sub">' + DEST_ORDER.map(k => (DEST[k] + ' ' + (dest[k] || 0))).join(' · ') + '</div></div>'
    + '<div class="card ' + (draft ? 'warn-card' : 'ok-card') + '"><div class="card-h">确认状态</div>'
    + '<div class="stat">' + (draft ? '草稿' : '已确认') + '</div>'
    + '<div class="sub">' + (draft ? '写作包只在你点名该档时读取；确认前不要把推测当成规则。' : '已确认，写作包可按 playbook 切法使用。') + '</div></div>';
}

function renderTabs() {
  const vs = views();
  if (!vs.some(v => v.id === S.view)) S.view = vs[0].id;
  $('#tabs').innerHTML = vs.map((v, i) =>
    '<button class="tab' + (S.view === v.id ? ' on' : '') + '" data-view="' + v.id + '" type="button">' + esc(v.name) + '<kbd>' + (i + 1) + '</kbd></button>'
  ).join('');
}

function renderFilters() {
  const box = $('#filters');
  if (S.view === 'strategy' && D.cases.length) {
    const c = currentCase();
    const cases = D.cases.length > 1
      ? '<div class="fgroup"><span class="lbl">案件</span>' + D.cases.map(x => '<button class="chip' + (x.case_id === S.case ? ' on' : '') + '" data-case="' + esc(x.case_id) + '" type="button">' + esc(x.case_id) + '</button>').join('') + '</div>'
      : '';
    const dests = '<div class="fgroup"><span class="lbl">去向</span>' + DEST_ORDER.map(k => {
      const on = S.dest.has(k);
      const n = (c && c.dest_counts[k]) || 0;
      return '<button class="chip' + (on ? ' on' : ' off') + '" data-dest="' + k + '" type="button">' + esc(DEST[k]) + ' ' + n + '</button>';
    }).join('') + '</div>';
    box.innerHTML = cases + dests;
  } else {
    box.innerHTML = '';
  }
}

function overviewHtml() {
  const cases = D.cases.length
    ? '<div class="card"><div class="card-h">案件</div><div class="case-list">' + D.cases.map(c =>
      '<button class="case-row" data-open-case="' + esc(c.case_id) + '" type="button"><div class="t"><b>' + hit(c.case_id) + '</b><span>' + esc(c.patent_type_zh) + ' · ' + esc(c.strength_zh) + ' · ' + (c.point_count || 0) + ' 个点</span></div>' + statusTg(c.status) + '</button>'
    ).join('') + '</div></div>'
    : '';
  const samples = D.style ? '<div class="card"><div class="card-h">文风样本</div><ul class="prose">' + D.style.samples.map(s => '<li>' + chip(s.role_zh || s.role, TAG_CLS[s.role_zh] || TAG_CLS[s.role] || 'muted') + ' ' + hit(s.name) + '</li>').join('') + '</ul></div>' : '';
  return '<div class="stack">' + (D.meta.sample_over_hint ? '<div class="callout">' + I.warn + '<div>申请样本 ' + D.meta.sample_count + ' 份，超过参考上限 ' + D.meta.style_sample_hint + '。份数一多，只在单篇出现的句式更容易被收成共同习惯。</div></div>' : '')
    + '<div class="split">' + samples + cases + '</div></div>';
}

function styleHtml() {
  const st = D.style;
  if (!st) return '<p class="sub">没有文风档案。</p>';
  const secs = STYLE_ORDER.map(([k, fallback]) => {
    const sec = (st.sections || {})[k] || {};
    return '<div class="card"><div class="sec-h">' + esc(sec.title || fallback) + (k === 'habits' ? '<small>只出现一次的习惯标成「不稳定」</small>' : '') + '</div><div class="prose">' + blocksHtml(sec.blocks) + '</div></div>';
  }).join('');
  const app = '<div class="card"><div class="sec-h">章节片段 · 申请文件</div><div class="prose">' + blocksHtml(st.application) + '</div></div>';
  return '<div class="stack">' + secs + app + '</div>';
}

function strategyHtml() {
  const c = currentCase();
  if (!c) return '<p class="sub">没有思路档案。</p>';
  const note = c.note || {};
  const top = NOTE_ORDER.map(([k, fallback]) => {
    const sec = note[k] || {};
    if (!(sec.blocks || []).length) return '';
    return '<div class="card"><div class="sec-h">' + esc(sec.title || fallback) + '</div><div class="prose">' + blocksHtml(sec.blocks) + '</div></div>';
  }).join('');
  const mx = '<div class="card"><div class="sec-h">点与权要对照<small>去向按列头识别：独权 / 从属 / 仅说明书 / 交底有申请无</small></div>' + tableHtml(c.matrix, true) + '</div>';
  const obs = note.observe || {};
  const spec = note.speculate || {};
  const split = '<div class="split">'
    + '<div class="card ok-card"><div class="sec-h">观察<small>能指回权项或章节，可进 playbook</small></div><div class="prose">' + blocksHtml(obs.blocks) + '</div></div>'
    + '<div class="card warn-card"><div class="sec-h">推测<small>动机、「为什么不申请」——不进入 playbook</small></div><div class="prose">' + blocksHtml(spec.blocks) + '</div></div>'
    + '</div>';
  let pb = '';
  if (c.playbook) {
    const p = c.playbook;
    const col = (title, rows) => '<div class="card"><div class="sec-h">' + title + '</div><dl class="kv">' + (rows || []).map(r => '<dt>' + esc(r.k) + '</dt><dd>' + enumChips(r.v) + '</dd>').join('') + '</dl></div>';
    pb = '<div class="card"><div class="sec-h">切法 playbook<small>写作包读取的规则，不含样本事实</small></div>'
      + '<div class="callout" style="margin-bottom:10px">' + I.warn + '<div>禁止抄入：' + (p.must_not_copy || []).map(esc).join('；') + '</div></div>'
      + '<div class="grid3">' + col('交底', p.disclosure) + col('权要', p.claims) + col('说明书', p.spec) + '</div>'
      + '<div class="apply" style="margin-top:12px">' + (p.apply || []).map(r => '<div class="row"><b>' + esc(r.k) + '</b>' + hit(r.v) + '</div>').join('') + '</div></div>';
  } else {
    pb = '<div class="callout">' + I.info + '<div>观察档不写 playbook.yaml。写作包只在点名该档时读观察节，作参考不作规则。</div></div>';
  }
  return '<div class="stack">' + top + mx + split + pb + '</div>';
}

function renderView() {
  const root = $('#view');
  if (S.view === 'style') root.innerHTML = styleHtml();
  else if (S.view === 'strategy') root.innerHTML = strategyHtml();
  else root.innerHTML = overviewHtml();
}

function buildPrint() {
  const m = D.meta;
  const bits = ['<div class="p-head"><h1>专利蒸馏 · ' + esc(m.batch_id) + '</h1><p>生成于 ' + esc(m.generated) + ' · ' + esc(m.disclaimer) + '</p></div>'];
  if (D.style) {
    bits.push('<div class="p-sec"><h2>文风</h2>');
    STYLE_ORDER.forEach(([k, fb]) => {
      const sec = (D.style.sections || {})[k] || {};
      bits.push('<h3>' + esc(sec.title || fb) + '</h3>' + blocksHtml(sec.blocks));
    });
    bits.push('</div>');
  }
  D.cases.forEach(c => {
    bits.push('<div class="p-sec"><h2>思路 · ' + esc(c.case_id) + '</h2>');
    const t = c.matrix;
    if (t && t.headers) {
      bits.push('<table class="p-table"><thead><tr>' + t.headers.map(h => '<th>' + esc(h) + '</th>').join('') + '</tr></thead><tbody>'
        + (t.rows || []).map(row => '<tr>' + row.map(cell => '<td>' + esc(cell) + '</td>').join('') + '</tr>').join('')
        + '</tbody></table>');
    }
    bits.push(blocksHtml(((c.note || {}).observe || {}).blocks));
    bits.push('</div>');
  });
  $('#print-root').innerHTML = bits.join('');
}

function toast(msg) {
  const t = $('#toast');
  t.textContent = msg;
  t.classList.add('show');
  clearTimeout(toast.timer);
  toast.timer = setTimeout(() => t.classList.remove('show'), 1600);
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

function setView(id) {
  S.view = id;
  store.set('view', id);
  renderTabs();
  renderFilters();
  renderView();
}

function renderAll() {
  renderHead();
  renderSummary();
  renderTabs();
  renderFilters();
  renderView();
  buildPrint();
}

function bind() {
  document.addEventListener('click', ev => {
    const v = ev.target.closest('[data-view]');
    if (v) { setView(v.dataset.view); return; }
    const cs = ev.target.closest('[data-case]');
    if (cs) { S.case = cs.dataset.case; store.set('case', S.case); renderFilters(); renderView(); return; }
    const open = ev.target.closest('[data-open-case]');
    if (open) { S.case = open.dataset.openCase; store.set('case', S.case); setView('strategy'); return; }
    const d = ev.target.closest('[data-dest]');
    if (d) {
      const k = d.dataset.dest;
      if (S.dest.has(k) && S.dest.size > 1) S.dest.delete(k); else S.dest.add(k);
      renderFilters();
      renderView();
    }
  });
  $('#q').addEventListener('input', ev => { S.q = ev.target.value; renderView(); });
  $('#btn-theme').addEventListener('click', cycleTheme);
  $('#btn-print').addEventListener('click', () => { buildPrint(); window.print(); });
  document.addEventListener('keydown', ev => {
    if (ev.key === '/' && ev.target.tagName !== 'INPUT' && ev.target.tagName !== 'TEXTAREA') {
      ev.preventDefault();
      $('#q').focus();
    }
    if (ev.target.tagName === 'INPUT' || ev.target.tagName === 'TEXTAREA') return;
    const vs = views();
    const n = Number(ev.key);
    if (n >= 1 && n <= vs.length) setView(vs[n - 1].id);
  });
}

const savedView = store.get('view', 'overview');
if (views().some(v => v.id === savedView)) S.view = savedView;
const savedCase = store.get('case', S.case);
if (D.cases.some(c => c.case_id === savedCase)) S.case = savedCase;

bind();
renderAll();
$('#app').hidden = false;
})();
