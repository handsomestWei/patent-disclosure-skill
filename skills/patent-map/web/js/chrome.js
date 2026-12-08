/* 顶栏、提示条、概览、工具栏、领域导航、搜索 */
function renderHead() {
  const d = currentDomain();
  const ps = viewPatents();
  const emb = DATA.embedding || {};
  $("#h-title").innerHTML = `<span class="scene-chip">专利地图</span><span>${esc(d ? d.name : "已入库解读")}</span>${DATA.vault ? `<span class="x mono">${esc(folderName(DATA.vault))}</span>` : ""}`;
  $("#h-meta").innerHTML = DATA.patents.length
    ? [
      `<span>已读 <b>${ps.length}</b> 篇</span>`,
      `<span>领域 ${new Set(ps.map((p) => p.domain || "未分类")).size}${S.domain ? " / " + domainCatalog().length : ""}</span>`,
      `<span>申请人 ${Object.keys(countAssignees(ps)).length} 家</span>`,
      `<span>IPC 小类 ${new Set(ps.flatMap(ipcPrefixesOf).filter((k) => k !== AXIS_OTHER)).size} 个</span>`,
      `<span>地形 ${hasSemantic() ? "语义" : "IPC 簇"}${emb.model ? " · " + esc(String(emb.model).split("/").pop()) : ""}</span>`,
    ].join("")
    : "<span>库里还没有已读解读</span>";
  document.title = `${d ? d.name + " · " : ""}专利地图 · 中国专利.skill`;
}

function renderNotice() {
  $("#notice").innerHTML = `${I.info}<span><b>库内分布图，不是行业全景。</b>高峰只表示已读案子语义相近；空白只表示库里没读到。</span><span class="grow"></span><span class="hint">点山峰或点看详情 · <kbd>1</kbd>–<kbd>5</kbd> 切换图 · <kbd>/</kbd> 搜索</span>`;
}

async function loadGithubMeta() {
  renderRepo("", "");
  try {
    const res = await fetch(`https://api.github.com/repos/${REPO_SLUG}`);
    if (!res.ok) return;
    const data = await res.json();
    renderRepo(formatCount(data.stargazers_count), formatCount(data.forks_count));
  } catch (e) { /* 离线或 GitHub 不可达时仍保留仓库链接 */ }
}

function renderRepo(stars, forks) {
  const base = `https://github.com/${REPO_SLUG}`;
  const box = $("#gh");
  box.innerHTML = `<a class="gh-btn" href="${base}" target="_blank" rel="noopener noreferrer" title="技能仓库">${I.github}<span class="gh-t">GitHub</span></a>`
    + `<a class="gh-btn star" href="${base}/stargazers" target="_blank" rel="noopener noreferrer" title="${stars ? "生成时 star 数，点击前往 Star" : "Star 仓库"}">${I.star}<span>${stars || "Star"}</span></a>`
    + `<a class="gh-btn" href="${base}/fork" target="_blank" rel="noopener noreferrer" title="Fork 仓库">${I.fork}<span>${forks || "Fork"}</span></a>`;
  box.hidden = false;
}

/* ---------- 概览 ---------- */

function sparkSvg(patents) {
  const by = {};
  patents.forEach((p) => { const y = parseInt(yearOf(p), 10); if (Number.isFinite(y)) by[y] = (by[y] || 0) + 1; });
  const years = Object.keys(by).map(Number).sort();
  if (!years.length) return "";
  const all = [];
  for (let y = years[0]; y <= years[years.length - 1]; y++) all.push(y);
  const max = Math.max(...all.map((y) => by[y] || 0), 1);
  const n = all.length;
  const W = 156;
  const H = 44;
  const step = W / n;
  const bw = Math.min(Math.max(step * 0.55, 3), 14);
  const xAt = (i) => i * step + step / 2;
  const labW = 14;
  const gap = 18;
  const box = (i) => {
    if (i === 0) return [0, labW];
    if (i === n - 1) return [W - labW, W];
    const x = xAt(i);
    return [x - labW / 2, x + labW / 2];
  };
  const hits = (a, b) => box(Math.min(a, b))[1] + gap > box(Math.max(a, b))[0];
  const labs = n === 1 ? [0] : [0, n - 1];
  const mid = [];
  for (let i = 1; i < n - 1; i++) mid.push(i);
  mid.sort((a, b) => (by[all[b]] || 0) - (by[all[a]] || 0) || a - b);
  mid.forEach((i) => { if (labs.every((j) => !hits(i, j))) labs.push(i); });
  labs.sort((a, b) => a - b);
  const bars = all.map((y, i) => {
    const v = by[y] || 0;
    const h = v ? Math.max(3, (v / max) * (H - 14)) : 0;
    const show = labs.includes(i);
    const anchor = i === 0 ? "start" : i === n - 1 ? "end" : "middle";
    const tx = i === 0 ? 0.5 : i === n - 1 ? W - 0.5 : xAt(i);
    return `<rect x="${(i * step + (step - bw) / 2).toFixed(1)}" y="${(H - 12 - h).toFixed(1)}" width="${bw.toFixed(1)}" height="${h.toFixed(1)}" rx="1.5" style="fill:var(--accent);opacity:${v ? 1 : 0.18}"/>${show ? `<text x="${tx.toFixed(1)}" y="${H - 1}" text-anchor="${anchor}" style="font-size:9px;fill:var(--ink-3)">${String(y).slice(2)}</text>` : ""}`;
  }).join("");
  return `<svg class="spark" viewBox="0 0 ${W} ${H}" aria-hidden="true">${bars}</svg>`;
}

function summaryHtml() {
  const all = DATA.patents;
  if (!all.length) return "";
  const ps = viewPatents();
  const cats = domainCatalog();
  const show = cats.length > 4 ? cats.slice(0, 3) : cats;
  const rest = cats.slice(show.length);
  const segs = show.map((c) => ({ id: c.id, name: c.name, n: c.count, color: domainVar(c.name) }));
  if (rest.length) segs.push({ id: "", name: `其余 ${rest.length} 个领域`, n: rest.reduce((s, c) => s + c.count, 0), color: "var(--other)" });
  const rows = segs.map((s) => `<${s.id ? "button" : "div"} class="krow${s.id ? (S.domain === s.id ? " on" : "") : " static"}"${s.id ? ` data-domain="${esc(s.id)}"` : ""} title="${esc(s.name)}"><i class="sw" style="background:${s.color}"></i><span class="t">${esc(s.name)}</span><span class="mono">${s.n}</span></${s.id ? "button" : "div"}>`).join("");
  const c1 = `<div class="card"><div class="card-h">库内已读<span class="r">共 ${all.length} 篇</span></div><div class="cov">${ringSvg(segs, { center: all.length, sub: "篇" })}<div class="krows">${rows}</div></div></div>`;

  const asg = countAssignees(ps);
  const top = Object.entries(asg).sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0], "zh")).slice(0, 4);
  const more = Object.keys(asg).length - top.length;
  const rows2 = top.map(([name, n], i) => `<button class="krow" data-asg="${esc(name)}" title="${esc(name)}"><i class="sw" style="background:${catVar(i)}"></i><span class="t">${esc(shortAssignee(name))}</span><span class="mono">${n}</span></button>`).join("")
    + (more > 0 ? `<div class="krow static"><i class="sw" style="background:var(--other)"></i><span class="t">其余 ${more} 家</span><span class="mono">${ps.length - top.reduce((s, r) => s + r[1], 0)}</span></div>` : "");
  const c2 = `<div class="card"><div class="card-h">主要申请人<span class="r"><button class="lnk" data-view="bubble">看四象限${I.ext}</button></span></div><div class="krows">${rows2}</div></div>`;

  const labeled = ps.filter((p) => yearOf(p) !== "未标年");
  const c3 = `<div class="card span-card"><div class="card-h">年份跨度<span class="r">申请日优先，否则公开日</span></div><div class="cov"><div><div class="big">${esc(yearSpanLabel(ps))}</div><div class="muted" style="margin-top:4px">已标年 ${labeled.length} · 未标年 ${ps.length - labeled.length}</div></div>${sparkSvg(labeled)}</div></div>`;

  const emb = DATA.embedding || {};
  const why = ["skipped", "empty", ""].includes(emb.error) ? "" : emb.error;
  const c4 = hasSemantic()
    ? `<div class="card"><div class="card-h">地形依据</div><div class="mode"><span class="mark">${I.check}</span><div><b>语义地形</b><p>${esc(String(emb.model || "bge-small-zh").split("/").pop())} 按解读短文向量摊开，相近的案子会挤成山峰。</p></div></div></div>`
    : `<div class="card"><div class="card-h">地形依据</div><div class="mode warn"><span class="mark">${I.warn}</span><div><b>语义地形未启用，已用 IPC 簇顶上。</b><p>${esc(why || "本次没有计算语义坐标。")}</p></div></div></div>`;
  return c1 + c2 + c3 + c4;
}

function renderSummary() {
  $("#summary").innerHTML = summaryHtml();
}

/* ---------- 工具栏 ---------- */

function segHtml(items) {
  return `<div class="seg">${items.map((x) => `<button type="button" class="${x.on ? "on" : ""}" ${x.attr}${x.title ? ` title="${esc(x.title)}"` : ""}${x.off ? " disabled" : ""}>${x.label}</button>`).join("")}</div>`;
}

function renderTabs() {
  $("#tabs").innerHTML = VIEWS.map((v, i) => `<button class="tab${v.id === S.view ? " on" : ""}" data-view="${v.id}" role="tab">${v.name}<kbd>${i + 1}</kbd></button>`).join("");
}

function renderFilters() {
  let h = "";
  if (S.view === "terrain") {
    h += `<div class="fgroup">${segHtml([
      { on: !active3d(), attr: 'data-mode="2d"', label: "2D 沙盘" },
      { on: active3d(), attr: 'data-mode="3d"', label: "3D 沙盘", off: !(window.Terrain3D && TERRAIN.can3d), title: TERRAIN.can3d ? "拖拽旋转，双击或 " + MOD + " + 滚轮拉近" : "本机没有可用的 WebGL，或 Three.js 未加载" },
    ])}</div>`;
  } else if (S.view === "citation") {
    h += `<div class="fgroup"><button class="chip${S.edges.cite ? " on" : " off"}" data-edge="cite"><i class="ic"></i>文内引证</button><button class="chip${S.edges.near ? " on" : " off"}" data-edge="near"><i class="ic dash"></i>语义近邻</button></div>`;
  } else if (S.view === "matrix") {
    h += `<div class="fgroup">${segHtml([{ on: S.mx === "te", attr: 'data-mx="te"', label: "手段 × 功效" }, { on: S.mx === "ipc", attr: 'data-mx="ipc"', label: "领域 × IPC" }])}</div>`;
  } else if (S.view === "dashboard") {
    h += `<div class="fgroup">${segHtml([{ on: S.dash === "assignee", attr: 'data-dash="assignee"', label: "按申请人" }, { on: S.dash === "domain", attr: 'data-dash="domain"', label: "按领域" }])}</div>`;
  }
  const d = currentDomain();
  if (d) h += `<div class="fgroup"><button class="chip on" data-domain="" title="清除领域筛选">${esc(d.name)} · ${viewPatents().length} 篇 ✕</button></div>`;
  h += `<div class="rcount">${d ? "领域内" : "全部领域"} ${viewPatents().length} 篇</div>`;
  $("#filters").innerHTML = h;
}

/* ---------- 领域导航 ---------- */

function railItemHtml(id, name, n, sub, color) {
  const on = id ? S.domain === id : !S.domain;
  return `<button class="rail-item${on ? " on" : ""}" data-domain="${esc(id)}" title="${esc(name)}"><div class="rl">${id ? `<i class="sw" style="background:${color}"></i>` : '<i class="sw hollow"></i>'}<b>${esc(name)}</b><small>${n}</small></div>${sub ? `<div class="rs">${esc(sub)}</div>` : ""}</button>`;
}

function renderRail() {
  if (!DATA.patents.length) { $("#rail").innerHTML = ""; return; }
  const cats = domainCatalog();
  let h = `<div class="rail-h"><span>领域</span><span>${cats.length} 个</span></div>`;
  h += railItemHtml("", "全部领域", DATA.patents.length, "", "");
  cats.forEach((c) => {
    const ps = DATA.patents.filter((p) => (p.domain_id || "") === c.id || (p.domain || "未分类") === c.name);
    const span = yearSpanLabel(ps);
    const top = ipcTop(ps, 1)[0];
    h += railItemHtml(c.id, c.name, c.count, [span === "—" ? "" : span, top ? top.code : ""].filter(Boolean).join(" · "), domainVar(ps[0] && ps[0].domain));
  });
  h += '<div class="rail-foot">色块 = 领域，各视图同色。<br>点一项只看该领域；地形保留全库做底，领域外的点淡出。</div>';
  $("#rail").innerHTML = h;
}

/* ---------- 搜索 ---------- */

function searchPatents(q) {
  const lq = q.toLowerCase();
  const out = [];
  DATA.patents.forEach((p) => {
    const hay = [p.pub, p.title, p.invention_title, p.one_liner, p.domain, p.ipc, ...(p.ipc_codes || []), ...(p.assignees || []),
      ...(p.terms || []).map(cleanTerm), ...(p.tech_means || []), ...(p.tech_effects || []), ...(p.cited_pubs || [])].join("\n").toLowerCase();
    const i = hay.indexOf(lq);
    if (i >= 0) out.push({ p, i });
  });
  return out.sort((a, b) => a.i - b.i || a.p.pub.localeCompare(b.p.pub)).slice(0, 8).map((x) => x.p);
}

function renderSearch() {
  const pop = $("#search-pop");
  const q = S.q.trim();
  if (!q) { pop.hidden = true; return; }
  const hits = searchPatents(q);
  S.qIx = Math.max(-1, Math.min(S.qIx, hits.length - 1));
  pop.innerHTML = hits.length
    ? hits.map((p, i) => `<button class="sr${i === S.qIx ? " on" : ""}" data-sr="${esc(p.pub)}"><span class="pub">${esc(p.pub)}</span><span class="t">${esc(patentTitle(p))}</span><span class="m"><i class="sw" style="background:${domainVar(p.domain)}"></i>${esc(p.domain || "未分类")}${p.ipc_codes && p.ipc_codes.length ? " · " + esc(p.ipc_codes[0]) : ""}</span></button>`).join("")
      + '<div class="search-foot"><span><kbd>↑</kbd><kbd>↓</kbd> 选择</span><span><kbd>Enter</kbd> 打开</span><span><kbd>Esc</kbd> 关闭</span></div>'
    : `<div class="search-empty">没有匹配「${esc(q)}」的已读专利。</div>`;
  pop.hidden = false;
}
