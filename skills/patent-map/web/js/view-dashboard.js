/* 统计仪表盘：按年件数、申请人 / 领域占比、领域与 IPC 分布、库内引证概况 */

/* 色块口径：按第一申请人（前 7 家 + 其他）或按领域 */
function dashGroups(ps) {
  const byDomain = S.dash === "domain";
  const pal = assigneePalette(countAssignees(ps));
  const groups = byDomain ? domainCatalog().filter((c) => ps.some((p) => p.domain === c.name)).map((c) => c.name) : pal.names;
  return {
    byDomain,
    pal,
    groups,
    groupOf: (p) => (byDomain ? p.domain || "未分类" : pal.bucket(firstAssignee(p))),
    colorOf: (g) => (byDomain ? domainVar(g) : pal.colorOf[g] || "var(--other)"),
  };
}

function donutSvg(rows, colorOf, attrs) {
  const size = 156;
  const c = 78;
  const r0 = 50;
  const r1 = 72;
  const total = rows.reduce((s, r) => s + r[1], 0) || 1;
  let ang = -Math.PI / 2;
  const slices = rows.map(([name, n]) => {
    const a1 = ang + (n / total) * Math.PI * 2;
    const el = `<path d="${donutSlice(c, c, r0, r1, ang, a1)}" style="fill:${colorOf(name)};stroke:var(--panel);stroke-width:2" ${attrs(name)} data-tip="pie" data-name="${esc(name)}" data-n="${n}" role="button" tabindex="0"/>`;
    ang = a1;
    return el;
  }).join("");
  return `<svg viewBox="0 0 ${size} ${size}" role="img" aria-label="占比"><circle cx="${c}" cy="${c}" r="${(r0 + r1) / 2}" fill="none" style="stroke:var(--h0)" stroke-width="${r1 - r0}"/>${slices}<text x="${c}" y="${c + 1}" text-anchor="middle" style="font:600 20px var(--font);fill:var(--ink)">${total}</text><text x="${c}" y="${c + 18}" text-anchor="middle" style="font-size:11px;fill:var(--ink-3)">篇</text></svg>`;
}

function renderDashboard() {
  const ps = viewPatents();
  if (!ps.length) {
    $("#view").innerHTML = `<div class="empty"><b>${S.domain ? "该领域还没有已读专利" : "还没有已读专利"}</b>先用通俗解读入库，再回来看统计。</div>`;
    return;
  }
  const G = dashGroups(ps);
  const byYear = {};
  ps.forEach((p) => { (byYear[yearOf(p)] ||= []).push(p); });
  const numYears = Object.keys(byYear).filter((y) => y !== "未标年").sort();
  const ykeys = byYear["未标年"] ? numYears.concat(["未标年"]) : numYears;
  const maxY = Math.max(...ykeys.map((y) => byYear[y].length), 1);
  // 纵轴刻度取整齐的步长
  const yStep = maxY <= 4 ? 1 : maxY <= 8 ? 2 : maxY <= 12 ? 3 : maxY <= 20 ? 5 : Math.ceil(maxY / 20) * 5;
  const yTicks = [];
  for (let t = 0; t < maxY; t += yStep) yTicks.push(t);
  yTicks.push(maxY);
  const tickPct = (yStep / maxY) * 100;
  const yearLabel = (y) => (y === "未标年" ? "未标年" : `${y} 年`);
  const cols = ykeys.map((y) => {
    const items = byYear[y];
    const parts = {};
    items.forEach((p) => { (parts[G.groupOf(p)] ||= []).push(p); });
    const segs = G.groups.filter((g) => parts[g]).map((g) => `<i data-list="seg:${esc(y)}|${esc(g)}" data-tip="seg" data-name="${esc(g)}" data-y="${esc(y)}" data-n="${parts[g].length}" style="height:${(parts[g].length / maxY) * 100}%;background:${G.colorOf(g)}"></i>`).join("");
    return `<div class="bcol" data-list="year:${esc(y)}" data-tip="year" data-y="${esc(y)}" data-n="${items.length}" role="button" tabindex="0"><span class="bn">${items.length}</span><div class="bstack">${segs}</div></div>`;
  }).join("");
  const count = {};
  ps.forEach((p) => { const g = G.groupOf(p); count[g] = (count[g] || 0) + 1; });
  const rows = G.groups.map((g) => [g, count[g] || 0]).filter((r) => r[1]);
  const total = ps.length;
  const legendName = (g) => (g === ASG_OTHER ? `${ASG_OTHER}（${G.pal.rest.length} 家）` : g);
  // 「其他申请人」没有对应的人，不可点
  const attrs = (g) => {
    if (G.byDomain) return `data-domain="${esc((domainCatalog().find((c) => c.name === g) || {}).id || g)}"`;
    return g === ASG_OTHER ? "" : `data-asg="${esc(g)}"`;
  };
  const shortName = (g) => (G.byDomain ? g : shortAssignee(g));
  const legendRows = rows.map(([g, n]) => {
    const tag = attrs(g) ? "button" : "div";
    return `<${tag} class="lrow w4" ${attrs(g)} title="${esc(g)}"><i class="sw" style="background:${G.colorOf(g)}"></i><span class="t">${esc(shortName(g))}</span><span class="mono">${Math.round((n / total) * 100)}%</span><span class="mono">${n}</span></${tag}>`;
  }).join("");
  const barLegend = rows.map(([g, n]) => `<span class="tg" title="${esc(legendName(g))}"><i class="sw" style="background:${G.colorOf(g)}"></i><span class="lt">${esc(shortName(g))}</span> ${n}</span>`).join("");
  const domRows = domainCatalog().filter((c) => ps.some((p) => p.domain === c.name)).map((c) => {
    const n = ps.filter((p) => p.domain === c.name).length;
    return `<button class="hbar" data-domain="${esc(c.id)}" title="只看「${esc(c.name)}」"><span class="hn"><i class="sw" style="background:${domainVar(c.name)}"></i>${esc(c.name)}</span><span class="mono">${n}</span><span class="track"><i style="width:${(n / total) * 100}%;background:${domainVar(c.name)}"></i></span></button>`;
  }).join("");
  const ipcs = ipcTop(ps, 10);
  const ipcMax = Math.max(...ipcs.map((x) => x.n), 1);
  const ipcRows = ipcs.map((x) => `<button class="hbar" data-list="ipc:${esc(x.code)}"><span class="hn"><span class="mono" style="color:var(--ink)">${esc(x.code)}</span><span class="m">${esc(x.zh || "")}</span></span><span class="mono">${x.n}</span><span class="track"><i style="width:${(x.n / ipcMax) * 100}%;background:var(--accent)"></i></span></button>`).join("");
  const cs = citeStats(ps);
  const nearScores = ps.map((p) => ((p.nearest || [])[0] || {}).score).filter((x) => typeof x === "number");
  const avgNear = nearScores.length ? nearScores.reduce((a, b) => a + b, 0) / nearScores.length : 0;

  $("#view").innerHTML = `<div class="kpis">
      <div class="kpi"><b>${ps.length}</b><span>篇已读</span><small>${S.domain ? "当前领域内" : "全库"}</small></div>
      <div class="kpi"><b>${cs.edges.length}</b><span>条库内引证</span><small>两端都已读才算</small></div>
      <div class="kpi"><b>${cs.withCite}</b><span>篇带引证记录</span><small>含库外文献</small></div>
      <div class="kpi"><b>${avgNear ? avgNear.toFixed(2) : "—"}</b><span>最近邻平均相似度</span><small>只说明解读短文像</small></div>
    </div>
    <div class="dash">
      <div class="dcard c8"><div class="card-h">按年件数<span class="r">申请日优先，否则公开日 · 点柱看那一年</span></div>
        <div class="bars-wrap"><div class="yax">${yTicks.map((t) => `<span style="bottom:${(t / maxY) * 100}%">${t}</span>`).join("")}</div>
          <div><div class="bplot" style="--tick:${tickPct.toFixed(3)}%"><div class="bars">${cols}</div></div><div class="xlab">${ykeys.map((y) => `<span>${esc(y)}</span>`).join("")}</div></div></div>
        <div class="chips" style="margin-top:12px">${barLegend}</div></div>
      <div class="dcard c4"><div class="card-h">${G.byDomain ? "领域占比" : "申请人占比"}<span class="r">按第一申请人</span></div><div class="donut-wrap">${donutSvg(rows, G.colorOf, attrs)}<div class="lrows">${legendRows}</div></div></div>
      <div class="dcard c6"><div class="card-h">领域分布<span class="r">点一行只看该领域</span></div><div class="hbars">${domRows}</div></div>
      <div class="dcard c6"><div class="card-h">IPC 小类<span class="r">前 ${ipcs.length} · 点一行看专利</span></div><div class="hbars">${ipcRows || '<div class="muted">还没有 IPC 小类。</div>'}</div></div>
    </div>`;
}

/* 清单类抽屉：某一年、某格色块、某个 IPC 小类 */
function openListKey(key) {
  const i = key.indexOf(":");
  const kind = key.slice(0, i);
  const arg = key.slice(i + 1);
  const all = viewPatents();
  const G = dashGroups(all);
  const sel = { t: "list", id: key, items: () => [] };
  if (kind === "year") {
    Object.assign(sel, { tag: "按年件数", title: arg === "未标年" ? "未标年" : `${arg} 年`, note: "申请日优先，否则公开日。", items: () => all.filter((p) => yearOf(p) === arg) });
  } else if (kind === "seg") {
    const j = arg.indexOf("|");
    const y = arg.slice(0, j);
    const g = arg.slice(j + 1);
    Object.assign(sel, { tag: `年份 × ${G.byDomain ? "领域" : "申请人"}`, title: `${y === "未标年" ? "未标年" : y + " 年"} · ${g}`, note: "申请日优先，否则公开日；申请人按第一申请人。", items: () => all.filter((p) => yearOf(p) === y && G.groupOf(p) === g) });
  } else {
    const sub = ipcPrefix({ ipc_codes: [arg], ipc: arg });
    Object.assign(sel, { tag: "IPC 小类", title: ipcAxisLabel(sub), note: "按每篇记载的 IPC 小类归入；一篇有多个小类会出现在多处。", items: () => all.filter((p) => ipcPrefixesOf(p).includes(sub)) });
  }
  select(sel);
}
