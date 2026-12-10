(function () {
'use strict';

const D = JSON.parse(document.getElementById('divisional-data').textContent);
const DICT = D.dict || {};
const TABS = DICT.tabs || {};
const FILT = DICT.filters || {};
const SUM = DICT.summary || {};
const SUP_ZH = DICT.support || {};
const VER_ZH = DICT.verdict || {};
const GAP_ZH = DICT.gap_level || {};
const STEPS = DICT.steps || [];
const DISC_H = DICT.disc_headers || {};
const SUP_ORDER = ['recorded', 'implicit', 'pending', 'missing'];
const SUP_CLS = { recorded: 'rec', implicit: 'imp', pending: 'pend', missing: 'miss' };
const VER_CLS = { keep: 'val', write: 'rec', hold: 'pend', stop: 'miss', wait: 'pend' };

const $ = (s, el) => (el || document).querySelector(s);
const $$ = (s, el) => Array.from((el || document).querySelectorAll(s));
const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

const I = {
  sun: '<svg class="i" viewBox="0 0 24 24"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/></svg>',
  moon: '<svg class="i" viewBox="0 0 24 24"><path d="M20 14.5A8 8 0 0 1 9.5 4 8 8 0 1 0 20 14.5z"/></svg>',
  auto: '<svg class="i" viewBox="0 0 24 24"><circle cx="12" cy="12" r="8"/><path d="M12 4a8 8 0 0 1 0 16z" fill="currentColor"/></svg>',
  warn: '<svg class="i" viewBox="0 0 24 24"><path d="M12 3 2 20h20z"/><path d="M12 10v4M12 17h.01"/></svg>',
  info: '<svg class="i" viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/><path d="M12 11v5M12 8h.01"/></svg>',
  github: '<svg viewBox="0 0 16 16" aria-hidden="true"><path fill="currentColor" d="M8 0C3.58 0 0 3.58 0 8c0 3.54 2.29 6.53 5.47 7.59.4.07.55-.17.55-.38 0-.19-.01-.82-.01-1.49-2.01.37-2.53-.49-2.69-.94-.09-.23-.48-.94-.82-1.13-.28-.15-.68-.52-.01-.53.63-.01 1.08.58 1.23.82.72 1.21 1.87.87 2.33.66.07-.52.28-.87.51-1.07-1.78-.2-3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82A7.65 7.65 0 0 1 8 4.84c.68 0 1.36.09 2 .26 1.53-1.04 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.27.82 2.15 0 3.07-1.87 3.75-3.65 3.95.29.25.54.73.54 1.48 0 1.07-.01 1.93-.01 2.2 0 .21.15.46.55.38A8.01 8.01 0 0 0 16 8c0-4.42-3.58-8-8-8z"/></svg>',
  star: '<svg viewBox="0 0 16 16" aria-hidden="true"><path fill="currentColor" d="M8 .25a.75.75 0 0 1 .673.418l1.882 3.815 4.21.612a.75.75 0 0 1 .416 1.279l-3.046 2.97.719 4.192a.75.75 0 0 1-1.088.791L8 12.347l-3.766 1.98a.75.75 0 0 1-1.088-.79l.72-4.194L.818 6.374a.75.75 0 0 1 .416-1.28l4.21-.611L7.327.668A.75.75 0 0 1 8 .25z"/></svg>',
  fork: '<svg viewBox="0 0 16 16" aria-hidden="true"><path fill="currentColor" d="M5 5.372v.878c0 .414.336.75.75.75h4.5a.75.75 0 0 0 .75-.75v-.878a2.25 2.25 0 1 1 1.5 0v.878a2.25 2.25 0 0 1-2.25 2.25h-1.5v2.128a2.251 2.251 0 1 1-1.5 0V8.5h-1.5A2.25 2.25 0 0 1 3.5 6.25v-.878a2.25 2.25 0 1 1 1.5 0ZM5 3.25a.75.75 0 1 0-1.5 0 .75.75 0 0 0 1.5 0Zm6.5.75a.75.75 0 1 0 0-1.5.75.75 0 0 0 0 1.5Zm-3 8.75a.75.75 0 1 0-1.5 0 .75.75 0 0 0 1.5 0Z"/></svg>'
};

const store = {
  get(k, d) { try { const v = localStorage.getItem('dv:' + k); return v == null ? d : JSON.parse(v); } catch (e) { return d; } },
  set(k, v) { try { localStorage.setItem('dv:' + k, JSON.stringify(v)); } catch (e) {} }
};

const CASES = D.cases || [];
const S = {
  view: 'split',
  cases: new Set(CASES.map(c => c.id)),
  sup: new Set(SUP_ORDER),
  q: '',
  selFeat: '',
  selCase: ''
};

function hit(s) {
  const q = S.q.trim();
  if (!q) return esc(s);
  const src = String(s == null ? '' : s);
  const i = src.toLowerCase().indexOf(q.toLowerCase());
  if (i < 0) return esc(src);
  return esc(src.slice(0, i)) + '<b class="hit">' + esc(src.slice(i, i + q.length)) + '</b>' + esc(src.slice(i + q.length));
}
function rowHit(parts) {
  const q = S.q.trim().toLowerCase();
  if (!q) return true;
  return parts.some(p => String(p || '').toLowerCase().includes(q));
}
function caseById(id) { return CASES.find(c => c.id === id); }
function caseTg(id) {
  const c = caseById(id);
  if (!c) return '';
  return '<span class="tg ' + esc(c.cls) + '">' + esc(c.name) + '</span>';
}
function supTg(k) {
  return '<span class="tg ' + (SUP_CLS[k] || 'muted') + '">' + esc(SUP_ZH[k] || k) + '</span>';
}
function formatCount(n) {
  if (!Number.isFinite(n)) return '';
  if (n >= 1000) return (n / 1000).toFixed(1).replace(/\.0$/, '') + 'k';
  return String(n);
}

function renderRepo() {
  const repo = (D.meta && D.meta.repo) || {};
  const box = $('#gh');
  if (!repo.url) { box.hidden = true; return; }
  const stars = formatCount(repo.stars);
  const forks = formatCount(repo.forks);
  let html = '<a class="gh-btn" href="' + esc(repo.url) + '" target="_blank" rel="noopener noreferrer">' + I.github + '<span class="gh-t">GitHub</span></a>';
  if (stars) html += '<a class="gh-btn star" href="' + esc(repo.url) + '/stargazers" target="_blank" rel="noopener noreferrer">' + I.star + '<span>' + stars + '</span></a>';
  if (forks) html += '<a class="gh-btn" href="' + esc(repo.url) + '/fork" target="_blank" rel="noopener noreferrer">' + I.fork + '<span>' + forks + '</span></a>';
  box.innerHTML = html;
  box.hidden = false;
}

function renderHead() {
  const m = D.meta;
  $('#h-brand').textContent = DICT.brand || '';
  $('#h-brand-sub').textContent = DICT.brand_sub || '';
  $('#h-title').textContent = m.title || '';
  const bits = [];
  if (m.app_no) bits.push('<span>' + esc(m.app_no) + '</span>');
  if (m.filing_date) bits.push('<span>' + esc(m.filing_date) + '</span>');
  const stageZh = m.stage === 'filed' ? DICT.filed : m.stage === 'planning' ? DICT.planning : '';
  if (stageZh) bits.push('<span class="chip-scene">' + esc(stageZh) + '</span>');
  bits.push('<span>' + CASES.length + (DICT.case_n ? ' ' + esc(DICT.case_n) : '') + '</span>');
  $('#h-meta').innerHTML = bits.join('');
  $('#q').placeholder = DICT.search_placeholder || '';
  const search = $('#q').closest('label');
  if (search) search.title = DICT.search_placeholder || '';
  $('#notice').innerHTML = I.info + '<span>' + esc(m.disclaimer || '') + '</span><span class="grow"></span>';
}

function renderSummary() {
  const m = D.meta;
  const n = m.support_counts || {};
  const overlap = m.overlap || 0;
  const go = m.go;
  const goCls = go === 'stop' ? 'miss-card' : go === 'hold' ? 'warn-card' : 'ok-card';
  const goZh = go === 'stop'
    ? ((m.stop_names || []).join('、') + ' ' + (SUM.stop || ''))
    : (SUM[go] || go);
  const countsLine = SUP_ORDER.map(k => (SUP_ZH[k] || k) + ' ' + (n[k] || 0)).join(' · ');
  const family = m.family || {};
  $('#summary').innerHTML =
    '<div class="card"><div class="card-h">' + esc(SUM.family || '') + '</div>'
    + '<div class="stat">' + (family.mother || 0) + ' + ' + (family.child || 0) + '<small>' + esc(DICT.mother_child || '') + '</small></div></div>'
    + '<div class="card"><div class="card-h">' + esc(SUM.disclosure || '') + '</div>'
    + '<div class="stat">' + (m.disc_count || 0) + '<small>' + esc(SUM.items || '') + '</small></div>'
    + '<div class="sub">' + esc(countsLine) + '</div></div>'
    + '<div class="card ' + (overlap ? 'warn-card' : 'ok-card') + '"><div class="card-h">' + esc(SUM.boundary || '') + '</div>'
    + '<div class="stat">' + (overlap ? overlap + ' ' + esc(SUM.overlap || '') : esc(SUM.no_overlap || '')) + '</div></div>'
    + '<div class="card ' + goCls + '"><div class="card-h">' + esc(SUM.go || '') + '</div>'
    + '<div class="stat">' + esc(goZh) + '</div></div>';
}

function renderTabs() {
  const tabs = [
    { id: 'split', name: TABS.split, k: '1' },
    { id: 'disc', name: TABS.disc, k: '2' },
    { id: 'gaps', name: TABS.gaps, k: '3' }
  ].filter(t => t.name);
  $('#tabs').innerHTML = tabs.map(t =>
    '<button class="tab' + (S.view === t.id ? ' on' : '') + '" data-view="' + t.id + '" type="button">' + esc(t.name) + '<kbd>' + t.k + '</kbd></button>'
  ).join('');
}

function renderFilters() {
  if (S.view === 'gaps') { $('#filters').innerHTML = ''; return; }
  let html = '<div class="fgroup"><span class="lbl">' + esc(FILT.case || '') + '</span>';
  CASES.forEach(c => {
    html += '<button type="button" class="chip' + (S.cases.has(c.id) ? ' on' : ' off') + '" data-case="' + esc(c.id) + '">' + esc(c.name) + '</button>';
  });
  html += '</div>';
  if (S.view === 'disc') {
    html += '<div class="fgroup"><span class="lbl">' + esc(FILT.support || '') + '</span>';
    SUP_ORDER.forEach(k => {
      html += '<button type="button" class="chip' + (S.sup.has(k) ? ' on' : ' off') + '" data-sup="' + k + '">' + esc(SUP_ZH[k] || k) + '</button>';
    });
    html += '</div>';
  }
  $('#filters').innerHTML = html;
}

function overlapNames() {
  const feats = (D.feats || []).filter(f => f.overlap);
  return feats.map(f => f.name).join('、');
}

function cssColor(cls) {
  const el = document.createElement('span');
  el.className = 'tg ' + cls;
  el.style.position = 'absolute';
  el.style.left = '-999px';
  document.body.appendChild(el);
  const c = getComputedStyle(el).color;
  el.remove();
  return c;
}

function clip(s, n) {
  const t = String(s || '');
  return t.length > n ? t.slice(0, n - 1) + '\u2026' : t;
}

function ribbon(x0, y0, h0, x1, y1, h1) {
  const m = (x0 + x1) / 2;
  return 'M' + x0 + ',' + y0 + ' C' + m + ',' + y0 + ' ' + m + ',' + y1 + ' ' + x1 + ',' + y1
    + ' v' + h1 + ' C' + m + ',' + (y1 + h1) + ' ' + m + ',' + (y0 + h0) + ' ' + x0 + ',' + (y0 + h0) + ' Z';
}

function featOf(name) {
  return (D.feats || []).find(f => f.name === name);
}

function discFor(name) {
  return (D.disc || []).filter(r => r.feat === name);
}

function dimFeat(name) {
  const f = featOf(name);
  if (S.selFeat && S.selFeat !== name) return true;
  if (S.selCase && !(f && (f.owner || []).includes(S.selCase))) return true;
  if (S.q && !rowHit([name].concat((f && f.owner || []).map(id => (caseById(id) || {}).name)))) return true;
  return false;
}

function renderInspect() {
  const f = featOf(S.selFeat);
  const c = S.selCase ? caseById(S.selCase) : null;
  if (!f && !c) {
    return '<div class="muted">' + esc(DICT.inspect_hint || '') + '</div>';
  }
  if (f) {
    const rows = discFor(f.name);
    const src = rows.map(r => r.src || r.loc).filter(s => s && !/^[—–\-\s]+$/.test(s))[0] || '';
    const why = rows.map(r => r.why).filter(Boolean)[0] || '';
    return '<h2>' + hit(f.name) + '</h2>'
      + '<div class="pills">' + (f.owner || []).map(id => caseTg(id)).join('')
      + supTg(f.support)
      + (f.overlap ? '<span class="tg overlap">' + esc(DICT.overlap_chip || '') + '</span>' : '')
      + '</div>'
      + (src ? '<p class="prob">' + esc(DICT.src_lead || '') + hit(src) + '</p>' : '')
      + (why ? '<p class="prob">' + hit(why) + '</p>' : '')
      + (f.overlap ? '<p class="prob">' + esc(DICT.overlap_detail || '') + '</p>' : '')
      + (f.support === 'missing' ? '<p class="prob">' + esc(DICT.missing_detail || '') + '</p>' : '');
  }
  return '<h2>' + esc(c.name) + '</h2>'
    + '<div class="pills"><span class="tg ' + (VER_CLS[c.verdict] || 'muted') + '">' + esc(VER_ZH[c.verdict] || c.verdict) + '</span></div>'
    + '<p class="prob">' + hit(c.problem) + '</p>'
    + '<div class="pills" style="margin-top:8px">' + (c.combo || []).map(x => {
      const ov = (featOf(x) || {}).overlap;
      return '<span class="tg feat ' + (ov ? 'overlap' : 'val') + '" data-pick-feat="' + esc(x) + '">' + hit(x) + '</span>';
    }).join('') + '</div>';
}

function renderSplit() {
  const vis = CASES.filter(c => S.cases.has(c.id));
  document.documentElement.style.setProperty('--step-n', String(STEPS.length || 4));
  const feats = (D.feats || []).filter(f => (f.owner || []).some(o => S.cases.has(o)));
  const ov = overlapNames();
  const warn = ov
    ? '<div class="callout bad">' + I.warn + '<div><b>' + esc(DICT.overlap_warn_lead || '') + '</b> ' + hit(ov) + '</div></div>'
    : '';
  const shared = (D.shared || []).length
    ? '<div class="shared"><span>' + esc(DICT.shared_lead || '') + '</span>' + D.shared.map(x => '<span class="tg muted">' + hit(x) + '</span>').join('') + '</div>'
    : '';

  if (!vis.length) {
    $('#view').innerHTML = '<div class="stack"><p class="empty">' + esc(DICT.empty_cases || '') + '</p></div>';
    return;
  }

  const W = 980;
  const padX = 16;
  const themeW = 168;
  const featW = 206;
  const caseW = 248;
  const gapX = (W - padX * 2 - themeW - featW - caseW) / 2;
  const themeX = padX;
  const featX = padX + themeW + gapX;
  const caseX = featX + featW + gapX;
  const featH = 34;
  const themeH = 48;
  const caseH = 52;
  const rowGap = 8;
  const top = 14;
  const featNodes = feats.map((f, i) => ({
    f: f, x: featX, y: top + i * (featH + rowGap), w: featW, h: featH
  }));
  function pack(nodes, gap) {
    nodes.sort((a, b) => a.y - b.y);
    if (nodes[0] && nodes[0].y < top) nodes[0].y = top;
    for (let i = 1; i < nodes.length; i++) {
      const minY = nodes[i - 1].y + nodes[i - 1].h + gap;
      if (nodes[i].y < minY) nodes[i].y = minY;
    }
  }
  function ownedNames(id) {
    return featNodes.filter(n => (n.f.owner || []).includes(id)).map(n => n.f.name);
  }
  function midY(names, fallback, h) {
    const ys = featNodes.filter(n => names.indexOf(n.f.name) >= 0).map(n => n.y + n.h / 2);
    if (!ys.length) return fallback;
    return ys.reduce((a, b) => a + b, 0) / ys.length - h / 2;
  }
  function slots(y, h, n, thick) {
    const count = Math.max(n, 1);
    const t = Math.min(thick, Math.max(6, (h - 8) / count));
    const start = y + (h - t * count) / 2;
    return { t: t, ys: Array.from({ length: count }, (_, i) => start + i * t) };
  }
  const themeNodes = vis.map((c, i) => {
    const names = ownedNames(c.id);
    return {
      c: c,
      name: (c.combo && c.combo[0]) || c.name,
      x: themeX,
      y: midY(names.length ? names : (c.combo || []), top + i * (themeH + 12), themeH),
      w: themeW,
      h: themeH
    };
  });
  pack(themeNodes, 12);
  const caseNodes = vis.map((c, i) => {
    const names = ownedNames(c.id);
    return {
      c: c,
      x: caseX,
      y: midY(names.length ? names : (c.combo || []), top + i * (caseH + 12), caseH),
      w: caseW,
      h: caseH
    };
  });
  pack(caseNodes, 12);
  const H = Math.max.apply(null, featNodes.concat(themeNodes, caseNodes).map(n => n.y + n.h)) + 16;

  const ribs = [];
  themeNodes.forEach(tn => {
    const owned = featNodes.filter(n => (n.f.owner || []).includes(tn.c.id));
    const sl = slots(tn.y, tn.h, owned.length, 10);
    owned.forEach((fn, i) => {
      const clash = fn.f.overlap || fn.f.support === 'missing';
      const y1 = fn.y + (fn.h - sl.t) / 2;
      ribs.push({
        feat: fn.f.name,
        clash: clash,
        on: S.selFeat === fn.f.name || S.selCase === tn.c.id,
        d: ribbon(tn.x + tn.w, sl.ys[i], sl.t, fn.x, y1, sl.t),
        fill: clash ? 'var(--s-miss)' : cssColor(tn.c.cls)
      });
    });
  });
  featNodes.forEach(fn => {
    const clash = fn.f.overlap || fn.f.support === 'missing';
    (fn.f.owner || []).forEach(id => {
      if (!S.cases.has(id)) return;
      const cn = caseNodes.find(n => n.c.id === id);
      if (!cn) return;
      const inbound = featNodes.filter(n => (n.f.owner || []).includes(id));
      const sl = slots(cn.y, cn.h, inbound.length, 12);
      const idx = inbound.indexOf(fn);
      const y0 = fn.y + (fn.h - 10) / 2;
      ribs.push({
        feat: fn.f.name,
        clash: clash,
        on: S.selFeat === fn.f.name || S.selCase === id,
        d: ribbon(fn.x + fn.w, y0, 10, cn.x, sl.ys[Math.max(idx, 0)], sl.t),
        fill: clash ? 'var(--s-miss)' : cssColor(cn.c.cls)
      });
    });
  });

  const node = function (x, y, w, h, title, sub, cls, dim, pick) {
    return '<g class="node' + (dim ? ' dim' : '') + '"' + pick + '>'
      + '<rect x="' + x + '" y="' + y + '" width="' + w + '" height="' + h + '" fill="var(--panel-2)" stroke="' + (cls ? cssColor(cls) : 'var(--line-2)') + '"/>'
      + '<text x="' + (x + 12) + '" y="' + (y + 19) + '">' + esc(title) + '</text>'
      + (sub ? '<text class="sub" x="' + (x + 12) + '" y="' + (y + 36) + '">' + esc(sub) + '</text>' : '')
      + '</g>';
  };

  const cap = [DICT.pool_caption, DICT.fork_caption].filter(Boolean).join(' · ');
  const svg =
    '<svg class="sk" viewBox="0 0 ' + W + ' ' + H + '" role="img">'
    + ribs.map(r => '<path class="rib' + (r.clash ? ' clash' : '') + (r.on ? ' on' : '') + '" data-pick-feat="' + esc(r.feat) + '" d="' + r.d + '" fill="' + r.fill + '"></path>').join('')
    + themeNodes.map(tn => node(
      tn.x, tn.y, tn.w, tn.h,
      clip(tn.name, 12),
      featNodes.filter(n => (n.f.owner || []).indexOf(tn.c.id) >= 0).length + ' ' + (DICT.feat_n || ''),
      tn.c.cls,
      S.selCase ? S.selCase !== tn.c.id : dimFeat(tn.name),
      ' data-pick-case="' + esc(tn.c.id) + '"'
    )).join('')
    + featNodes.map(fn => node(
      fn.x, fn.y, fn.w, fn.h,
      clip(fn.f.name, 16), '',
      fn.f.overlap || fn.f.support === 'missing' ? 'overlap' : (caseById(fn.f.owner[0]) || {}).cls,
      dimFeat(fn.f.name),
      ' data-pick-feat="' + esc(fn.f.name) + '"'
    )).join('')
    + caseNodes.map(cn => {
      const dim = S.selFeat ? !(featOf(S.selFeat) || { owner: [] }).owner.includes(cn.c.id)
        : S.q && !rowHit([cn.c.name, cn.c.problem].concat(cn.c.combo || []));
      return node(
        cn.x, cn.y, cn.w, cn.h,
        clip(cn.c.name, 14),
        clip((VER_ZH[cn.c.verdict] || cn.c.verdict) + ' \u00b7 ' + (DICT.combo_count || '') + ' ' + (cn.c.combo || []).length, 18),
        cn.c.cls,
        dim,
        ' data-pick-case="' + esc(cn.c.id) + '"'
      );
    }).join('')
    + '</svg>';

  const legend = vis.map(c => '<span><i style="background:' + cssColor(c.cls) + '"></i>' + esc(c.name) + '</span>').join('')
    + '<span><i style="background:var(--s-miss)"></i>' + esc(DICT.overlap_chip || '') + '</span>';

  $('#view').innerHTML =
    '<div class="stack">'
    + '<div class="steps">' + STEPS.map((st, i) =>
      '<div class="step"><div class="n">' + (i + 1) + '</div><b>' + esc(st.title || '') + '</b><span>' + esc(st.body || '') + '</span></div>'
    ).join('') + '</div>'
    + '<div class="sec-h">' + esc(DICT.split_heading || '') + ' <small>' + esc(DICT.split_hint || '') + '</small></div>'
    + warn
    + '<div class="stage">'
    + '<div class="sk-box"><div class="sk-cap">' + esc(cap) + '</div><div class="sk-scroll">' + svg + '</div><div class="sk-leg">' + legend + '<span>' + esc(DICT.feat_legend || '') + '</span></div></div>'
    + '<aside class="side">' + renderInspect() + '</aside>'
    + '</div>'
    + shared
    + '</div>';
}

function renderDisc() {
  const nameOf = {};
  CASES.forEach(c => { nameOf[c.id] = c.name; });
  const rows = (D.disc || []).filter(r => (!r.case || S.cases.has(r.case)) && S.sup.has(r.support)).filter(r =>
    rowHit([nameOf[r.case], r.loc, r.feat, r.src, SUP_ZH[r.support], r.why])
  );
  const body = rows.map(r =>
    '<tr>'
    + '<td class="case">' + (r.case ? caseTg(r.case) : '') + '</td>'
    + '<td class="src">' + hit(r.loc) + '</td>'
    + '<td class="point">' + hit(r.feat) + '</td>'
    + '<td class="src">' + hit(r.src) + '</td>'
    + '<td class="enum">' + supTg(r.support) + '</td>'
    + '<td class="why">' + hit(r.why) + '</td>'
    + '</tr>'
  ).join('');
  $('#view').innerHTML =
    '<div class="stack">'
    + '<div class="callout">' + I.info + '<div>' + esc(DICT.disc_note || '') + '</div></div>'
    + '<div class="tbl-wrap"><table class="ct"><thead><tr>'
    + '<th class="case">' + esc(DISC_H.case || '') + '</th><th>' + esc(DISC_H.loc || '') + '</th><th>' + esc(DISC_H.feat || '') + '</th>'
    + '<th>' + esc(DISC_H.src || '') + '</th><th class="enum">' + esc(DISC_H.support || '') + '</th><th>' + esc(DISC_H.why || '') + '</th>'
    + '</tr></thead><tbody>' + (body || '<tr><td colspan="6" class="empty">' + esc(DICT.empty_disc || '') + '</td></tr>') + '</tbody></table></div>'
    + '</div>';
}

function renderGaps() {
  const q = S.q.trim().toLowerCase();
  const rows = (D.gaps || []).filter(g => !q || (g.title + g.text).toLowerCase().includes(q));
  if (!rows.length) {
    $('#view').innerHTML = '<div class="stack"><p class="empty">' + esc(DICT.empty_gaps || '') + '</p></div>';
    return;
  }
  $('#view').innerHTML = '<div class="stack"><div class="gap-list">' + rows.map(g => {
    const cls = g.level === 'missing' ? 'miss' : g.level === 'pending' ? 'pend' : 'muted';
    return '<div class="gap-row"><div><span class="tg ' + cls + '">' + esc(GAP_ZH[g.level] || g.level) + '</span></div>'
      + '<div class="t"><b>' + hit(g.title) + '</b><span>' + hit(g.text) + '</span></div></div>';
  }).join('') + '</div></div>';
}

function paint() {
  renderHead();
  renderSummary();
  renderTabs();
  renderFilters();
  if (S.view === 'split') renderSplit();
  else if (S.view === 'disc') renderDisc();
  else renderGaps();
}

function themeIcon() {
  const pref = store.get('theme', 'auto');
  $('#btn-theme').innerHTML = pref === 'dark' ? I.moon : pref === 'light' ? I.sun : I.auto;
  const zh = ((DICT.theme || {})[pref]) || pref;
  $('#btn-theme').title = (DICT.theme_title || '') + (zh ? '：' + zh : '');
}

function applyTheme() {
  const pref = store.get('theme', 'auto');
  const dark = pref === 'dark' || (pref === 'auto' && matchMedia('(prefers-color-scheme: dark)').matches);
  document.documentElement.dataset.theme = dark ? 'dark' : 'light';
  themeIcon();
}

document.addEventListener('click', e => {
  const tab = e.target.closest('[data-view]');
  if (tab) {
    S.view = tab.dataset.view;
    S.selFeat = '';
    S.selCase = '';
    paint();
    window.scrollTo(0, 0);
    return;
  }
  const pickF = e.target.closest('[data-pick-feat]');
  if (pickF) {
    const name = pickF.getAttribute('data-pick-feat');
    S.selFeat = S.selFeat === name ? '' : name;
    S.selCase = '';
    paint();
    return;
  }
  const pickC = e.target.closest('[data-pick-case]');
  if (pickC) {
    const id = pickC.getAttribute('data-pick-case');
    S.selCase = S.selCase === id ? '' : id;
    S.selFeat = '';
    paint();
    return;
  }
  const c = e.target.closest('[data-case]');
  if (c) {
    const id = c.dataset.case;
    if (S.cases.has(id) && S.cases.size > 1) S.cases.delete(id); else S.cases.add(id);
    paint(); return;
  }
  const s = e.target.closest('[data-sup]');
  if (s) {
    const k = s.dataset.sup;
    if (S.sup.has(k) && S.sup.size > 1) S.sup.delete(k); else S.sup.add(k);
    paint(); return;
  }
});
$('#btn-theme').addEventListener('click', () => {
  const cur = store.get('theme', 'auto');
  store.set('theme', cur === 'auto' ? 'light' : cur === 'light' ? 'dark' : 'auto');
  applyTheme();
});
$('#q').addEventListener('input', () => { S.q = $('#q').value; paint(); });
document.addEventListener('keydown', e => {
  if (e.key === '/' && document.activeElement !== $('#q')) { e.preventDefault(); $('#q').focus(); }
  if (e.target.tagName === 'INPUT' || e.target.tagName === 'TEXTAREA') return;
  if (e.key === '1') { S.view = 'split'; S.selFeat = ''; S.selCase = ''; paint(); window.scrollTo(0, 0); }
  if (e.key === '2') { S.view = 'disc'; S.selFeat = ''; S.selCase = ''; paint(); window.scrollTo(0, 0); }
  if (e.key === '3') { S.view = 'gaps'; S.selFeat = ''; S.selCase = ''; paint(); window.scrollTo(0, 0); }
});

renderRepo();
applyTheme();
paint();
$('#app').hidden = false;
})();
