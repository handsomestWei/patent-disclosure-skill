(function () {
'use strict';

const D = JSON.parse(document.getElementById('chart-data').textContent);
const $ = (s, el) => (el || document).querySelector(s);
const $$ = (s, el) => Array.from((el || document).querySelectorAll(s));
const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const pad4 = n => String(n).padStart(4, '0');

const SK = { '强': 'strong', '中': 'mid', '弱': 'weak', '无': 'none', '待核': 'unknown' };
const SL = { '强': '很强', '中': '中等', '弱': '偏弱', '无': '无对应', '待核': '待核' };
const ORDER = Object.keys(SK);
const SMEAN = {
  '强': '原文几乎覆盖该限定，且有出处',
  '中': '手段对应，但术语或限定不完全对齐',
  '弱': '仅可能同义或片段相关',
  '无': '仅限核过未见（限所核范围）或明确不同',
  '待核': '材料未取得、未核、定位或引文存疑；不计覆盖，不代表未披露'
};
const SCENES = {
  patentability: { right: '对比文件', unit: '篇', link: '公布页', sourceTab: '被引段落', sourceEmpty: '该文献没有可用的说明书段落。', rule: '缺格待核，不代表未披露。同一份文献对该权每一个特征均为很强或中等，才记「全部对应」；组合须另核，不是新颖性或创造性结论。' },
  invalidity: { right: '对比文件', unit: '篇', link: '公布页', sourceTab: '被引段落', sourceEmpty: '该文献没有可用的说明书段落。', tab: { id: 'path', name: '路径备忘' }, rule: '缺格待核，不代表未披露。同一份文献对该权每一个特征均为很强或中等，才记「单篇路径」；组合须另核。' },
  sep: { right: '标准', unit: '份', link: '标准原文', sourceTab: '被引条款', sourceEmpty: '该标准没有写入可核对的条款摘录。', rule: '缺格待核，不能据此判断标准必要性。全部特征均为很强或中等，才记「全部对应」，仍须人核。' },
  fto: { right: '产品', unit: '件', link: '产品页', sourceTab: '产品摘录', sourceEmpty: '该产品没有写入可核对的摘录。', tab: { id: 'risk', name: '风险清单' }, rule: '待核、缺格或仅在所核材料中未见，均不能据此排除候选。全部特征均为很强或中等，才标「全部对应 · 须人审」。单格很强不是高风险结论。' },
  infringement: { right: '产品', unit: '件', link: '产品页', sourceTab: '产品摘录', sourceEmpty: '该产品没有写入可核对的摘录。', tab: { id: 'gaps', name: '证据缺口' }, rule: '缺格、偏弱或无对应均须补核，不是不侵权。该权全部特征均为很强，才标「证据齐 · 须人审」。' },
  oa: { right: '对比文件', unit: '篇', link: '公布页', sourceTab: '被引段落', sourceEmpty: '该文献没有可用的说明书段落。', tab: { id: 'oa', name: '驳回映射' }, rule: '驳回点 × 权要特征 × 对比文件。缺格与未核优先补证，不作未披露判断。不写入意见陈述正文。' }
};
const scene = D.meta.scene;
const SC = SCENES[scene] || SCENES.patentability;
const RL = { '高': 'high', '中': 'mid', '低': 'low' };
const VIEWS = [
  { id: 'chart', name: '对照表' },
  { id: 'matrix', name: '总览' },
  { id: 'claims', name: '权项读法' }
].concat(SC.tab ? [SC.tab] : []).concat([{ id: 'legend', name: '图例与说明' }]);
const VIEW_IDS = VIEWS.map(v => v.id);
function linkLabel(d) {
  return { patent: '公布页', product: '产品页', standard: '标准原文' }[d && d.kind] || SC.link;
}

const I = {
  caret: '<svg class="i" viewBox="0 0 24 24"><path d="m6 9 6 6 6-6"/></svg>',
  up: '<svg class="i" viewBox="0 0 24 24"><path d="m6 15 6-6 6 6"/></svg>',
  ext: '<svg class="i" viewBox="0 0 24 24"><path d="M14 4h6v6"/><path d="M20 4 10 14"/><path d="M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5"/></svg>',
  close: '<svg class="i" viewBox="0 0 24 24"><path d="M6 6l12 12M18 6 6 18"/></svg>',
  doc: '<svg class="i" viewBox="0 0 24 24"><path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5"/><path d="M9 13h6M9 17h6"/></svg>',
  copy: '<svg class="i" viewBox="0 0 24 24"><rect x="9" y="9" width="11" height="11" rx="2"/><path d="M5 15V5a2 2 0 0 1 2-2h10"/></svg>',
  info: '<svg class="i" viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/><path d="M12 11v5M12 8h.01"/></svg>',
  warn: '<svg class="i" viewBox="0 0 24 24"><path d="M12 3 2 20h20z"/><path d="M12 10v4M12 17h.01"/></svg>',
  search: '<svg class="i" viewBox="0 0 24 24"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg>',
  sun: '<svg class="i" viewBox="0 0 24 24"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/></svg>',
  moon: '<svg class="i" viewBox="0 0 24 24"><path d="M20 14.5A8 8 0 0 1 9.5 4 8 8 0 1 0 20 14.5z"/></svg>',
  auto: '<svg class="i" viewBox="0 0 24 24"><circle cx="12" cy="12" r="8"/><path d="M12 4a8 8 0 0 1 0 16z" fill="currentColor"/></svg>',
  github: '<svg viewBox="0 0 16 16" aria-hidden="true"><path fill="currentColor" d="M8 0C3.58 0 0 3.58 0 8c0 3.54 2.29 6.53 5.47 7.59.4.07.55-.17.55-.38 0-.19-.01-.82-.01-1.49-2.01.37-2.53-.49-2.69-.94-.09-.23-.48-.94-.82-1.13-.28-.15-.68-.52-.01-.53.63-.01 1.08.58 1.23.82.72 1.21 1.87.87 2.33.66.07-.52.28-.87.51-1.07-1.78-.2-3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82A7.65 7.65 0 0 1 8 4.84c.68 0 1.36.09 2 .26 1.53-1.04 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.27.82 2.15 0 3.07-1.87 3.75-3.65 3.95.29.25.54.73.54 1.48 0 1.07-.01 1.93-.01 2.2 0 .21.15.46.55.38A8.01 8.01 0 0 0 16 8c0-4.42-3.58-8-8-8z"/></svg>',
  star: '<svg viewBox="0 0 16 16" aria-hidden="true"><path fill="currentColor" d="M8 .25a.75.75 0 0 1 .673.418l1.882 3.815 4.21.612a.75.75 0 0 1 .416 1.279l-3.046 2.97.719 4.192a.75.75 0 0 1-1.088.791L8 12.347l-3.766 1.98a.75.75 0 0 1-1.088-.79l.72-4.194L.818 6.374a.75.75 0 0 1 .416-1.28l4.21-.611L7.327.668A.75.75 0 0 1 8 .25z"/></svg>'
};

function formatCount(n) {
  if (!Number.isFinite(n)) return '';
  if (n >= 1000) return (n / 1000).toFixed(1).replace(/\.0$/, '') + 'k';
  return String(n);
}

const store = {
  get(k, d) { try { const v = localStorage.getItem('pc:' + k); return v == null ? d : JSON.parse(v); } catch (e) { return d; } },
  set(k, v) { try { localStorage.setItem('pc:' + k, JSON.stringify(v)); } catch (e) { /* 部分浏览器在 file:// 下禁用存储 */ } }
};

const docs = D.docs;
const docById = Object.fromEntries(docs.map(d => [d.id, d]));
const feats = D.features;
const featById = Object.fromEntries(feats.map(f => [f.id, f]));
const shortId = id => featById[id].qualified_id ? `C${featById[id].claim}:${featById[id].feature_id}` : id;
const featureLabel = id => `<span class="mono" title="${esc(id)}">${esc(shortId(id))}</span>`;
const claims = D.claims;
const claimByNo = Object.fromEntries(claims.map(c => [c.no, c]));
const allFids = feats.map(f => f.id);
const cell = (f, d) => D.cells[f + '|' + d] || null;
const score = c => c && ORDER.includes(c.s) ? c.s : '待核';
const sOf = (f, d) => score(cell(f, d));
const statusOf = c => c && c.verification || '未核';
const cellLabel = c => score(c) === '无' ? statusOf(c) : SL[score(c)];
const isCovered = s => s === '强' || s === '中';

const S = {
  view: store.get('view', 'chart'),
  str: new Set(ORDER),
  pending: false,
  hide: new Set(),
  q: '',
  concept: null,
  pinned: false,
  ana: store.get('ana', true),
  collapsed: new Set(),
  sel: null,
  dtab: 'detail',
  src: null,
  srcQ: '',
  srcFocus: [],
  srcJump: '',
  ctxAll: false,
  ctxOpen: new Set()
};

/* ---------- 规则 ---------- */

function pendingReason(c) {
  if (!c) return '缺格，尚未核对';
  return c.review_reason || (c.s === '待核' ? statusOf(c) : '');
}

function readClaim(tokens) {
  const total = tokens.length;
  const cov = tokens.filter(isCovered).length;
  const miss = total - cov;
  const unknown = tokens.filter(t => !t || t === '待核').length;
  if (!total || unknown) {
    const tag = scene === 'fto' ? '待核 · 保留候选' : (total ? `待核 ${unknown} 格` : '待核');
    return { tag, tone: 'review', cov, total };
  }
  if (scene === 'fto') {
    if (tokens.includes('无')) return { tag: '部分无对应 · 须人审', tone: 'review', cov, total };
    if (miss === 0) return { tag: '全部对应 · 须人审', tone: 'review', cov, total };
    return { tag: '有偏弱 · 须人审', tone: 'review', cov, total };
  }
  if (scene === 'infringement') {
    if (tokens.every(t => t === '强')) return { tag: '证据齐 · 须人审', tone: 'review', cov, total };
    return { tag: '待补 ' + tokens.filter(t => t !== '强').length + ' 格', tone: 'gap', cov, total };
  }
  if (miss === 0) return { tag: scene === 'invalidity' ? '单篇路径' : '全部对应', tone: 'full', cov, total };
  return { tag: '缺 ' + miss + ' 格', tone: 'gap', cov, total };
}

function counts(fids, did) {
  const c = Object.fromEntries(ORDER.map(s => [s, 0]));
  fids.forEach(f => { c[sOf(f, did)]++; });
  return c;
}

function pendingTotal() {
  let n = 0;
  allFids.forEach(f => docs.forEach(d => { if (pendingReason(cell(f, d.id))) n++; }));
  return n;
}

/* ---------- 着色 ---------- */

function paint(text, side, opt) {
  text = text || '';
  if (!text) return '';
  opt = opt || {};
  const q = opt.q === undefined ? S.q : opt.q;
  const n = text.length;
  const C = new Array(n).fill(null);
  const V = new Uint8Array(n);
  const H = new Uint8Array(n);
  if (side && opt.concepts !== false) {
    const needles = [];
    D.concepts.forEach(c => {
      const w = side === 'claim' ? c.claim : c.evidence;
      if (w && w.length >= 2) needles.push([c.id, w]);
    });
    needles.sort((a, b) => b[1].length - a[1].length);
    needles.forEach(([id, w]) => {
      let i = 0;
      while ((i = text.indexOf(w, i)) >= 0) {
        let free = true;
        for (let k = i; k < i + w.length; k++) if (C[k]) { free = false; break; }
        if (free) for (let k = i; k < i + w.length; k++) C[k] = id;
        i += w.length;
      }
    });
  }
  (opt.cov || []).forEach(w => {
    if (!w || w.length < 2) return;
    let i = 0;
    while ((i = text.indexOf(w, i)) >= 0) { for (let k = i; k < i + w.length; k++) V[k] = 1; i += w.length; }
  });
  if (q) {
    const lt = text.toLowerCase();
    const lq = q.toLowerCase();
    let i = 0;
    while ((i = lt.indexOf(lq, i)) >= 0) { for (let k = i; k < i + lq.length; k++) H[k] = 1; i += lq.length; }
  }
  let out = '';
  let i = 0;
  while (i < n) {
    let j = i + 1;
    while (j < n && C[j] === C[i] && V[j] === V[i] && H[j] === H[i]) j++;
    let s = esc(text.slice(i, j));
    if (H[i]) s = '<b class="hit">' + s + '</b>';
    if (V[i]) s = '<span class="cov">' + s + '</span>';
    if (C[i]) s = '<mark class="c" data-c="' + C[i] + '">' + s + '</mark>';
    out += s;
    i = j;
  }
  return out;
}
const hl = (t, q) => paint(t, null, { concepts: false, q });

function setFocus(id) {
  $('#focus-css').textContent = id
    ? `mark.c:not([data-c="${id}"]){background:transparent!important;border-bottom-color:transparent!important}mark.c[data-c="${id}"]{outline:2px solid var(--c-fg);outline-offset:0}`
    : '';
}

/* ---------- 筛选 ---------- */

const visDocs = () => docs.filter(d => !S.hide.has(d.id));

function cellPass(fid, did) {
  const c = cell(fid, did);
  if (!S.str.has(score(c))) return false;
  if (S.pending && !pendingReason(c)) return false;
  return true;
}

function rowPass(fid) {
  const vd = visDocs();
  if (!vd.length || !vd.some(d => cellPass(fid, d.id))) return false;
  const f = featById[fid];
  if (S.q) {
    const q = S.q.toLowerCase();
    const hit = f.text.toLowerCase().includes(q) || [fid, shortId(fid), f.feature_id].some(id => id.toLowerCase() === q) || vd.some(d => {
      const c = cell(fid, d.id);
      return c && (c.quote + ' ' + c.ana.map(a => a.v).join(' ') + ' ' + c.cite).toLowerCase().includes(q);
    });
    if (!hit) return false;
  }
  if (S.concept && S.pinned) {
    const c = D.concepts.find(x => x.id === S.concept);
    const hit = (c.claim && f.text.includes(c.claim)) || vd.some(d => {
      const ce = cell(fid, d.id);
      return ce && c.evidence && ce.quote.includes(c.evidence);
    });
    if (!hit) return false;
  }
  return true;
}

const filtersActive = () => S.str.size < ORDER.length || S.pending || S.hide.size || S.q || (S.concept && S.pinned);

/* ---------- 片段 ---------- */

function bar(c) {
  return '<div class="sbar">' + ORDER.map(s => c[s] ? `<i class="${SK[s]}" style="flex:${c[s]}" title="${SL[s]} ${c[s]}"></i>` : '').join('') + '</div>';
}
function countsHtml(c) {
  return '<div class="counts">' + ORDER.map(s => `<span><i class="dot ${SK[s]}"></i>${SL[s]} ${c[s]}</span>`).join('') + '</div>';
}
function sq(fid, did, big) {
  const s = sOf(fid, did);
  return `<button class="sq ${SK[s]}${big ? ' lg' : ''}" data-f="${fid}" data-d="${did}" title="${fid} × ${did} · ${SL[s]}" tabindex="-1"></button>`;
}
const sqStatic = (fid, did) => `<i class="sq ${SK[sOf(fid, did)]}"></i>`;
const claimType = cl => cl.ind ? '<span class="ctype ind">独立</span>' : `<span class="ctype">引用权 ${cl.parent}</span>`;
function emptyHtml(title, sub) {
  return `<div class="empty"><b>${esc(title)}</b>${esc(sub)}${filtersActive() ? '<div><button class="btn sm" data-act="reset">清除筛选</button></div>' : ''}</div>`;
}
function docTitle(d) {
  const title = String(d && d.title || '').trim();
  const pub = String(d && d.pub || '').trim();
  return title && title !== pub ? title : '';
}
function docTh(d, print) {
  const title = docTitle(d);
  const act = print ? '' : `<span class="act"><button class="mini" data-src-open="${d.id}" title="查看${SC.sourceTab}">${I.doc}${SC.sourceTab.replace(/^被引/, '')}</button></span>`;
  return `<th><div class="dth"><span class="did">${d.id}</span><span class="mono">${esc(d.pub)}</span>${title ? `<span class="t" title="${esc(title)}">${esc(title)}</span>` : ''}${act}</div><div class="dth-bar">${bar(counts(allFids, d.id))}</div></th>`;
}

/* ---------- 顶部 ---------- */

function renderHead() {
  const m = D.meta;
  $('#h-title').innerHTML = `<span class="mono">${esc(m.left.pub)}</span>${esc(m.left.title)}`;
  $('#h-meta').innerHTML = [
    `<span class="scene-chip">${esc(m.scene_zh)}</span>`,
    `<span>${SC.right} ${docs.length} ${SC.unit}</span>`,
    `<span>权利要求 ${claims.length} 项 · 特征 ${feats.length} 个</span>`,
    `<span>会话 <span class="mono">${esc(m.session)}</span></span>`,
    `<span>生成于 ${esc(m.generated)}</span>`
  ].join('');
  $('#notice').innerHTML = `${I.info}<span><b>底稿，不构成法律意见。</b>${esc(m.disclaimer.replace(/^本对照表是特征—证据底稿，不构成法律意见，?/, ''))}</span><span class="grow"></span><span class="hint">点格子看详情 · <kbd>/</kbd> 搜索 · <kbd>?</kbd> 快捷键</span>`;
  document.title = `对照表 · ${m.scene_zh} · ${m.left.pub}`;
  renderRepo();
}

function renderRepo() {
  const repo = D.meta.repo;
  const box = $('#gh');
  if (!repo || !repo.url) return;
  const stars = formatCount(repo.stars);
  const starTitle = stars ? `生成时 ${repo.stars} stars，点击前往 Star` : 'Star 仓库';
  box.innerHTML = `<a class="gh-btn" href="${esc(repo.url)}" target="_blank" rel="noopener noreferrer" title="技能仓库">${I.github}<span class="gh-t">GitHub</span></a>`
    + `<a class="gh-btn star" href="${esc(repo.url)}/stargazers" target="_blank" rel="noopener noreferrer" title="${esc(starTitle)}">${I.star}<span>${stars || 'Star'}</span></a>`;
  box.hidden = false;
}

function noteSentences() {
  return (D.meta.notes || '').split('。').map(s => s.trim()).filter(Boolean);
}

function renderSummary() {
  if (!docs.length) {
    $('#summary').innerHTML = emptyHtml('缺少对照对象，待核', '请补充材料后逐格核对。');
    return;
  }
  let h = docs.map(d => {
    const c = counts(allFids, d.id);
    const reads = claims.filter(cl => cl.ind).map(cl => {
      const r = readClaim(cl.chain_fids.map(f => sOf(f, d.id)));
      return `<span>权 ${cl.no}</span><span class="tag ${r.tone}">${r.tag}</span><span>${r.cov}/${r.total} 项为很强或中等</span>`;
    }).join('');
    const ext = d.url ? `<a class="mini" href="${esc(d.url)}" target="_blank" rel="noopener noreferrer">${linkLabel(d)}${I.ext}</a>` : '';
    const title = docTitle(d);
    return `<div class="card"><div class="dc-top"><span class="did">${d.id}</span><span class="mono">${esc(d.pub)}</span><span class="act"><button class="mini" data-src-open="${d.id}">${I.doc}${SC.sourceTab}</button>${ext}</span></div><div class="dc-title" title="${esc(title || d.pub)}">${esc(title || d.pub)}</div>${bar(c)}${countsHtml(c)}<div class="dc-claim">${reads}</div></div>`;
  }).join('');
  const notes = noteSentences().filter(s => /人核|须人|请人/.test(s));
  h += `<div class="side-col"><div class="card pend-card"><div class="num">${pendingTotal()}</div><div class="txt"><b>格待核</b>含缺格、偏弱及须人审格</div><button class="chip${S.pending ? ' on' : ''}" data-act="pending">仅看待核</button></div>`;
  if (notes.length) h += `<div class="card note-card">${I.warn}<div><b>检索备注</b>${notes.map(s => `<p>${esc(s)}。</p>`).join('')}</div></div>`;
  h += '</div>';
  $('#summary').innerHTML = h;
}

function renderFilters() {
  const shown = allFids.filter(rowPass).length;
  let h = `<div class="fgroup">${ORDER.map(s => `<button class="chip${S.str.has(s) ? '' : ' off'}" data-str="${s}" title="显示或隐藏「${SL[s]}」"><i class="dot ${SK[s]}"></i>${SL[s]}</button>`).join('')}</div>`;
  h += `<div class="fgroup"><button class="chip${S.pending ? ' on' : ''}" data-act="pending">仅看待核</button></div>`;
  if (docs.length > 1) h += `<div class="fgroup">${docs.map(d => `<button class="chip${S.hide.has(d.id) ? ' off' : ''}" data-doc="${d.id}" title="${esc(d.pub)}">${d.id}</button>`).join('')}</div>`;
  h += `<div class="fgroup"><button class="chip${S.ana ? ' on' : ''}" data-act="ana" title="在表格里展开或收起对应说明">对应说明</button></div>`;
  h += `<div class="rcount">${shown} / ${feats.length} 个特征</div>`;
  if (filtersActive()) h += `<button class="chip" data-act="reset">清除筛选</button>`;
  $('#filters').innerHTML = h;
  renderTabs();
}

function renderTabs() {
  $('#tabs').innerHTML = VIEWS.map(v => `<button class="tab${v.id === S.view ? ' on' : ''}" data-view="${v.id}" role="tab">${v.name}</button>`).join('');
}

function renderCbar() {
  if (!D.concepts.length || !['chart', 'matrix'].includes(S.view)) { $('#cbar').innerHTML = ''; return; }
  const chips = D.concepts.map(c => {
    const pair = c.evidence && c.evidence !== c.claim ? `<span class="arr">↔</span>${esc(c.evidence)}` : '';
    return `<button class="cchip${S.pinned && S.concept === c.id ? ' on' : ''}" data-c="${c.id}" data-concept="${c.id}" title="权要「${esc(c.claim)}」对应摘录「${esc(c.evidence)}」；点击只看含该概念的行"><span class="sw" data-c="${c.id}"></span>${esc(c.claim)}${pair}</button>`;
  }).join('');
  $('#cbar').innerHTML = `<div class="cbar"><span class="lbl">概念对照</span>${chips}${S.pinned ? '<button class="chip" data-act="cclear">取消</button>' : ''}</div>`;
}

/* ---------- 对照表 ---------- */

function chartHtml(P) {
  const vd = P.vd;
  if (!vd.length) return emptyHtml('没有显示的' + SC.right, '在工具栏里至少打开一篇。');
  const seen = {};
  vd.forEach(d => { seen[d.id] = {}; });
  let body = '';
  claims.forEach(cl => {
    const rows = cl.fids.filter(P.pass);
    if (!rows.length) return;
    body += grpRow(cl, vd, rows.length, P);
    if (!P.print && S.collapsed.has(cl.no)) return;
    rows.forEach(fid => { body += featRow(fid, vd, seen, P); });
  });
  if (!body) return emptyHtml('没有符合条件的特征', '调整筛选条件后再看。');
  const cols = `<col style="width:68px"><col style="width:${vd.length > 2 ? '22%' : '28%'}">` + vd.map(() => '<col>').join('');
  return `<div class="tbl-wrap"><table class="ct"><colgroup>${cols}</colgroup><thead><tr><th>特征</th><th>权要原文</th>${vd.map(d => docTh(d, P.print)).join('')}</tr></thead><tbody>${body}</tbody></table></div>`;
}

function grpRow(cl, vd, nShown, P) {
  const collapsed = !P.print && S.collapsed.has(cl.no);
  const more = nShown < cl.fids.length ? ` · 显示 ${nShown}` : '';
  const btn = P.print ? '' : `<button class="grp-btn" data-toggle="${cl.no}" aria-expanded="${!collapsed}" title="折叠 / 展开">${I.caret}</button>`;
  let h = `<tr class="grp"${P.print ? '' : ` id="claim-${cl.no}"`} data-claim="${cl.no}"><td colspan="2"><div class="grp-l">${btn}<b>权利要求 ${cl.no}</b>${claimType(cl)}<span class="cnt">${cl.fids.length} 个特征${more}</span></div></td>`;
  vd.forEach(d => {
    const r = readClaim(cl.chain_fids.map(f => sOf(f, d.id)));
    const own = cl.fids.filter(f => isCovered(sOf(f, d.id))).length;
    const detail = cl.ind ? `${r.cov}/${r.total} 项对应` : `本权 ${own}/${cl.fids.length} · 整权 ${r.cov}/${r.total}`;
    h += `<td><div class="grp-doc"><div class="strip">${cl.fids.map(f => P.print ? sqStatic(f, d.id) : sq(f, d.id)).join('')}</div><span class="tag ${r.tone}">${r.tag}</span><small>${detail}</small></div></td>`;
  });
  return h + '</tr>';
}

function featRow(fid, vd, seen, P) {
  const f = featById[fid];
  return `<tr data-row="${fid}"${P.print ? '' : ` id="row-${fid}"`}><td class="fid">${featureLabel(fid)}</td><td class="claim">${paint(f.text, 'claim')}</td>${vd.map(d => evTd(fid, d, seen, P)).join('')}</tr>`;
}

function evTd(fid, d, seen, P) {
  const c = cell(fid, d.id);
  const s = score(c);
  const k = SK[s];
  const dim = !P.print && !cellPass(fid, d.id);
  const sel = !P.print && S.sel && S.sel.f === fid && S.sel.d === d.id;
  const pr = pendingReason(c);
  let h = `<div class="ev-top"><span class="badge ${k}">${SL[s]}</span><span class="cite-t">${statusOf(c)}</span>`;
  if (c && c.paras.length) h += citeHtml(fid, d.id, c.paras, P.print);
  else if (c && c.cite) h += `<span class="cite-t">${esc(c.cite)}</span>`;
  if (c && RL[c.risk]) h += `<span class="badge risk-${RL[c.risk]}" title="覆盖风险">${c.risk}</span>`;
  if (pr && s !== '无') h += `<span class="pend">${esc(pr)}</span>`;
  h += '</div>';
  if (c && c.quote) {
    const clip = c.clip || c.quote;
    const first = seen[d.id][clip];
    if (first && !P.print) {
      h += `<div class="same" data-pop="${fid}|${d.id}">同 ${shortId(first)} 摘录 · 悬停查看</div>`;
    } else {
      if (!first) seen[d.id][clip] = fid;
      h += `<div class="clip">${paint(clip, 'evidence', { cov: c.cov })}</div>`;
    }
  } else {
    h += '<div class="none-note">未提供摘录</div>';
  }
  if (P.ana && c && c.ana.length && s !== '待核') {
    const rows = c.ana.filter(r => r.k !== '依据');
    if (rows.length) h += '<dl class="ana">' + rows.map(r => `<dt>${esc(r.k || '说明')}</dt><dd>${hl(r.v)}</dd>`).join('') + '</dl>';
  }
  if (c && c.miss.length && (P.ana || !c.quote)) h += `<div class="miss-line"><span>未记载</span>${c.miss.map(m => `<i>${esc(m)}</i>`).join('')}</div>`;
  return `<td class="ev ${k}${dim ? ' dim' : ''}${sel ? ' sel' : ''}" data-f="${fid}" data-d="${d.id}"${P.print ? '' : ' tabindex="0"'}>${h}</td>`;
}

/* ---------- 总览 ---------- */

function matrixHtml() {
  const vd = visDocs();
  if (!vd.length) return emptyHtml('没有显示的' + SC.right, '在工具栏里至少打开一篇。');
  let body = '';
  claims.forEach(cl => {
    const rows = cl.fids.filter(rowPass);
    if (!rows.length) return;
    const collapsed = S.collapsed.has(cl.no);
    body += `<tr class="grp" id="claim-${cl.no}" data-claim="${cl.no}"><td colspan="3"><div class="grp-l"><button class="grp-btn" data-toggle="${cl.no}" aria-expanded="${!collapsed}">${I.caret}</button><b>权利要求 ${cl.no}</b>${claimType(cl)}<span class="cnt">${cl.fids.length} 个特征</span></div></td>`;
    body += vd.map(d => { const r = readClaim(cl.chain_fids.map(f => sOf(f, d.id))); return `<td><span class="tag ${r.tone}">${r.tag}</span></td>`; }).join('') + '</tr>';
    if (collapsed) return;
    rows.forEach(fid => {
      const f = featById[fid];
      body += `<tr data-row="${fid}" id="row-${fid}"><td class="fid">${featureLabel(fid)}</td><td class="cn">${f.claim}</td><td class="claim" title="${esc(f.text)}">${paint(f.text, 'claim')}</td>`;
      body += vd.map(d => {
        const c = cell(fid, d.id);
        const s = score(c);
        const dim = !cellPass(fid, d.id);
        const sel = S.sel && S.sel.f === fid && S.sel.d === d.id;
        const pr = pendingReason(c);
        const para = c && c.paras.length ? `<span class="hp">[${c.paras[0]}]</span>` : '';
        const risk = c && RL[c.risk] ? `<span class="hp">风险${c.risk}${c.review ? ' · 须人审' : ''}</span>` : '';
        return `<td><div class="heat ${SK[s]}${dim ? ' dim' : ''}${sel ? ' sel' : ''}" data-f="${fid}" data-d="${d.id}" tabindex="0" title="${fid} × ${d.id} · ${statusOf(c)}${pr ? ' · ' + esc(pr) : ''}">${cellLabel(c)}${para}${risk}</div></td>`;
      }).join('') + '</tr>';
    });
  });
  if (!body) return emptyHtml('没有符合条件的特征', '调整筛选条件后再看。');
  return `<div class="tbl-wrap"><table class="ct mx"><colgroup><col style="width:64px"><col style="width:48px"><col>${vd.map(() => '<col style="width:170px">').join('')}</colgroup><thead><tr><th>特征</th><th>权</th><th>权要原文</th>${vd.map(d => `<th><div class="dth"><span class="did">${d.id}</span><span class="mono">${esc(d.pub)}</span></div><div class="dth-bar">${bar(counts(allFids, d.id))}</div></th>`).join('')}</tr></thead><tbody>${body}</tbody></table></div>`;
}

/* ---------- 权项读法 ---------- */

function claimsHtml() {
  const vd = visDocs();
  if (!vd.length) return emptyHtml('没有显示的' + SC.right, '在工具栏里至少打开一篇。');
  const rows = claims.map(cl => {
    const chain = cl.chain.length > 1 ? '引用链 权' + cl.chain.join(' → 权') : '独立权利要求';
    const docsTd = vd.map(d => {
      const r = readClaim(cl.chain_fids.map(f => sOf(f, d.id)));
      const miss = cl.chain_fids.filter(f => !isCovered(sOf(f, d.id)));
      const missHtml = miss.length ? `<div class="miss">待复核${miss.map(f => `<button class="fl" data-open="${f}|${d.id}" title="${esc(featById[f].text)}">${shortId(f)}</button>`).join('')}</div>` : '';
      return `<td><div class="cr-doc"><div class="line"><span class="tag ${r.tone}">${r.tag}</span><span>${r.cov}/${r.total} 项为很强或中等</span></div><div class="strip">${cl.chain_fids.map(f => sq(f, d.id, true)).join('')}</div>${countsHtml(counts(cl.chain_fids, d.id))}${missHtml}</div></td>`;
    }).join('');
    return `<tr id="cr-${cl.no}"><td class="cr-claim"><button class="lnk" data-goto="${cl.no}" data-view-to="chart"><b>权利要求 ${cl.no}</b></button><span class="sub">${chain}</span><span class="sub">本权 ${cl.fids.length} 项 · 整权 ${cl.chain_fids.length} 项</span></td>${docsTd}</tr>`;
  }).join('');
  return `<div class="rule"><b>${esc(D.meta.scene_zh)}读法：</b>${esc(SC.rule)}从属权利要求按引用链合并父权特征，记为「整权」。</div><div class="tbl-wrap"><table class="ct cr"><colgroup><col style="width:210px">${vd.map(() => '<col>').join('')}</colgroup><thead><tr><th>权项</th>${vd.map(d => docTh(d, false)).join('')}</tr></thead><tbody>${rows}</tbody></table></div>`;
}

/* ---------- 图例与说明 ---------- */

function legendHtml() {
  const strength = ORDER.map(s => `<tr><td><span class="badge ${SK[s]}">${SL[s]}</span></td><td>${SMEAN[s]}</td></tr>`).join('');
  const concepts = D.concepts.map(c => {
    const inClaims = feats.filter(f => c.claim && f.text.includes(c.claim)).length;
    const inCells = Object.values(D.cells).filter(x => c.evidence && x.quote.includes(c.evidence)).length;
    return `<tr><td><span class="sw" data-c="${c.id}"></span></td><td><mark class="c" data-c="${c.id}">${esc(c.claim)}</mark></td><td><mark class="c" data-c="${c.id}">${esc(c.evidence)}</mark></td><td>${inClaims} / ${inCells}</td></tr>`;
  }).join('');
  const keys = [['/', '搜索'], ['J / K', '下一 / 上一特征（详情打开时）'], ['← / →', '切换' + SC.right], ['Enter', '打开当前格子'], ['Esc', '关闭详情或退出搜索'], ['?', '快捷键']]
    .map(([k, v]) => `<span>${k.split(' / ').map(x => `<kbd>${x}</kbd>`).join(' / ')}</span><span>${v}</span>`).join('');
  const notes = noteSentences().map(s => `<p>${esc(s)}。</p>`).join('');
  const docsList = docs.map(d => `<p><span class="did">${d.id}</span> <span class="mono">${esc(d.pub)}</span> ${esc(d.title)} ${d.url ? `<a href="${esc(d.url)}" target="_blank" rel="noopener noreferrer">${linkLabel(d)}</a>` : ''}</p>`).join('');
  const riskRows = scene === 'fto' || scene === 'infringement'
    ? '<tr><td><span class="badge risk-high">高</span></td><td>该特征覆盖很强，整权仍须人审，缺格不能排除候选</td></tr><tr><td><span class="badge risk-mid">中</span></td><td>手段对应但不完全对齐，建议人审</td></tr><tr><td><span class="badge risk-low">低</span></td><td>仅片段相关</td></tr>'
    : '';
  return `<div class="legend-grid">
    <div class="card"><h3>覆盖强弱</h3><table class="lg-table">${strength}${riskRows}</table><p class="prov">「已核」指填表人核过所引证据；「摘录相符」仅指本地段号和引文相符。均不代表已核全文或技术语义相同。链接仅供回查。</p></div>
    <div class="card"><h3>${esc(D.meta.scene_zh)}读法</h3><p class="prov">${esc(SC.rule)}</p><p class="prov">从属权利要求按引用链合并父权特征，记为「整权」；「本权」只计该项新增的特征。</p></div>
    <div class="card"><h3>概念对照（跨列同色）</h3><table class="lg-table"><tr><th></th><th>权要用语</th><th>${SC.right}用语</th><th>出现（特征 / 格子）</th></tr>${concepts}</table></div>
    <div class="card"><h3>快捷键</h3><div class="keys">${keys}</div></div>
    <div class="card"><h3>数据来源</h3><div class="prov"><p>左列特征：<span class="mono">${esc(D.meta.features_path)}</span></p>${docsList}<p>会话：<span class="mono">${esc(D.meta.case)}/${esc(D.meta.session)}</span> · 生成于 ${esc(D.meta.generated)}</p></div></div>
    ${notes ? `<div class="card"><h3>检索备注</h3><div class="prov">${notes}</div></div>` : ''}
  </div>`;
}

/* ---------- 场景页 ---------- */

function bestCell(fid) {
  let best = null, bestRank = -1, bestDoc = docs[0];
  docs.forEach(d => {
    const c = cell(fid, d.id);
    const rank = STRENGTH_RANK(score(c));
    if (rank > bestRank) { bestRank = rank; best = c; bestDoc = d; }
  });
  return { cell: best, doc: bestDoc };
}

function pathHtml() {
  const vd = visDocs();
  if (!vd.length) return emptyHtml('没有显示的' + SC.right, '在工具栏里至少打开一篇。');
  let body = '';
  claims.forEach(cl => {
    const rows = cl.fids.filter(rowPass);
    if (!rows.length) return;
    body += `<tr class="grp" id="claim-${cl.no}" data-claim="${cl.no}"><td colspan="6"><div class="grp-l"><b>权利要求 ${cl.no}</b>${claimType(cl)}</div></td></tr>`;
    vd.forEach(d => {
      const r = readClaim(cl.chain_fids.map(f => sOf(f, d.id)));
      body += `<tr class="scene-sum"><td colspan="2">${d.id} ${esc(d.pub)}</td><td colspan="4"><span class="tag ${r.tone}">${r.tag}</span> ${r.cov}/${r.total} 项为很强或中等</td></tr>`;
    });
    rows.forEach(fid => {
      const f = featById[fid];
      const covered = [], uncovered = [];
      vd.forEach(d => {
        const s = sOf(fid, d.id);
        const tag = `${d.id}（${SL[s]}）`;
        if (isCovered(s)) covered.push(`<button class="fl" data-open="${fid}|${d.id}">${tag}</button>`);
        else uncovered.push(`<button class="fl" data-open="${fid}|${d.id}">${tag}</button>`);
      });
      const best = bestCell(fid);
      const s = score(best.cell);
      body += `<tr data-row="${fid}" id="row-${fid}"><td class="fid">${featureLabel(fid)}</td><td class="claim">${paint(f.text, 'claim')}</td><td>${covered.join(' ') || '—'}</td><td>${uncovered.join(' ') || '—'}</td><td><span class="badge ${SK[s]}">${SL[s]}</span></td><td>${best.cell && best.cell.cite ? esc(best.cell.cite) : '—'}</td></tr>`;
    });
  });
  if (!body) return emptyHtml('没有符合条件的特征', '调整筛选条件后再看。');
  return `<div class="rule"><b>路径备忘：</b>${esc(SC.rule)}</div><div class="tbl-wrap"><table class="ct sv"><colgroup><col style="width:64px"><col><col style="width:18%"><col style="width:18%"><col style="width:88px"><col style="width:22%"></colgroup><thead><tr><th>特征</th><th>权要原文</th><th>计入覆盖</th><th>待复核</th><th>最强</th><th>出处</th></tr></thead><tbody>${body}</tbody></table></div>`;
}

function riskHtml() {
  const vd = visDocs();
  if (!vd.length) return emptyHtml('没有显示的' + SC.right, '在工具栏里至少打开一件。');
  let body = '';
  claims.forEach(cl => {
    const rows = cl.fids.filter(rowPass);
    if (!rows.length) return;
    body += `<tr class="grp" id="claim-${cl.no}" data-claim="${cl.no}"><td colspan="${4 + vd.length}"><div class="grp-l"><b>权利要求 ${cl.no}</b>${claimType(cl)}</div></td></tr>`;
    body += `<tr class="scene-sum"><td colspan="3">整权读法</td>${vd.map(d => { const r = readClaim(cl.chain_fids.map(f => sOf(f, d.id))); return `<td colspan="1"><span class="tag ${r.tone}">${r.tag}</span></td>`; }).join('')}<td></td></tr>`;
    rows.forEach(fid => {
      const f = featById[fid];
      body += `<tr data-row="${fid}" id="row-${fid}"><td class="fid">${featureLabel(fid)}</td><td class="cn">${f.claim}</td><td class="claim">${paint(f.text, 'claim')}</td>`;
      body += vd.map(d => {
        const c = cell(fid, d.id);
        const s = score(c);
        const risk = c && RL[c.risk] ? ` · 风险${c.risk}` : '';
        const review = !c || c.review ? '<span class="pend">须人审</span>' : '';
        return `<td><div class="heat ${SK[s]}" data-f="${fid}" data-d="${d.id}" tabindex="0">${cellLabel(c)}${risk} ${review}</div></td>`;
      }).join('');
      const miss = vd.map(d => (cell(fid, d.id) || {}).miss || []).flat();
      body += `<td>${miss.length ? miss.map(m => `<i>${esc(m)}</i>`).join(' ') : '—'}</td></tr>`;
    });
  });
  if (!body) return emptyHtml('没有符合条件的特征', '调整筛选条件后再看。');
  return `<div class="rule"><b>风险清单：</b>${esc(SC.rule)}</div><div class="tbl-wrap"><table class="ct sv mx"><colgroup><col style="width:64px"><col style="width:48px"><col>${vd.map(() => '<col style="width:170px">').join('')}<col style="width:18%"></colgroup><thead><tr><th>特征</th><th>权</th><th>权要原文</th>${vd.map(d => `<th>${d.id} ${esc(d.pub)}</th>`).join('')}<th>缺口</th></tr></thead><tbody>${body}</tbody></table></div>`;
}

function gapLabel(c) {
  if (c && c.miss.length) return c.miss.map(m => `<i>${esc(m)}</i>`).join(' ');
  return esc(pendingReason(c)) || '—';
}

function gapsHtml() {
  const vd = visDocs();
  if (!vd.length) return emptyHtml('没有显示的' + SC.right, '在工具栏里至少打开一件。');
  const items = [];
  claims.forEach(cl => {
    cl.fids.filter(rowPass).forEach(fid => {
      vd.forEach(d => {
        const c = cell(fid, d.id);
        const s = score(c);
        items.push({ fid, d, c, s, rank: STRENGTH_RANK(s) });
      });
    });
  });
  items.sort((a, b) => a.rank - b.rank);
  const rows = items.map(it => {
    const f = featById[it.fid];
    const gap = gapLabel(it.c);
    const cov = it.c && it.c.cov.length ? it.c.cov.map(m => `<span class="t-cov">${esc(m)}</span>`).join(' ') : '—';
    return `<tr data-row="${it.fid}" id="row-${it.fid}-${it.d.id}"><td class="fid">${featureLabel(it.fid)}</td><td class="cn">${f.claim}</td><td class="claim">${paint(f.text, 'claim')}</td><td>${it.d.id} ${esc(it.d.pub)}</td><td><div class="heat ${SK[it.s]}" data-f="${it.fid}" data-d="${it.d.id}" tabindex="0">${SL[it.s]}</div></td><td>${cov}</td><td class="gap-cell">${gap}</td></tr>`;
  }).join('');
  const claimRows = claims.map(cl => vd.map(d => {
    const r = readClaim(cl.chain_fids.map(f => sOf(f, d.id)));
    return `<tr class="scene-sum"><td colspan="3">权利要求 ${cl.no} × ${d.id}</td><td colspan="4"><span class="tag ${r.tone}">${r.tag}</span></td></tr>`;
  }).join('')).join('');
  if (!items.length) return emptyHtml('没有符合条件的特征', '调整筛选条件后再看。');
  return `<div class="rule"><b>证据缺口：</b>${esc(SC.rule)}待核格排在前面。</div><div class="tbl-wrap"><table class="ct sv"><colgroup><col style="width:64px"><col style="width:48px"><col><col style="width:16%"><col style="width:110px"><col style="width:16%"><col style="width:18%"></colgroup><thead><tr><th>特征</th><th>权</th><th>权要原文</th><th>对照对象</th><th>覆盖强弱</th><th>已对应</th><th>待补证据</th></tr></thead><tbody>${rows}${claimRows}</tbody></table></div>`;
}

function STRENGTH_RANK(s) {
  return ORDER.length - ORDER.indexOf(s);
}

function oaHtml() {
  const vd = visDocs();
  const rejs = D.rejections && D.rejections.length ? D.rejections : [{ id: '', item: '（未拆驳回点）', statute: '', examiner_view: '', feature_ids: allFids, column_ids: docs.map(d => d.id) }];
  let body = '';
  rejs.forEach((rej, ri) => {
    const refs = rej.qualified_ids || rej.feature_ids;
    const fids = (refs && refs.length ? refs : allFids).filter(rowPass);
    const cids = (rej.column_ids && rej.column_ids.length ? rej.column_ids : docs.map(d => d.id)).filter(id => vd.some(d => d.id === id));
    if (!fids.length || !cids.length) return;
    const items = [];
    fids.forEach(fid => cids.forEach(did => {
      const c = cell(fid, did);
      items.push({ fid, did, c, s: score(c) });
    }));
    items.sort((a, b) => STRENGTH_RANK(a.s) - STRENGTH_RANK(b.s));
    body += `<tr class="grp" id="rej-${ri}"><td colspan="7"><div class="grp-l"><b>${esc(rej.item || rej.id || '驳回点')}</b><span class="ctype">${esc(rej.statute || '')}</span></div>${rej.examiner_view ? `<div class="exam">${esc(rej.examiner_view)}</div>` : ''}</td></tr>`;
    items.forEach(it => {
      const f = featById[it.fid];
      const d = docById[it.did];
      const gap = gapLabel(it.c);
      const ana = it.s !== '待核' && it.c && it.c.ana.length ? it.c.ana.filter(r => r.k !== '依据').map(r => `<span><b>${esc(r.k || '说明')}</b> ${esc(r.v)}</span>`).join(' ') : '—';
      body += `<tr data-row="${it.fid}"><td class="fid">${featureLabel(it.fid)}</td><td class="cn">${f ? f.claim : ''}</td><td class="claim">${f ? paint(f.text, 'claim') : ''}</td><td>${it.did} ${esc(d ? d.pub : '')}</td><td><div class="heat ${SK[it.s]}" data-f="${it.fid}" data-d="${it.did}" tabindex="0">${SL[it.s]}</div></td><td>${ana}</td><td class="gap-cell">${gap}</td></tr>`;
    });
  });
  if (!body) return emptyHtml('没有符合条件的驳回映射', '调整筛选条件后再看。');
  return `<div class="rule"><b>驳回映射：</b>${esc(SC.rule)}</div><div class="tbl-wrap"><table class="ct sv"><colgroup><col style="width:64px"><col style="width:48px"><col><col style="width:16%"><col style="width:110px"><col><col style="width:16%"></colgroup><thead><tr><th>特征</th><th>权</th><th>权要原文</th><th>对照对象</th><th>覆盖强弱</th><th>对应说明</th><th>待核</th></tr></thead><tbody>${body}</tbody></table></div>`;
}

/* ---------- 导航栏 ---------- */

function renderRail() {
  const kids = {};
  claims.forEach(c => { const p = c.parent && claimByNo[c.parent] ? c.parent : 0; (kids[p] = kids[p] || []).push(c.no); });
  const order = [];
  (function walk(p, dep) { (kids[p] || []).forEach(no => { order.push([no, dep]); walk(no, dep + 1); }); })(0, 0);
  let h = `<div class="rail-h"><span>权利要求</span><span>${claims.length} 项</span></div>`;
  order.forEach(([no, dep]) => {
    const cl = claimByNo[no];
    const tracks = docs.map(d => `<span>${d.id}</span><div class="strip">${cl.fids.map(f => sqStatic(f, d.id)).join('')}</div>`).join('');
    h += `<button class="rail-item" data-goto="${no}" style="--depth:${Math.min(dep, 4)}"><div class="rl"><b>权 ${no}</b>${cl.ind ? '<span class="ctype ind">独立</span>' : ''}<small>${cl.fids.length} 项</small></div><div class="tracks">${tracks}</div></button>`;
  });
  h += `<div class="rail-foot">${ORDER.map(s => `<div><i class="dot ${SK[s]}"></i>${SL[s]}</div>`).join('')}</div>`;
  $('#rail').innerHTML = h;
}

function syncRail() {
  const rows = $$('#view tr.grp[id^="claim-"], #view tr[id^="cr-"]');
  const line = $('.toolbar').getBoundingClientRect().bottom + 48;
  let cur = null;
  rows.forEach(r => { if (r.getBoundingClientRect().top <= line) cur = r.dataset.claim || r.id.slice(3); });
  if (!cur && rows.length) cur = rows[0].dataset.claim || rows[0].id.slice(3);
  $$('.rail-item').forEach(b => b.classList.toggle('on', b.dataset.goto === String(cur)));
}

/* ---------- 主视图 ---------- */

function renderView() {
  const v = S.view;
  document.body.classList.toggle('ana-off', !S.ana);
  $('#view').innerHTML = !docs.length && v !== 'legend' ? emptyHtml('暂无可核对的材料', '不能据此判断覆盖或排除候选。')
    : v === 'matrix' ? matrixHtml()
    : v === 'claims' ? claimsHtml()
    : v === 'legend' ? legendHtml()
    : v === 'path' ? pathHtml()
    : v === 'risk' ? riskHtml()
    : v === 'gaps' ? gapsHtml()
    : v === 'oa' ? oaHtml()
    : chartHtml({ vd: visDocs(), pass: rowPass, ana: S.ana, print: false });
  syncRail();
  requestAnimationFrame(syncRail);
}

function render() {
  renderFilters();
  renderCbar();
  renderView();
}

function setView(v) {
  S.view = v;
  store.set('view', v);
  render();
}

function scrollToEl(el, smooth) {
  if (!el) return;
  const top = $('.toolbar').getBoundingClientRect().height + parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--h-head')) + 30 + 44;
  window.scrollTo({ top: el.getBoundingClientRect().top + window.scrollY - top, behavior: smooth ? 'smooth' : 'auto' });
}

function gotoClaim(no) {
  if (S.view === 'legend') setView('chart');
  if (S.collapsed.delete(no)) renderView();
  const el = S.view === 'claims' ? document.getElementById('cr-' + no) : (document.getElementById('claim-' + no) || document.getElementById('cr-' + no));
  scrollToEl(el, true);
}

function revealRow(fid) {
  const el = document.getElementById('row-' + fid);
  if (!el) return;
  const r = el.getBoundingClientRect();
  const topLimit = $('.toolbar').getBoundingClientRect().bottom + 40;
  if (r.top < topLimit || r.bottom > window.innerHeight - 20) scrollToEl(el, true);
}

function markSelection() {
  $$('#view .sel').forEach(el => el.classList.remove('sel'));
  if (!S.sel) return;
  $$(`#view [data-f="${S.sel.f}"][data-d="${S.sel.d}"]`).forEach(el => { if (el.matches('td.ev, .heat')) el.classList.add('sel'); });
}

function markCiteJump() {
  $$('.cite.on').forEach(el => el.classList.remove('on'));
  if (S.dtab !== 'source' || !S.sel || !S.srcJump) return;
  $$(`.cite[data-cite="${S.sel.f}|${S.sel.d}"][data-para="${S.srcJump}"]`).forEach(el => el.classList.add('on'));
}

/* ---------- 详情抽屉 ---------- */

function citeHtml(fid, did, paras, print) {
  if (!paras || !paras.length) return '';
  if (print) return `<span class="cite">${paras.map(p => '[' + p + ']').join('')}</span>`;
  const on = S.dtab === 'source' && S.sel && S.sel.f === fid && S.sel.d === did;
  return `<span class="cites">${paras.map(p => {
    const source = D.sources[did];
    if (!source || source.kind !== 'patent' || !source.paras.some(x => x.n === p)) {
      return `<span class="cite-t" title="本地缺少该段，须核原件">[${esc(p)}]</span>`;
    }
    const cur = on && S.srcJump === p;
    return `<button class="cite${cur ? ' on' : ''}" data-cite="${fid}|${did}" data-para="${esc(p)}" title="定位到 [${p}]">[${p}]</button>`;
  }).join('')}</span>`;
}

function jumpCite(fid, did, para) {
  const paras = (cell(fid, did) || {}).paras || [];
  const drawer = $('#drawer');
  const same = drawer && drawer.classList.contains('open') && S.dtab === 'source' && S.sel && S.sel.f === fid && S.sel.d === did;
  if (!para) {
    if (same && paras.length) {
      const cur = paras.includes(S.srcJump) ? S.srcJump : paras[0];
      para = paras[(paras.indexOf(cur) + 1) % paras.length];
    } else {
      para = paras[0] || '';
    }
  }
  S.srcJump = para || '';
  openCell(fid, did, 'source');
}

function openCell(fid, did, tab, scroll) {
  if (!featById[fid] || !docById[did]) return;
  S.sel = { f: fid, d: did };
  S.dtab = tab || 'detail';
  S.src = did;
  S.srcFocus = (cell(fid, did) || {}).paras || [];
  if (S.dtab === 'source') {
    if (!S.srcJump || !S.srcFocus.includes(S.srcJump)) S.srcJump = S.srcFocus[0] || '';
  } else {
    S.srcJump = '';
  }
  if (S.hide.has(did)) { S.hide.delete(did); render(); }
  const cl = featById[fid].claim;
  if (S.collapsed.delete(cl)) renderView();
  markSelection();
  openDrawer();
  if (scroll) revealRow(fid);
  try { history.replaceState(null, '', '#' + fid + '-' + did); } catch (e) { /* file:// 下忽略 */ }
}

function openSource(did, paras) {
  S.dtab = 'source';
  S.src = did;
  S.srcFocus = paras || [];
  openDrawer();
}

function openDrawer() {
  $('#drawer').classList.add('open');
  document.body.classList.add('drawer-open');
  renderDrawer();
}

function closeDrawer() {
  $('#drawer').classList.remove('open');
  document.body.classList.remove('drawer-open');
  S.sel = null;
  markSelection();
  try { history.replaceState(null, '', location.pathname + location.search); } catch (e) { /* file:// 下忽略 */ }
}

function renderDrawer() {
  const sel = S.sel;
  let head;
  if (sel) {
    const s = sOf(sel.f, sel.d);
    head = `<div class="dr-title"><span class="mono">${sel.f}</span><span class="x">×</span><span class="did">${sel.d}</span><span class="badge ${SK[s]}">${SL[s]}</span></div><div class="dr-nav"><button class="btn icon sm" data-nav="prev" title="上一特征（K）">${I.up}</button><button class="btn icon sm" data-nav="next" title="下一特征（J）">${I.caret}</button><button class="btn icon sm" data-nav="close" title="关闭（Esc）">${I.close}</button></div>`;
  } else {
    head = `<div class="dr-title">被引段落</div><div class="dr-nav"><button class="btn icon sm" data-nav="close" title="关闭（Esc）">${I.close}</button></div>`;
  }
  $('#dr-head').innerHTML = head;
  const detailTab = $('#dr-tabs [data-dtab="detail"]');
  const sourceTab = $('#dr-tabs [data-dtab="source"]');
  if (sourceTab) sourceTab.textContent = SC.sourceTab;
  detailTab.disabled = !sel;
  if (!sel) S.dtab = 'source';
  $$('#dr-tabs .tab').forEach(t => t.classList.toggle('on', t.dataset.dtab === S.dtab));
  const body = $('#dr-body');
  if (S.dtab === 'source') {
    body.innerHTML = sourceToolsHtml() + '<div id="src-list"></div>';
    renderSrcList(true);
  } else {
    body.innerHTML = detailHtml();
    body.scrollTop = 0;
  }
  markCiteJump();
}

function detailHtml() {
  const { f, d } = S.sel;
  const F = featById[f];
  const Dd = docById[d];
  const c = cell(f, d);
  const s = score(c);
  const cl = claimByNo[F.claim];
  const pr = pendingReason(c);
  let h = '';
  if (docs.length > 1) {
    h += `<div class="sec"><div class="sec-h">同一特征 · 各篇${SC.right}</div><div class="seg">${docs.map(x => {
      const sx = sOf(f, x.id);
      return `<button class="${x.id === d ? 'on' : ''}" data-switch="${x.id}" title="${esc(x.pub)}"><i class="dot ${SK[sx]}"></i>${x.id} ${SL[sx]}</button>`;
    }).join('')}</div></div>`;
  }
  h += `<div class="sec"><div class="sec-h">权要原文<span class="r"><button class="lnk" data-goto="${F.claim}">权利要求 ${F.claim}</button>${cl && !cl.ind ? `<span>· 引用权 ${cl.parent}</span>` : ''}</span></div><div class="box">${paint(F.text, 'claim', { q: '' })}</div></div>`;
  const locate = c && c.paras.length ? `<span class="cites">${I.doc}${citeHtml(f, d, c.paras, false)}</span>` : '';
  const ext = Dd.url ? `<a class="pl" href="${esc(Dd.url)}" target="_blank" rel="noopener noreferrer">${linkLabel(Dd)}${I.ext}</a>` : '';
  const quote = c && c.quote
    ? `<div class="box ev ${SK[s]}">${paint(c.quote, 'evidence', { cov: c.cov, q: '' })}</div>`
    : `<div class="box ev none"><span class="none-note">未提供摘录</span></div>`;
  h += `<div class="sec">核验状态：${statusOf(c)}${pr ? ' · ' + esc(pr) : ''}</div>`;
  h += `<div class="sec"><div class="sec-h">${SC.right}摘录<span class="r">${locate}${ext}</span></div><div class="doc-line"><span class="did">${d}</span><span class="mono">${esc(Dd.pub)}</span><span class="t">${esc(Dd.title)}</span></div>${quote}${c && c.cite ? `<div class="sub-line">出处：${esc(c.cite)}${c.cov.length ? ' · 虚线下划线为已对应短语' : ''}</div>` : ''}</div>`;
  if (c && c.ana.length) h += `<div class="sec"><div class="sec-h">${s === '待核' ? '原填说明（待核，不计入覆盖）' : '对应说明'}</div><dl class="ana-full">${c.ana.map(r => `<dt>${esc(r.k || '说明')}</dt><dd>${esc(r.v)}</dd>`).join('')}</dl></div>`;
  if (c && (c.cov.length || c.miss.length)) h += `<div class="sec"><div class="sec-h">短语核对</div><div class="chips">${c.cov.map(x => `<span class="t-cov">已对应 · ${esc(x)}</span>`).join('')}${c.miss.map(x => `<span class="t-miss">未记载 · ${esc(x)}</span>`).join('')}</div></div>`;
  const related = (D.rejections || []).filter(r => {
    const fs = r.feature_ids || [];
    const cs = r.column_ids || [];
    return (!fs.length || fs.includes(f)) && (!cs.length || cs.includes(d));
  });
  if (related.length) {
    h += `<div class="sec"><div class="sec-h">驳回点</div>${related.map(r => `<div class="exam-box"><b>${esc(r.item || r.id || '驳回点')}</b><span>${esc(r.statute || '')}</span>${r.examiner_view ? `<p>${esc(r.examiner_view)}</p>` : ''}</div>`).join('')}</div>`;
  }
  h += `<div class="actions"><button class="btn sm" data-act="copy">${I.copy}复制引用</button>${c && c.paras.length && s !== '待核' ? `<button class="btn sm" data-cite="${f}|${d}" title="依次定位下一被引段落">${I.doc}在被引段落中定位</button>` : ''}</div>`;
  return h;
}

/* ---------- 被引段落 ---------- */

function sourceToolsHtml() {
  const did = S.src || docs[0].id;
  const seg = docs.filter(x => D.sources[x.id]).map(x => `<button class="${x.id === did ? 'on' : ''}" data-srcdoc="${x.id}">${x.id}</button>`).join('');
  return `<div class="src-tools"><div class="seg">${seg}</div><label class="search">${I.search}<input id="src-q" type="search" placeholder="在${SC.sourceTab}中搜索" value="${esc(S.srcQ)}" autocomplete="off"></label><button class="chip${S.ctxAll ? ' on' : ''}" data-act="ctx" title="展开全部上下文">上下文</button></div>`;
}

function renderSrcList(scrollFocus) {
  const did = S.src || docs[0].id;
  const src = D.sources[did];
  const box = $('#src-list');
  if (!box) return;
  if (!src) { box.innerHTML = `<div class="empty"><b>未收录${SC.sourceTab}</b>${esc(SC.sourceEmpty)}</div>`; return; }
  const back = {};
  feats.forEach(f => { const c = cell(f.id, did); if (c) c.paras.forEach(p => { (back[p] = back[p] || []).push(f.id); }); });
  const focus = new Set(S.srcFocus || []);
  const cur = S.sel && S.sel.d === did ? cell(S.sel.f, did) : null;
  const nCited = src.paras.filter(p => p.c).length;
  const d = docById[did] || {};
  const patent = src.kind !== 'excerpt';
  let h = `<div class="src-meta"><span class="did">${did}</span><span class="mono">${esc(src.pub)}</span><span class="t">${esc(src.title)}</span><span>· ${patent ? '被引 ' + nCited + ' 段 / 本地 ' + src.total + ' 段' : '填表摘录 ' + nCited + ' 条，核验状态见各格'}</span>${d.url ? `<a href="${esc(d.url)}" target="_blank" rel="noopener noreferrer">${linkLabel(d)}</a>` : ''}</div>`;
  let prev = 0;
  src.paras.forEach(p => {
    const num = parseInt(p.n, 10);
    if (patent && Number.isFinite(num) && num > prev + 1) h += `<div class="src-gap">省略 [${pad4(prev + 1)}]–[${pad4(num - 1)}]，共 ${num - prev - 1} 段</div>`;
    if (Number.isFinite(num)) prev = num;
    if (p.hb) h += `<div class="src-head">${esc(p.hb)}</div>`;
    const open = p.c || S.ctxAll || S.ctxOpen.has(did + p.n) || (S.srcQ && p.t.toLowerCase().includes(S.srcQ.toLowerCase()));
    const label = p.loc || ('[' + p.n + ']');
    if (!open) {
      h += `<button class="ctx-row" data-ctx="${did + p.n}"><span class="mono">${esc(label)}</span>上下文 · 展开</button>`;
    } else {
      const isCur = focus.has(p.n);
      const text = p.c
        ? paint(p.t, 'evidence', { cov: isCur && cur ? cur.cov : [], q: S.srcQ })
        : hl(p.t, S.srcQ);
      const bl = back[p.n] ? `<div class="bl"><span>被引</span>${back[p.n].map(fid => `<button data-open="${fid}|${did}" title="${esc(featById[fid].text)}"><i class="dot ${SK[sOf(fid, did)]}"></i>${fid}</button>`).join('')}</div>` : '';
      h += `<div class="sp${p.c ? ' cited' : ' ctx'}${isCur ? ' cur' : ''}" id="sp-${did}-${p.n}"><div class="pn">${esc(label)}</div><div><div>${text}</div>${bl}</div></div>`;
    }
    if (p.ha) h += `<div class="src-head">${esc(p.ha)}</div>`;
  });
  if (patent && src.total && prev < src.total) h += `<div class="src-gap">之后还有 ${src.total - prev} 段，见${linkLabel(d)}全文</div>`;
  box.innerHTML = h;
  if (scrollFocus) {
    const jump = S.srcJump && focus.has(S.srcJump) ? S.srcJump : (S.srcFocus || [])[0];
    const body = $('#dr-body');
    const el = jump && document.getElementById(`sp-${did}-${jump}`);
    if (el) {
      body.scrollTop += el.getBoundingClientRect().top - body.getBoundingClientRect().top - 72;
      el.classList.remove('flash');
      void el.offsetWidth;
      el.classList.add('flash');
    } else {
      body.scrollTop = 0;
    }
  }
}

/* ---------- 动作 ---------- */

function toast(msg) {
  const t = $('#toast');
  t.textContent = msg;
  t.classList.add('show');
  clearTimeout(toast.timer);
  toast.timer = setTimeout(() => t.classList.remove('show'), 1600);
}

function copyText(text) {
  const fallback = () => {
    const ta = document.createElement('textarea');
    ta.value = text;
    ta.style.position = 'fixed';
    ta.style.opacity = '0';
    document.body.appendChild(ta);
    ta.select();
    try { document.execCommand('copy'); toast('已复制引用'); } catch (e) { toast('复制失败，请手动选择文字'); }
    ta.remove();
  };
  if (navigator.clipboard && window.isSecureContext) navigator.clipboard.writeText(text).then(() => toast('已复制引用'), fallback);
  else fallback();
}

function citationText() {
  const { f, d } = S.sel;
  const F = featById[f];
  const Dd = docById[d];
  const c = cell(f, d);
  const s = score(c);
  const lines = [`${f}（权利要求 ${F.claim}）× ${d} ${Dd.pub} ｜ ${SL[s]} · ${statusOf(c)}`, `权要：${F.text}`];
  if (pendingReason(c)) lines.push(`待复核：${pendingReason(c)}`);
  if (c && c.quote) lines.push(`摘录（${c.cite || Dd.pub}）：${c.quote}`);
  else lines.push('摘录：未提供');
  if (c && s !== '待核') c.ana.forEach(r => lines.push(`${r.k ? r.k + '：' : ''}${r.v}`));
  return lines.join('\n');
}

function moveFeature(delta) {
  if (!S.sel) return;
  const list = allFids.filter(rowPass);
  if (!list.length) return;
  let i = list.indexOf(S.sel.f);
  i = i < 0 ? 0 : (i + delta + list.length) % list.length;
  openCell(list[i], S.sel.d, S.dtab, true);
}

function switchDoc(delta) {
  if (!S.sel) return;
  const vd = visDocs();
  if (vd.length < 2) return;
  const i = vd.findIndex(d => d.id === S.sel.d);
  openCell(S.sel.f, vd[(i + delta + vd.length) % vd.length].id, S.dtab, false);
}

function resetFilters() {
  S.str = new Set(ORDER);
  S.pending = false;
  S.hide.clear();
  S.q = '';
  $('#q').value = '';
  S.concept = null;
  S.pinned = false;
  setFocus(null);
}

function themeIcon() {
  const pref = store.get('theme', 'auto');
  $('#btn-theme').innerHTML = pref === 'dark' ? I.moon : pref === 'light' ? I.sun : I.auto;
  $('#btn-theme').title = '明暗：' + ({ auto: '跟随系统', light: '浅色', dark: '深色' }[pref]);
}

function cycleTheme() {
  const pref = store.get('theme', 'auto');
  const next = { auto: 'light', light: 'dark', dark: 'auto' }[pref];
  store.set('theme', next);
  const dark = next === 'dark' || (next === 'auto' && window.matchMedia && matchMedia('(prefers-color-scheme: dark)').matches);
  document.documentElement.dataset.theme = dark ? 'dark' : 'light';
  themeIcon();
  toast('明暗：' + ({ auto: '跟随系统', light: '浅色', dark: '深色' }[next]));
}

function toggleHelp() {
  const old = $('#help');
  if (old) { old.remove(); return; }
  const keys = [['/', '搜索'], ['J', '下一特征'], ['K', '上一特征'], ['←', '上一篇' + SC.right], ['→', '下一篇' + SC.right], ['Enter', '打开当前格子'], ['Esc', '关闭详情 / 退出搜索'], ['?', '显示或关闭本面板']]
    .map(([k, v]) => `<span><kbd>${k}</kbd></span><span>${v}</span>`).join('');
  const el = document.createElement('div');
  el.className = 'modal';
  el.id = 'help';
  el.innerHTML = `<div class="card"><h3>快捷键</h3><div class="keys">${keys}</div></div>`;
  el.addEventListener('click', e => { if (e.target === el) el.remove(); });
  document.body.appendChild(el);
}

function act(name) {
  if (name === 'pending') { S.pending = !S.pending; renderSummary(); render(); }
  else if (name === 'ana') { S.ana = !S.ana; store.set('ana', S.ana); render(); }
  else if (name === 'reset') { resetFilters(); renderSummary(); render(); }
  else if (name === 'cclear') { S.concept = null; S.pinned = false; setFocus(null); render(); }
  else if (name === 'copy') copyText(citationText());
  else if (name === 'ctx') { S.ctxAll = !S.ctxAll; $('[data-act="ctx"]').classList.toggle('on', S.ctxAll); renderSrcList(false); }
}

/* ---------- 事件 ---------- */

document.addEventListener('click', e => {
  const t = e.target;
  let el;
  if ((el = t.closest('[data-view]'))) { setView(el.dataset.view); return; }
  if ((el = t.closest('[data-str]'))) {
    const s = el.dataset.str;
    if (S.str.has(s)) S.str.delete(s); else S.str.add(s);
    if (!S.str.size) S.str = new Set(ORDER);
    render();
    return;
  }
  if ((el = t.closest('[data-doc]'))) {
    const id = el.dataset.doc;
    if (S.hide.has(id)) S.hide.delete(id); else S.hide.add(id);
    render();
    return;
  }
  if ((el = t.closest('[data-act]'))) { act(el.dataset.act); return; }
  if ((el = t.closest('[data-concept]'))) {
    const id = el.dataset.concept;
    if (S.pinned && S.concept === id) { S.pinned = false; S.concept = null; setFocus(null); }
    else { S.pinned = true; S.concept = id; setFocus(id); }
    render();
    return;
  }
  if ((el = t.closest('[data-toggle]'))) {
    const no = +el.dataset.toggle;
    if (!S.collapsed.delete(no)) S.collapsed.add(no);
    renderView();
    return;
  }
  if ((el = t.closest('[data-goto]'))) {
    if (el.dataset.viewTo && S.view !== el.dataset.viewTo) setView(el.dataset.viewTo);
    gotoClaim(+el.dataset.goto);
    if (window.innerWidth <= 1180) document.body.classList.remove('rail-on');
    return;
  }
  if ((el = t.closest('[data-cite]'))) {
    const [f, d] = el.dataset.cite.split('|');
    jumpCite(f, d, el.dataset.para || '');
    return;
  }
  if ((el = t.closest('[data-src-open]'))) { const id = el.dataset.srcOpen; openSource(id, S.sel && S.sel.d === id ? S.srcFocus : []); return; }
  if ((el = t.closest('[data-open]'))) { const [f, d] = el.dataset.open.split('|'); openCell(f, d, 'detail', true); return; }
  if ((el = t.closest('[data-switch]'))) { openCell(S.sel.f, el.dataset.switch, S.dtab); return; }
  if ((el = t.closest('[data-nav]'))) {
    const n = el.dataset.nav;
    if (n === 'close') closeDrawer(); else moveFeature(n === 'next' ? 1 : -1);
    return;
  }
  if ((el = t.closest('[data-dtab]'))) { if (!el.disabled) { S.dtab = el.dataset.dtab; renderDrawer(); } return; }
  if ((el = t.closest('[data-srcdoc]'))) {
    S.src = el.dataset.srcdoc;
    S.srcFocus = S.sel && S.sel.d === S.src ? ((cell(S.sel.f, S.src) || {}).paras || []) : [];
    renderDrawer();
    return;
  }
  if ((el = t.closest('[data-ctx]'))) { S.ctxOpen.add(el.dataset.ctx); renderSrcList(false); return; }
  if ((el = t.closest('td.ev, .heat, button.sq[data-f]'))) { openCell(el.dataset.f, el.dataset.d); }
});

document.addEventListener('input', e => {
  if (e.target.id === 'q') {
    S.q = e.target.value.trim();
    clearTimeout(S.qt);
    S.qt = setTimeout(() => { renderFilters(); renderView(); }, 120);
  } else if (e.target.id === 'src-q') {
    S.srcQ = e.target.value.trim();
    renderSrcList(false);
  }
});

const cbar = $('#cbar');
cbar.addEventListener('mouseover', e => { const el = e.target.closest('[data-concept]'); if (el) setFocus(el.dataset.concept); });
cbar.addEventListener('mouseout', e => { if (e.target.closest('[data-concept]')) setFocus(S.pinned ? S.concept : null); });

const pop = $('#pop');
$('#view').addEventListener('mouseover', e => {
  const el = e.target.closest('.same');
  if (!el) return;
  const [f, d] = el.dataset.pop.split('|');
  const c = cell(f, d);
  if (!c) return;
  pop.innerHTML = `<div class="ph">${f} × ${d} · ${esc(c.cite)}</div>${paint(c.clip || c.quote, 'evidence', { cov: c.cov })}`;
  pop.hidden = false;
  const r = el.getBoundingClientRect();
  const w = Math.min(440, window.innerWidth - 24);
  pop.style.left = Math.max(12, Math.min(r.left, window.innerWidth - w - 12)) + 'px';
  const below = r.bottom + 8;
  pop.style.top = (below + pop.offsetHeight > window.innerHeight ? Math.max(12, r.top - pop.offsetHeight - 8) : below) + 'px';
});
$('#view').addEventListener('mouseout', e => { if (e.target.closest('.same')) pop.hidden = true; });

document.addEventListener('keydown', e => {
  const t = e.target;
  const typing = t.matches && t.matches('input, textarea');
  if (e.key === '/' && !typing) { e.preventDefault(); $('#q').focus(); $('#q').select(); return; }
  if (e.key === 'Escape') {
    if (typing) { t.blur(); return; }
    if ($('#help')) { $('#help').remove(); return; }
    if ($('#drawer').classList.contains('open')) closeDrawer();
    return;
  }
  if (typing || e.ctrlKey || e.metaKey || e.altKey) return;
  if (e.key === '?') { toggleHelp(); return; }
  if (e.key === 'Enter' && t.matches && t.matches('td.ev, .heat')) { openCell(t.dataset.f, t.dataset.d); return; }
  const k = e.key.toLowerCase();
  if (!S.sel && (k === 'j' || k === 'k')) {
    const first = allFids.find(rowPass);
    const d = visDocs()[0];
    if (first && d) openCell(first, d.id, 'detail', true);
    return;
  }
  if (!S.sel) return;
  if (k === 'j' || e.key === 'ArrowDown') { e.preventDefault(); moveFeature(1); }
  else if (k === 'k' || e.key === 'ArrowUp') { e.preventDefault(); moveFeature(-1); }
  else if (e.key === 'ArrowLeft' || k === 'h') { e.preventDefault(); switchDoc(-1); }
  else if (e.key === 'ArrowRight' || k === 'l') { e.preventDefault(); switchDoc(1); }
});

let scrollTick = false;
window.addEventListener('scroll', () => {
  if (scrollTick) return;
  scrollTick = true;
  requestAnimationFrame(() => { syncRail(); scrollTick = false; });
}, { passive: true });

$('#btn-theme').addEventListener('click', cycleTheme);
$('#btn-rail').addEventListener('click', () => {
  if (window.innerWidth <= 1180) document.body.classList.toggle('rail-on');
  else { document.body.classList.toggle('rail-off'); store.set('railOff', document.body.classList.contains('rail-off')); }
});

/* ---------- 启动 ---------- */

$('#concept-css').textContent = D.concepts.map(c => `[data-c="${c.id}"]{--c-bg:#${c.bg};--c-fg:#${c.fg}}`).join('\n');
if (store.get('railOff', false)) document.body.classList.add('rail-off');
if (!VIEW_IDS.includes(S.view)) S.view = 'chart';
themeIcon();
renderHead();
renderSummary();
renderRail();
render();
$('#app').hidden = false;

const m = /^#(.+)-(\w+)$/.exec(location.hash);
if (m && docById[m[2]]) {
  const id = allFids.find(fid => fid === m[1] || encodeURI(fid) === m[1]);
  if (id) openCell(id, m[2], 'detail', true);
}
})();
