/* 右侧抽屉：专利 / 山峰 / 申请人 / 矩阵格 / 清单 */
const SCOPE_ZH = { full_text: "全文", claims: "权要", abstract: "摘要" };

function sec(h, body, r) {
  return `<div class="sec"><div class="sec-h">${h}${r ? `<span class="r">${r}</span>` : ""}</div>${body}</div>`;
}

function ipcChip(code) {
  const sub = ipcPrefix({ ipc_codes: [code], ipc: code });
  return `<span class="pill static" title="${esc(ipcAxisLabel(sub))}">${esc(code)}</span>`;
}

/* 库内的公开号可点开；库外的只显示 */
function pubLink(pub) {
  const hit = findPub(pub);
  return hit
    ? `<button class="pill" data-pub-link="${esc(pub)}" title="${esc(patentTitle(hit))}"><i class="sw" style="background:${domainVar(hit.domain)}"></i>${esc(pub)}</button>`
    : `<span class="pill static">${esc(pub)}</span>`;
}

function patentRows(items) {
  return `<div class="lrows">${items.map((p) => {
    const y = yearOf(p);
    return `<button class="lrow" data-pub-link="${esc(p.pub)}"><i class="sw" style="background:${domainVar(p.domain)}"></i><span class="t"><span class="mono">${esc(p.pub)}</span> ${esc(shortLabel(plainText(patentTitle(p)), 30))}</span><span class="mono">${y === "未标年" ? "" : y}</span></button>`;
  }).join("")}</div>`;
}

function obsidianHref(rel) {
  const name = folderName(DATA.vault);
  if (!name || !rel) return "";
  const file = String(rel).replace(/\\/g, "/").replace(/\.md$/i, "");
  return `obsidian://open?vault=${encodeURIComponent(name)}&file=${encodeURIComponent(file)}`;
}

function drawerPatent(p) {
  const d = p.domain || "未分类";
  const year = yearOf(p);
  const kind = patentKind(p.pub);
  const head = `<div class="dr-title"><div class="top"><span class="tg d" style="--d:${domainVar(d)}">${esc(d)}</span>${kind ? `<span class="tg">${esc(kind)}</span>` : ""}${year !== "未标年" ? `<span class="tg">${year}</span>` : ""}${p.te_source === "fallback" ? '<span class="tg o">功效占位</span>' : ""}</div><h2>${esc(patentTitle(p))}</h2><div class="sub">${p.application_number ? `<span class="mono">申请号 ${esc(p.application_number)}</span>` : ""}<span>读入 ${esc(p.read_date || "—")}${p.evidence_scope ? " · " + esc(SCOPE_ZH[p.evidence_scope] || p.evidence_scope) : ""}</span></div></div>`;
  let b = "";
  if (p.one_liner) b += sec("一句话", `<div class="box">${mdInline(p.one_liner)}</div>`);
  const kv = [
    ["公开号", `<span class="mono">${esc(p.pub)}</span>`],
    ...(p.version ? [["文本版本", esc(p.version)]] : []),
    ["日期", `申请 ${esc(p.filing_date || "—")} · 公开 ${esc(p.publication_date || "—")}`],
    ["IPC", (p.ipc_codes || []).map(ipcChip).join(" ") || esc(p.ipc || "—")],
    ["申请人", esc((p.assignees || []).join("、") || "—")],
    ["机构", esc((p.organizations || []).join("、") || "—")],
    ["发明人", esc((p.inventors || []).join("、") || "—")],
  ];
  b += sec("著录", `<dl class="kv">${kv.map(([k, v]) => `<dt>${k}</dt><dd>${v}</dd>`).join("")}</dl>`);
  const pairs = p.te_source === "fallback" ? [] : tePairs(p);
  b += sec(`技术手段 → 功效${pairs.length ? " · " + pairs.length : ""}`, pairs.length
    ? `<div class="te-rows">${pairs.map((me) => `<div class="te"><b>${esc(me.mean)}</b><span class="arr">→</span><span>${esc(me.effect)}</span></div>`).join("")}</div>`
    : `<div class="callout">${I.info}<span>笔记没有写技术功效短标签；矩阵里按「IPC 小类 × 领域」占位。</span></div>`);
  const terms = (p.terms || []).map(cleanTerm).filter(Boolean);
  if (terms.length) b += sec(`术语 · ${terms.length}`, `<div class="chips">${terms.map((t) => `<span class="tg">${esc(t)}</span>`).join("")}</div>`);
  const cited = p.cited_pubs || [];
  const citing = DATA.patents.filter((x) => (x.cited_pubs || []).includes(p.pub));
  const related = (p.related_pubs || []).filter((x) => !cited.includes(x));
  if (cited.length || citing.length || related.length) {
    b += sec(`引证与关联 · ${cited.length + citing.length}`, `<div class="dep-tree">`
      + (citing.length ? `<div class="d"><span class="tg a">被引</span>${citing.map((x) => pubLink(x.pub)).join(" ")}</div>` : "")
      + (cited.length ? `<div class="d"><span class="tg">引用</span>${cited.map(pubLink).join(" ")}</div>` : "")
      + (related.length ? `<div class="d"><span class="tg">关联</span>${related.map(pubLink).join(" ")}</div>` : "")
      + `</div>${cited.concat(related).some((c) => !findPub(c)) ? '<div class="muted" style="margin-top:6px">灰色的公开号不在库里，点不开。</div>' : ""}`);
  }
  const near = p.nearest || [];
  const maxS = Math.max(...near.map((n) => n.score || 0), 0.0001);
  if (near.length) {
    b += sec(`语义近邻 · ${near.length}`, `<div class="dep-tree">${near.map((n) => {
      const hit = findPub(n.pub);
      const w = Math.max(6, Math.round(((n.score || 0) / maxS) * 100));
      return `<div class="d"${hit ? ` data-pub-link="${esc(n.pub)}" role="button" tabindex="0" title="打开 ${esc(n.pub)}"` : ""}>${pubLink(n.pub)}<span class="t">${esc(plainText(hit ? patentTitle(hit) : "不在库里", 40))}</span><span class="bar"><i style="width:${w}%"></i></span><span class="mono muted">${(n.score || 0).toFixed(2)}</span></div>`;
    }).join("")}</div><div class="muted">条越长越相近，只说明两篇解读短文像，不是技术比对结论。</div>`);
  }
  const ob = obsidianHref(p.note_path);
  b += sec("笔记", `<div class="dep-tree"><div class="d">${ob ? `<a class="pl" href="${esc(ob)}">${I.doc}在 Obsidian 中打开</a>` : ""}<span class="t mono" style="white-space:normal;word-break:break-all">${esc(p.note_path || "—")}</span></div></div>`);
  b += `<div class="actions"><button class="btn sm" data-act="locate">${I.target}在图中定位</button><button class="btn sm" data-act="copy-patent">${I.copy}复制引用</button></div>`;
  return { head, body: b };
}

function drawerCluster(cl) {
  const sorted = cl.members.slice().sort((a, b) => (a.x - cl.x) ** 2 + (a.y - cl.y) ** 2 - ((b.x - cl.x) ** 2 + (b.y - cl.y) ** 2));
  const head = `<div class="dr-title"><div class="top"><span class="tg a">山峰 ${cl.id + 1}</span><span class="tg d" style="--d:${domainVar(cl.label)}">${esc(cl.label || "相近解读")}</span><span class="tg">${cl.members.length} 篇</span></div><h2>库里 ${cl.members.length} 件挤在这一带</h2></div>`;
  const dom = {};
  cl.members.forEach((m) => { const k = m.p.domain || "未分类"; dom[k] = (dom[k] || 0) + 1; });
  const body = `<div class="callout info" style="margin-bottom:14px">${I.info}<span>山峰高度 = 解读向量的核密度，只说明库内已读案子语义相近，不是检索热度，也不是行业分布。</span></div>`
    + sec("这一带的领域", `<div class="chips">${Object.entries(dom).sort((a, b) => b[1] - a[1]).map(([k, n]) => `<span class="tg d" style="--d:${domainVar(k)}">${esc(k)} ${n}</span>`).join("")}</div>`)
    + sec("成员 · 按离峰顶远近", patentRows(sorted.map((m) => m.p)));
  return { head, body, list: sorted.map((m) => m.p.pub) };
}

function drawerApplicant(name) {
  const ps = viewPatents().filter((p) => firstAssignee(p) === name);
  const dom = {};
  ps.forEach((p) => { const k = p.domain || "未分类"; dom[k] = (dom[k] || 0) + 1; });
  const by = {};
  ps.forEach((p) => ipcPrefixesOf(p).forEach((k) => { by[k] = (by[k] || 0) + 1; }));
  const ipc = Object.entries(by).filter(([k]) => k !== AXIS_OTHER).sort((a, b) => b[1] - a[1]).slice(0, 8);
  const head = `<div class="dr-title"><div class="top"><span class="tg a">第一申请人</span><span class="tg">${ps.length} 篇</span>${ipcTop(ps, 1)[0] ? `<span class="tg mono">${esc(ipcTop(ps, 1)[0].code)}</span>` : ""}</div><h2>${esc(name)}</h2></div>`;
  const body = sec("库内画像", `<dl class="kv">
      <dt>领域</dt><dd>${Object.entries(dom).sort((a, b) => b[1] - a[1]).map(([k, n]) => `<span class="tg d" style="--d:${domainVar(k)}">${esc(k)} ${n}</span>`).join(" ")}</dd>
      <dt>IPC 小类</dt><dd>${ipc.map(([k, n]) => `<span class="pill static">${esc(k)} × ${n}</span>`).join(" ") || "—"}</dd>
      <dt>年份</dt><dd>${esc(yearSpanLabel(ps))}（申请日优先）</dd>
      <dt>引证记录</dt><dd>${ps.reduce((s, p) => s + (p.cited_pubs || []).length, 0)} 条</dd></dl>`)
    + sec(`已读专利 · ${ps.length}`, patentRows(ps));
  return { head, body, list: ps.map((p) => p.pub) };
}

function drawerList(sel) {
  const items = sel.items();
  const head = `<div class="dr-title"><div class="top"><span class="tg a">${esc(sel.tag)}</span><span class="tg">${items.length} 篇</span></div><h2>${esc(sel.title)}</h2></div>`;
  const body = (sel.note ? `<div class="callout info" style="margin-bottom:14px">${I.info}<span>${esc(sel.note)}</span></div>` : "")
    + sec("已读专利", items.length ? patentRows(items) : '<div class="muted">这一格还没有已读专利。</div>');
  return { head, body, list: items.map((p) => p.pub) };
}

function selectedPatent(sel) {
  return sel.note ? DATA.patents.find((p) => p.note_path === sel.note && p.pub === sel.id) : findPub(sel.id);
}

function renderDrawer() {
  const sel = S.sel;
  if (!sel) return;
  let out = null;
  if (sel.t === "patent") { const p = selectedPatent(sel); if (p) out = drawerPatent(p); }
  else if (sel.t === "cluster") { const cl = (TERRAIN.clusters || []).find((c) => c.id === sel.id); if (cl) out = drawerCluster(cl); }
  else if (sel.t === "applicant") out = drawerApplicant(sel.id);
  else if (sel.t === "list") out = drawerList(sel);
  if (!out) { closeDrawer(); return; }
  if (sel.note) S.list = viewPatents().map((p) => p.note_path);
  else if (out.list) S.list = out.list;
  else if (!S.list.includes(sel.id)) S.list = viewPatents().map((p) => p.pub);
  const ix = S.list.indexOf(sel.note || sel.id);
  $("#dr-head").innerHTML = out.head + `<div class="dr-nav">${S.hist.length ? `<button class="btn icon sm" data-nav="back" title="返回上一个">${I.back}</button>` : ""}<button class="btn icon sm" data-nav="prev" title="上一篇（↑）"${ix > 0 ? "" : " disabled"}>${I.up}</button><button class="btn icon sm" data-nav="next" title="下一篇（↓）"${ix >= 0 && ix < S.list.length - 1 ? "" : " disabled"}>${I.down}</button><button class="btn icon sm" data-nav="close" title="关闭（Esc）">${I.close}</button></div>`;
  $("#dr-body").innerHTML = out.body;
  $("#dr-body").scrollTop = 0;
}

function sameSel(a, b) { return !!a && !!b && a.t === b.t && a.id === b.id && a.note === b.note; }

function select(sel, opts) {
  const o = opts || {};
  if (sameSel(S.sel, sel)) { openDrawer(); return; }
  if (S.sel && !o.replace) S.hist.push(S.sel);
  S.sel = sel;
  if (sel.t === "patent") {
    const p = selectedPatent(sel);
    if (!p) { closeDrawer(); return; }
    // 领域筛选下看不到这一篇：先清筛选
    if (S.domain && !viewPatents().includes(p)) { S.domain = ""; renderChrome(); }
    if (o.list) S.list = o.list;
  }
  openDrawer();
}

function openPatent(pub, opts) {
  const o = opts || {};
  select({ t: "patent", id: pub }, o);
  if (o.focus) focusPatent(pub);
}

function openDrawer() {
  $("#drawer").classList.add("open");
  document.body.classList.add("drawer-open");
  renderView();
  renderDrawer();
}

function closeDrawer() {
  S.sel = null;
  S.hist = [];
  $("#drawer").classList.remove("open");
  document.body.classList.remove("drawer-open");
  renderView();
}

function movePatent(delta) {
  if (!S.sel || S.sel.t !== "patent" || S.list.length < 2) return;
  const i = Math.max(0, S.list.indexOf(S.sel.note || S.sel.id));
  const pub = S.list[(i + delta + S.list.length) % S.list.length];
  if (S.sel.note) {
    const p = viewPatents().find((item) => item.note_path === pub);
    if (p) select({ t: "patent", id: p.pub, note: p.note_path }, { replace: true });
    return;
  }
  if (pub && pub !== S.sel.id) select({ t: "patent", id: pub }, { replace: true });
}
