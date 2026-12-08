/* 技术功效矩阵：手段 × 功效为主，领域 × IPC 小类兜底；低频标签并入「其他」 */
const MX_TOP = 8;
const MX_MAX_R = 10;
const MX_MAX_C = 12;

function pushCell(cell, key, p) {
  if (!(cell[key] || []).some((x) => x.pub === p.pub)) (cell[key] ||= []).push(p);
}

function rankKeys(counts) {
  return Object.keys(counts).sort((a, b) => counts[b] - counts[a] || a.localeCompare(b, "zh"));
}

/* 超过 limit 个标签时，只留前 limit-1 个，其余并入「其他」 */
function lumpKeys(counts, limit) {
  const keys = rankKeys(counts);
  if (keys.length <= limit) {
    const map = {};
    keys.forEach((k) => { map[k] = k; });
    return { keys, map, rest: [] };
  }
  const keep = keys.slice(0, limit - 1);
  const rest = keys.slice(limit - 1);
  const map = {};
  keys.forEach((k) => { map[k] = rest.includes(k) ? AXIS_OTHER : k; });
  return { keys: keep.concat([AXIS_OTHER]), map, rest };
}

function remapCells(cell, rowMap, colMap) {
  const out = {};
  Object.entries(cell).forEach(([k, items]) => {
    const [r, c] = k.split("||");
    items.forEach((p) => pushCell(out, (rowMap[r] || r) + "||" + (colMap[c] || c), p));
  });
  return out;
}

function matrixModel() {
  const patents = viewPatents();
  const byRow = {};
  const byCol = {};
  const cell = {};
  if (S.mx === "te") {
    let labeled = 0;
    patents.forEach((p) => {
      if (p.te_source === "fallback") return;
      const pairs = tePairs(p);
      if (!pairs.length) return;
      labeled += 1;
      pairs.forEach((me) => {
        const a = cleanTeLabel(me.mean);
        const b = cleanTeLabel(me.effect);
        if (!a || !b) return;
        byRow[a] = (byRow[a] || 0) + 1;
        byCol[b] = (byCol[b] || 0) + 1;
        pushCell(cell, a + "||" + b, p);
      });
    });
    const lr = lumpKeys(byRow, MX_TOP);
    const lc = lumpKeys(byCol, MX_TOP);
    return { patents, rows: lr.keys, cols: lc.keys, cell: remapCells(cell, lr.map, lc.map), rowName: "技术手段", colName: "技术功效", restR: lr.rest, restC: lc.rest, unlabeled: patents.length - labeled, mode: "te" };
  }
  patents.forEach((p) => {
    const d = p.domain || "未分类";
    ipcPrefixesOf(p).forEach((k) => {
      byRow[d] = (byRow[d] || 0) + 1;
      byCol[k] = (byCol[k] || 0) + 1;
      pushCell(cell, d + "||" + k, p);
    });
  });
  const lr = lumpKeys(byRow, MX_MAX_R);
  const lc = lumpKeys(byCol, MX_MAX_C);
  return { patents, rows: lr.keys, cols: lc.keys, cell: remapCells(cell, lr.map, lc.map), rowName: "领域", colName: "IPC 小类", restR: lr.rest, restC: lc.rest, unlabeled: 0, mode: "ipc" };
}

function renderMatrix() {
  const m = matrixModel();
  if (!m.patents.length) {
    $("#view").innerHTML = `<div class="empty"><b>${S.domain ? "该领域还没有已读专利" : "还没有已读专利"}</b>${S.mx === "te" ? "入库解读笔记后，这里按手段 → 功效摊开。" : ""}</div>`;
    return;
  }
  if (!m.rows.length || !m.cols.length) {
    $("#view").innerHTML = `<div class="empty"><b>${S.mx === "te" ? "还没有写成短标签的技术功效" : "还没有能摊开的 IPC / 领域"}</b>${S.mx === "te" ? `${m.unlabeled} 篇笔记没有短标签，可以切到「领域 × IPC」看分布。` : ""}</div>`;
    return;
  }
  const max = Math.max(...Object.values(m.cell).map((v) => v.length), 1);
  // 件数分五档上色；只有一档时也落在第 3 档，不显得像空格
  const step = (n) => (n <= 0 ? 0 : max <= 1 ? 3 : Math.min(5, 1 + Math.floor(((n - 1) / (max - 1)) * 4.999)));
  const colHead = (c) => {
    if (m.mode === "ipc") {
      const zh = ipcZhTitle(c);
      return `<th title="${esc(ipcAxisLabel(c))}">${esc(c)}${zh ? `<span class="lbl" style="font-weight:400;color:var(--ink-3)">${esc(shortLabel(zh, 9))}</span>` : ""}</th>`;
    }
    return `<th title="${esc(c)}"><span class="lbl">${esc(c)}</span></th>`;
  };
  const rowTot = {};
  const colTot = {};
  Object.entries(m.cell).forEach(([k, items]) => {
    const [r, c] = k.split("||");
    rowTot[r] = (rowTot[r] || 0) + items.length;
    colTot[c] = (colTot[c] || 0) + items.length;
  });
  const body = m.rows.map((r) => `<tr><th class="rh" title="${esc(r)}">${esc(shortLabel(r, 10))}</th>${m.cols.map((c) => {
    const n = (m.cell[r + "||" + c] || []).length;
    if (!n) return '<td><div class="mcell e">·</div></td>';
    return `<td><button class="mcell h${step(n)}" data-cell="${esc(r + "||" + c)}" data-tip="cell" title="${esc(`${r} × ${c} · ${n} 篇`)}"><span class="n">${n}</span><span class="c">篇</span></button></td>`;
  }).join("")}<td class="tot">${rowTot[r] || 0}</td></tr>`).join("");
  const head = `<tr><th class="corner">${esc(m.rowName)} ＼ ${esc(m.colName)}</th>${m.cols.map(colHead).join("")}<th class="tot">合计</th></tr>`;
  const foot = `<tr><th class="rh" style="font-weight:500;color:var(--ink-3)">合计</th>${m.cols.map((c) => `<td class="tot">${colTot[c] || 0}</td>`).join("")}<td class="tot"></td></tr>`;

  const scale = [1, 2, 3, 4, 5].map((i) => `<i style="background:var(--h${i})"></i>`).join("");
  const restN = m.restR.length + m.restC.length;
  $("#view").innerHTML = `<div class="mx-wrap">
    <div class="mx-card"><div class="card-h">${m.mode === "te" ? "技术手段 × 技术功效" : "领域 × IPC 小类"}<span class="r">${m.patents.length} 篇</span></div>
      <table class="mx"><thead>${head}</thead><tbody>${body}${foot}</tbody></table></div>
    <div class="side">
      <div class="card"><div class="card-h">读图说明</div><div class="prose">
        <p>格子里是<b>落在这一格的已读专利篇数</b>，颜色越深越多。点格子看是哪几篇。</p>
        ${m.mode === "te"
          ? `<p>只收笔记里写成<b>短标签</b>的「手段 → 功效」${m.unlabeled ? `；另有 ${m.unlabeled} 篇没有短标签，不在表里` : ""}。</p>`
          : "<p>按每篇的 IPC 小类 × 领域归格；一篇有多个小类会落在多格，合计会大于篇数。</p>"}
        ${restN ? `<p>低频标签已并入「其他」（行 ${m.restR.length} 个，列 ${m.restC.length} 个）。</p>` : ""}
        <p><b>空白只表示库里没读到，不是机会区。</b></p></div></div>
      <div class="card"><div class="card-h">篇数</div><div style="display:flex;align-items:center;gap:8px"><span class="mono muted">1</span><span class="scale">${scale}</span><span class="mono muted">${max}</span></div></div>
    </div></div>`;
}

function openCell(key) {
  const m = matrixModel();
  const items = m.cell[key] || [];
  const [r, c] = key.split("||");
  select({
    t: "list",
    id: "mx:" + key,
    tag: `${m.rowName} × ${m.colName}`,
    title: `${r} × ${c}`,
    note: m.mode === "te" ? "只统计笔记里写成短标签的手段 → 功效。" : "按每篇的 IPC 小类 × 领域归格，一篇有多个小类会落在多格。",
    items: () => items,
  });
}
