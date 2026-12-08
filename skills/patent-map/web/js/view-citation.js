/* 引证网络：实线是文内引证（两边都已读），虚线是语义近邻 */
function renderCitation() {
  const patents = viewPatents();
  const svg = stageShell({ title: "引证网络", sub: "实线 = 文内引证（两边都已读）· 虚线 = 语义近邻 · 点大小 = 连线多少" });
  const vp = $("#viewport");
  const W = vp.clientWidth;
  const H = vp.clientHeight;
  onCamChange = null;
  vp.classList.remove("scope");
  if (!patents.length) {
    emptyPlot(svg, W, H, S.domain ? "该领域还没有已读专利。" : "还没有已读专利。");
    $("#legend").innerHTML = "";
    $("#side").innerHTML = "";
    return;
  }
  const x0 = 104;
  const y0 = 66;
  const x1 = W - 104;
  const y1 = H - 80;
  const perRow = Math.max(1, Math.round(Math.sqrt((patents.length * (x1 - x0)) / Math.max(y1 - y0, 80))));
  const nodes = patents.map((p, i) => {
    const xy = hasSemantic()
      ? mapPoint(p, x1 - x0, y1 - y0, 40)
      : { x: ((i % perRow) + 0.5) * ((x1 - x0) / perRow), y: (Math.floor(i / perRow) + 0.5) * ((y1 - y0) / Math.ceil(patents.length / perRow)) };
    return { pub: p.pub, x: xy.x + x0, y: xy.y + y0, r: 12, p, deg: 0 };
  });
  packBubbles(nodes, x0, y0, x1, y1, 14);
  fitNodesToBox(nodes, x0, y0, x1, y1);
  packBubbles(nodes, x0, y0, x1, y1, 12);
  const byPub = new Map(nodes.map((n) => [n.pub, n]));
  const key = (a, b) => [a, b].sort().join("|");
  const seen = new Set();
  const cite = [];
  const near = [];
  // 引证优先：同一条连线既是引证又是近邻时，只画实线
  patents.forEach((p) => (p.cited_pubs || []).forEach((c) => {
    if (byPub.has(c) && c !== p.pub && !seen.has(key(p.pub, c))) { seen.add(key(p.pub, c)); cite.push([p.pub, c]); }
  }));
  patents.forEach((p) => (p.nearest || []).slice(0, 2).forEach((n) => {
    if (byPub.has(n.pub) && n.pub !== p.pub && !seen.has(key(p.pub, n.pub))) { seen.add(key(p.pub, n.pub)); near.push([p.pub, n.pub]); }
  }));
  const deg = {};
  const bump = (list) => list.forEach(([a, b]) => { deg[a] = (deg[a] || 0) + 1; deg[b] = (deg[b] || 0) + 1; });
  if (S.edges.cite) bump(cite);
  if (S.edges.near) bump(near);
  nodes.forEach((n) => { n.deg = deg[n.pub] || 0; n.r = 11 + Math.min(n.deg, 6) * 1.3; });
  // 纸面比节点区大一圈，给公开号留位置
  const px0 = x0 - 64;
  const py0 = y0 - 44;
  const pw = x1 - x0 + 128;
  const ph = y1 - y0 + 92;
  // 公开号优先放点下面，挤不下再换边
  const lab = {};
  placeLabels(
    nodes.map((n) => ({ ...n, w: textWidth(n.pub, 11) + 6, h: 14, order: [3, 0, 1, 2], bx0: px0 + 8, by0: py0 + 8, bx1: px0 + pw - 8, by1: py0 + ph - 8 })),
    nodes.map((n) => ({ x: n.x - n.r - 2, y: n.y - n.r - 2, w: 2 * n.r + 4, h: 2 * n.r + 4 })),
  ).forEach((p, i) => { if (p) lab[nodes[i].pub] = { ...p, w: textWidth(nodes[i].pub, 11) + 6 }; });

  const parts = [paperDefs()];
  parts.push(`<rect class="plot" x="${px0}" y="${py0}" width="${pw}" height="${ph}" rx="12"/>`);
  parts.push(`<rect x="${px0}" y="${py0}" width="${pw}" height="${ph}" rx="12" style="fill:url(#paper-dots)"/>`);
  const cx = (x0 + x1) / 2;
  const cy = (y0 + y1) / 2;
  const maxR = Math.hypot(x1 - x0, y1 - y0) / 2;
  for (let i = 1; i <= 3; i++) parts.push(`<circle cx="${cx}" cy="${cy}" r="${r1((maxR * i) / 3.2)}" style="fill:none;stroke:var(--plot-ring);stroke-width:1"/>`);
  const line = ([a, b], cls) => {
    const na = byPub.get(a);
    const nb = byPub.get(b);
    return `<line class="edge dimmable ${cls}" data-ids="${esc(a)} ${esc(b)}" x1="${r1(na.x)}" y1="${r1(na.y)}" x2="${r1(nb.x)}" y2="${r1(nb.y)}"/>`;
  };
  if (S.edges.near) near.forEach((e) => parts.push(line(e, "near")));
  if (S.edges.cite) cite.forEach((e) => parts.push(line(e, "cite")));
  nodes.forEach((n) => {
    const sel = S.sel && S.sel.t === "patent" && S.sel.id === n.pub;
    parts.push(`<g class="g-mark dimmable" data-pub="${esc(n.pub)}" data-tip="pub" data-ids="${esc(n.pub)}" role="button" tabindex="0">`);
    if (sel) parts.push(`<circle cx="${r1(n.x)}" cy="${r1(n.y)}" r="${r1(n.r + 5)}" style="fill:var(--focus);fill-opacity:.12;stroke:var(--focus);stroke-width:1.8"/>`);
    parts.push(`<circle class="mark-dot" cx="${r1(n.x)}" cy="${r1(n.y)}" r="${r1(n.r)}" style="fill:${domainVar(n.p.domain)};stroke:var(--panel);stroke-width:2"/>`);
    const lb = lab[n.pub];
    parts.push((lb ? `<text class="n-label pub" x="${r1(lb.x + lb.w / 2)}" y="${r1(lb.y + 11)}" text-anchor="middle">${esc(n.pub)}</text>` : "") + "</g>");
  });
  svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
  svg.setAttribute("preserveAspectRatio", "none");
  svg.innerHTML = parts.join("");

  const isolated = nodes.filter((n) => !n.deg).length;
  $("#legend").innerHTML = `<span><i class="line"></i>文内引证 ${cite.length} 条</span><span><i class="dash"></i>语义近邻 ${near.length} 条</span><span><i class="pt"></i>点 = 已读专利，颜色 = 领域</span>`;
  const sorted = nodes.slice().sort((a, b) => b.deg - a.deg || a.pub.localeCompare(b.pub));
  $("#side").innerHTML = `<div class="card"><div class="card-h">连通情况<span class="r">${isolated ? `${isolated} 篇孤立` : ""}</span></div><div class="prose"><p>文内引证 <b>${cite.length}</b> 条，语义近邻 <b>${near.length}</b> 条。</p><p>只有<b>两端都已读</b>的引证才画得出来；库外文献只在详情里列公开号。</p></div></div>`
    + `<div class="card"><div class="card-h">专利<span class="r">按连线多少排</span></div><div class="lrows">${sorted.map((n) => `<button class="lrow" data-pub-link="${esc(n.pub)}" data-hl="pub:${esc(n.pub)}"><i class="sw" style="background:${domainVar(n.p.domain)}"></i><span class="t"><span class="mono">${esc(n.pub)}</span> ${esc(shortLabel(plainText(patentTitle(n.p)), 22))}</span><span class="mono">${n.deg || ""}</span></button>`).join("")}</div></div>`
    + '<div class="card"><div class="card-h">读图说明</div><div class="prose"><p>点的位置沿用语义地形；<b>实线</b>是正文里引到的、库里也读过的专利，<b>虚线</b>是解读短文最相像的近邻。</p><p>悬停一个点，只亮它和它连着的线。邻近和引证都<b>不是侵权、无效或 FTO 结论</b>。</p></div></div>';
}
