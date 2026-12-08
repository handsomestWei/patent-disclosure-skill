/* 申请人四象限：每位第一申请人一个泡，按中位数切四块 */
function renderBubble() {
  const patents = viewPatents();
  const pick = (k) => `<div class="fgroup"><span class="lbl mono">${k.toUpperCase()}</span>${segHtml(AXIS_KEYS.map((a) => ({ on: S.axes[k] === a, attr: `data-ax="${k}:${a}"`, label: AXES[a].short, title: AXES[a].axis })))}</div>`;
  const svg = stageShell({ title: "申请人四象限", tools: pick("x") + pick("y") });
  const vp = $("#viewport");
  const W = vp.clientWidth;
  const H = vp.clientHeight;
  onCamChange = null;
  vp.classList.remove("scope");
  const by = {};
  patents.forEach((p) => {
    const a = firstAssignee(p);
    const row = (by[a] ||= { name: a, n: 0, ipc: new Set(), terms: new Set(), links: 0, year: 0, dom: {} });
    row.n += 1;
    (p.ipc_codes || []).forEach((c) => row.ipc.add(ipcPrefix({ ipc_codes: [c], ipc: c })));
    if (!p.ipc_codes || !p.ipc_codes.length) row.ipc.add(ipcPrefix(p));
    (p.terms || []).forEach((t) => row.terms.add(t));
    row.links += patentLinks(p);
    row.year = Math.max(row.year, patentYear(p));
    const d = p.domain || "未分类";
    row.dom[d] = (row.dom[d] || 0) + 1;
  });
  const rows = Object.values(by).map((r) => ({
    ...r,
    ipcN: r.ipc.size,
    terms: r.terms.size,
    main: Object.entries(r.dom).sort((a, b) => b[1] - a[1])[0][0],
  }));
  if (!rows.length) {
    emptyPlot(svg, W, H, S.domain ? "该领域还没有已读专利。" : "还没有已读专利。");
    $("#legend").innerHTML = "";
    $("#side").innerHTML = "";
    return;
  }
  const auto = pickBubbleAxes(rows);
  if (!AXES[S.axes.x]) S.axes.x = auto.x;
  if (!AXES[S.axes.y] || S.axes.y === S.axes.x) S.axes.y = auto.y;
  const X = S.axes.x;
  const Y = S.axes.y;
  const xv = (r) => r[X];
  const yv = (r) => r[Y];
  const minX = Math.min(...rows.map(xv));
  const maxX = Math.max(...rows.map(xv));
  const minY = Math.min(...rows.map(yv));
  const maxY = Math.max(...rows.map(yv));
  const medX = medianOr(rows.map(xv), X === "year");
  const medY = median(rows.map(yv));
  const maxN = Math.max(...rows.map((r) => r.n), 1);
  const x0 = 30;
  const y0 = 46;
  const x1 = W - 30;
  const y1 = H - 68;
  const px = (v) => scaleAxis(v, minX, maxX, x0 + 46, x1 - 46);
  const py = (v) => scaleAxis(v, minY, maxY, y1 - 46, y0 + 46);
  const midX = px(medX);
  const midY = py(medY);

  const parts = [paperDefs()];
  const w = x1 - x0;
  const h = y1 - y0;
  const quads = [
    { x: midX, y: y0, w: x1 - midX, h: midY - y0, bg: "var(--q1-bg)", fg: "var(--q1)", tag: `${AXES[X].high} · ${AXES[Y].high}`, tx: x1 - 14, anchor: "end", ty: y0 + 22 },
    { x: x0, y: y0, w: midX - x0, h: midY - y0, bg: "var(--q2-bg)", fg: "var(--q2)", tag: `${AXES[X].low} · ${AXES[Y].high}`, tx: x0 + 14, anchor: "start", ty: y0 + 22 },
    { x: x0, y: midY, w: midX - x0, h: y1 - midY, bg: "var(--q3-bg)", fg: "var(--q3)", tag: `${AXES[X].low} · ${AXES[Y].low}`, tx: x0 + 14, anchor: "start", ty: y1 - 14 },
    { x: midX, y: midY, w: x1 - midX, h: y1 - midY, bg: "var(--q4-bg)", fg: "var(--q4)", tag: `${AXES[X].high} · ${AXES[Y].low}`, tx: x1 - 14, anchor: "end", ty: y1 - 14 },
  ];
  parts.push(`<rect class="plot" x="${x0}" y="${y0}" width="${w}" height="${h}" rx="10"/>`);
  parts.push(`<rect x="${x0}" y="${y0}" width="${w}" height="${h}" rx="10" style="fill:url(#paper-dots)"/>`);
  quads.forEach((q) => { if (q.w > 0 && q.h > 0) parts.push(`<rect x="${r1(q.x)}" y="${r1(q.y)}" width="${r1(q.w)}" height="${r1(q.h)}" style="fill:${q.bg}"/>`); });
  parts.push(`<rect class="plot-edge" x="${x0}" y="${y0}" width="${w}" height="${h}" rx="10"/>`);
  [[midX, y0, midX, y1], [x0, midY, x1, midY]].forEach(([a, b, c, d]) => {
    parts.push(`<line x1="${r1(a)}" y1="${r1(b)}" x2="${r1(c)}" y2="${r1(d)}" style="stroke:var(--panel);stroke-width:5"/>`);
    parts.push(`<line x1="${r1(a)}" y1="${r1(b)}" x2="${r1(c)}" y2="${r1(d)}" style="stroke:var(--ink-3);stroke-width:1.4;stroke-dasharray:6 5"/>`);
  });
  quads.forEach((q) => parts.push(`<text class="qtag" x="${r1(q.tx)}" y="${r1(q.ty)}" text-anchor="${q.anchor}" style="fill:${q.fg}">${esc(q.tag)}</text>`));
  parts.push(`<text class="axis" x="${(x0 + x1) / 2}" y="${H - 24}" text-anchor="middle">横轴：<tspan style="fill:var(--ink-2);font-weight:600">${esc(AXES[X].axis)}</tspan>　左 ${esc(AXES[X].low)} → 右 ${esc(AXES[X].high)}</text>`);
  parts.push(`<text class="axis" x="${x0}" y="${y0 - 14}">纵轴：<tspan style="fill:var(--ink-2);font-weight:600">${esc(AXES[Y].axis)}</tspan>　下 ${esc(AXES[Y].low)} · 上 ${esc(AXES[Y].high)}</text>`);

  const base = rows.length > 40 ? 9 : rows.length > 20 ? 12 : 15;
  const nodes = rows.map((r, i) => ({
    ...r,
    r: base + (r.n / maxN) * (base * 0.9),
    x: px(xv(r)) + Math.cos(i * 2.399963) * 5,
    y: py(yv(r)) + Math.sin(i * 2.399963) * 5,
  }));
  // 上下各留一条给四角的标签，泡不压字
  packBubbles(nodes, x0 + 16, y0 + 34, x1 - 16, y1 - 32, 12);
  // 名字直接标在泡旁边，挤不下就不标（侧栏名单里都有）
  const order = nodes.map((_, i) => i).sort((a, b) => nodes[b].n - nodes[a].n);
  const labelOf = {};
  const wOf = nodes.map((n) => textWidth(shortAssignee(n.name), 12.5));
  placeLabels(order.map((i) => ({ ...nodes[i], w: wOf[i], bx0: x0 + 6, by0: y0 + 30, bx1: x1 - 6, by1: y1 - 8 })), nodes.map((n) => ({ x: n.x - n.r - 3, y: n.y - n.r - 3, w: 2 * n.r + 6, h: 2 * n.r + 6 }))).forEach((p, k) => { labelOf[order[k]] = p; });

  nodes.forEach((n, i) => {
    const sel = S.sel && S.sel.t === "applicant" && S.sel.id === n.name;
    parts.push(`<g class="g-mark dimmable" data-asg="${esc(n.name)}" data-tip="asg" role="button" tabindex="0" aria-label="${esc(n.name)}">`);
    if (sel) parts.push(`<circle cx="${r1(n.x)}" cy="${r1(n.y)}" r="${r1(n.r + 5)}" style="fill:var(--focus);fill-opacity:.12;stroke:var(--focus);stroke-width:1.8"/>`);
    parts.push(`<circle class="bubble" cx="${r1(n.x)}" cy="${r1(n.y)}" r="${r1(n.r)}" style="fill:${domainVar(n.main)};stroke:var(--panel);stroke-width:2.4"/>`);
    parts.push(`<text x="${r1(n.x)}" y="${r1(n.y + 4.2)}" text-anchor="middle" style="font:600 11.5px var(--mono);fill:var(--panel);pointer-events:none">${n.n}</text></g>`);
    const lb = labelOf[i];
    // placeLabels 给的是标签框左上角，文字锚点要换算回去
    if (lb) parts.push(`<text class="n-label" x="${r1(lb.x + (lb.ax === "start" ? 0 : lb.ax === "end" ? lb.w : lb.w / 2))}" y="${r1(lb.y + 12)}" text-anchor="${lb.ax}" style="pointer-events:none">${esc(shortAssignee(n.name))}</text>`);
  });
  svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
  svg.setAttribute("preserveAspectRatio", "none");
  svg.innerHTML = parts.join("");

  $("#legend").innerHTML = quads.map((q) => `<span><i style="background:${q.fg};width:9px;height:9px;border-radius:3px"></i>${esc(q.tag)}</span>`).join("") + "<span>虚线十字 = 中位数</span>";
  const sorted = nodes.slice().sort((a, b) => b.n - a.n || a.name.localeCompare(b.name, "zh"));
  $("#side").innerHTML = `<div class="card"><div class="card-h">申请人<span class="r">${sorted.length} 家</span></div><div class="lrows">${sorted.map((n) => `<button class="lrow${S.sel && S.sel.t === "applicant" && S.sel.id === n.name ? " on" : ""}" data-asg="${esc(n.name)}" data-hl="asg:${esc(n.name)}" title="${esc(n.name)}"><i class="sw" style="background:${domainVar(n.main)}"></i><span class="t">${esc(n.name)}</span><span class="mono">${n.n}</span></button>`).join("")}</div></div>`
    + '<div class="card"><div class="card-h">读图说明</div><div class="prose"><p>每位<b>第一申请人</b>一个泡：大小是库内件数，颜色是它主要所在的领域。</p><p>横纵轴都能在工具栏里换；虚线十字是中位数，把人分成四块。</p><p>只统计库里已读的案子，<b>不代表这些申请人的全部专利</b>。</p></div></div>';
}
