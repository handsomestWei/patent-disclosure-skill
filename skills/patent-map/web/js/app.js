/* 视图调度、悬停提示与高亮、事件、快捷键、明暗、打印、启动 */
function renderView() {
  hideTip();
  S.hover = null;
  if (!DATA.patents.length) {
    $("#view").innerHTML = '<div class="empty"><b>库里还没有已读解读</b>先把案例用「专利解读」读进库，再回来看地图。</div>';
    return;
  }
  ({ terrain: renderTerrain, bubble: renderBubble, citation: renderCitation, matrix: renderMatrix, dashboard: renderDashboard })[S.view]();
  applyCam();
  applyHighlight();
}

function renderChrome() {
  renderHead();
  renderSummary();
  renderTabs();
  renderRail();
}

function renderAll() {
  renderChrome();
  renderView();
  renderFilters();
  if (S.sel) renderDrawer();
}

function setView(v) {
  if (!VIEWS.some((x) => x.id === v)) return;
  const changed = S.view !== v;
  S.view = v;
  store.set("view", v);
  if (changed) resetCam();
  renderTabs();
  renderView();
  renderFilters();
  if (S.sel) renderDrawer();
  // 概览滚出视口后就停在那里，不来回跳
  const sum = $("#summary");
  if (sum) window.scrollTo({ top: Math.min(window.scrollY, sum.offsetTop + sum.offsetHeight - 8) });
}

function setDomain(id) {
  S.domain = id;
  // 选中的专利不在领域里就收起抽屉
  if (S.sel && S.sel.t === "patent" && !viewPatents().some((p) => p.pub === S.sel.id)) closeDrawer();
  renderHead();
  renderSummary();
  renderRail();
  renderView();
  renderFilters();
  if (S.sel) renderDrawer();
}

/* ---------- 悬停高亮 ---------- */

const splitHl = (s) => { const i = s.indexOf(":"); return { t: s.slice(0, i), id: s.slice(i + 1) }; };
const sameHover = (a, b) => (!!a === !!b) && (!a || (a.t === b.t && a.id === b.id));

function related(hv) {
  const H = new Set([hv.id]);
  if (hv.t !== "patent") return H;
  const p = findPub(hv.id);
  if (!p) return H;
  (p.cited_pubs || []).forEach((c) => H.add(c));
  DATA.patents.filter((x) => (x.cited_pubs || []).includes(p.pub)).forEach((x) => H.add(x.pub));
  (p.nearest || []).slice(0, 2).forEach((n) => H.add(n.pub));
  return H;
}

/* 地形：给悬停点和近邻描边并连线；其他图：无关的淡掉 */
function applyHighlight() {
  const svg = $("#chart");
  const view = $("#view");
  if (!svg || !view) return;
  const hv = S.hover;
  const g = $("#hover-g");
  if (g) g.innerHTML = "";
  $$(".src, .nb, .hl", svg).forEach((el) => el.classList.remove("src", "nb", "hl"));
  $$("[data-hl].hl", view).forEach((el) => el.classList.remove("hl"));
  svg.classList.toggle("svg-dim", !!hv && S.view !== "terrain");
  if (!hv) return;
  $$(`[data-hl="${CSS.escape(hv.t + ":" + hv.id)}"]`, view).forEach((el) => el.classList.add("hl"));
  if (S.view !== "terrain") {
    if (hv.t === "cluster") return;
    const H = related(hv);
    $$(".dimmable", svg).forEach((el) => {
      const ids = (el.dataset.ids || el.dataset.pub || el.dataset.asg || "").split(" ");
      if (ids.some((x) => x && H.has(x))) el.classList.add("hl");
    });
    return;
  }
  if (hv.t !== "pub" || !TERRAIN.byPub) return;
  const me = TERRAIN.byPub.get(hv.id);
  if (!me) return;
  const mark = (pub, cls) => $$(`[data-pub="${CSS.escape(pub)}"]`, svg).forEach((el) => el.classList.add(cls));
  mark(hv.id, "src");
  (me.p.nearest || []).forEach((n) => {
    const nb = TERRAIN.byPub.get(n.pub);
    if (!nb || !Number.isFinite(nb.px)) return;
    mark(n.pub, "nb");
    const seg = `x1="${r1(me.px)}" y1="${r1(me.py)}" x2="${r1(nb.px)}" y2="${r1(nb.py)}"`;
    if (g) g.innerHTML += `<line class="edge near" ${seg}/><line class="edge near core" ${seg}/>`;
  });
}

/* ---------- 悬停提示 ---------- */

function tipHtml(el) {
  const t = el.dataset.tip;
  if (t === "pub") {
    const p = findPub(el.dataset.pub);
    if (!p) return "";
    const ipc = (p.ipc_codes || [])[0] || p.ipc || "";
    return `<b><i class="sw" style="background:${domainVar(p.domain)}"></i><span class="mono">${esc(p.pub)}</span></b><div>${esc(patentTitle(p))}</div><div class="m">${esc(p.domain || "未分类")}${ipc ? " · " + esc(ipc) : ""}${p.assignees && p.assignees.length ? " · " + esc(shortAssignee(firstAssignee(p))) : ""}</div>`;
  }
  if (t === "cluster") {
    const cl = (TERRAIN.clusters || []).find((c) => String(c.id) === el.dataset.cluster);
    if (!cl) return "";
    return `<b><i class="sw" style="background:var(--accent)"></i>山峰 ${cl.id + 1} · ${esc(cl.label || "相近解读")}</b><div>${cl.members.length} 篇挤在这一带</div><div class="m">点击看成员</div>`;
  }
  if (t === "ipc") {
    const k = String(el.dataset.cluster || "").replace(/^ipc:/, "");
    return `<b><span class="mono">${esc(k)}</span></b><div>${esc(ipcZhTitle(k) || "未分 IPC")}</div><div class="m">点击看专利</div>`;
  }
  if (t === "asg") {
    const n = viewPatents().filter((p) => firstAssignee(p) === el.dataset.asg).length;
    return `<b>${esc(el.dataset.asg)}</b><div>库内 ${n} 篇</div><div class="m">点击看画像</div>`;
  }
  if (t === "cell") return `<b>${esc(String(el.dataset.cell || "").replace("||", " × "))}</b><div>${esc(el.title)}</div><div class="m">点击看专利</div>`;
  if (t === "year") return `<b>${esc(el.dataset.y === "未标年" ? "未标年" : el.dataset.y + " 年")}</b><div>${esc(el.dataset.n)} 篇</div><div class="m">点击看那一年</div>`;
  if (t === "seg") return `<b><i class="sw" style="background:${el.style.background}"></i>${esc(el.dataset.name)}</b><div>${esc(el.dataset.y === "未标年" ? "未标年" : el.dataset.y + " 年")} · ${esc(el.dataset.n)} 篇</div><div class="m">点击看专利</div>`;
  if (t === "pie") return `<b><i class="sw" style="background:${el.style.fill}"></i>${esc(el.dataset.name)}</b><div>${esc(el.dataset.n)} 篇</div>`;
  return "";
}

function showTip(el, ev) {
  const tip = $("#tip");
  const h = tipHtml(el);
  if (!h) return;
  tip.innerHTML = h;
  tip.hidden = false;
  moveTip(ev);
}

function moveTip(ev) {
  const tip = $("#tip");
  if (!tip || tip.hidden) return;
  const w = tip.offsetWidth;
  const h = tip.offsetHeight;
  let x = ev.clientX + 14;
  let y = ev.clientY + 14;
  if (x + w > window.innerWidth - 8) x = ev.clientX - w - 14;
  if (y + h > window.innerHeight - 8) y = ev.clientY - h - 14;
  tip.style.left = Math.max(8, x) + "px";
  tip.style.top = Math.max(8, y) + "px";
}

function hideTip() {
  const tip = $("#tip");
  if (tip) tip.hidden = true;
}

function onOver(ev) {
  const mk = ev.target.closest && ev.target.closest(".viewport [data-tip]");
  if (mk && !drag) showTip(mk, ev);
  const hl = ev.target.closest && ev.target.closest("[data-hl]");
  const next = mk ? { t: mk.dataset.tip, id: mk.dataset.pub || mk.dataset.asg || mk.dataset.cluster || "" } : hl ? splitHl(hl.dataset.hl) : null;
  if (!sameHover(next, S.hover)) { S.hover = next; applyHighlight(); }
}

function onOut(ev) {
  const el = ev.target.closest && ev.target.closest("[data-tip]");
  if (el && !(ev.relatedTarget && el.contains(ev.relatedTarget))) hideTip();
}

/* ---------- 杂项 ---------- */

function toast(msg) {
  const t = $("#toast");
  t.textContent = msg;
  t.classList.add("show");
  clearTimeout(toast.timer);
  toast.timer = setTimeout(() => t.classList.remove("show"), 1800);
}

function copyText(text, ok) {
  const fallback = () => {
    const ta = document.createElement("textarea");
    ta.value = text;
    ta.style.position = "fixed";
    ta.style.opacity = "0";
    document.body.appendChild(ta);
    ta.select();
    try { document.execCommand("copy"); toast(ok); } catch (e) { toast("复制失败，请手动选择文字"); }
    ta.remove();
  };
  if (navigator.clipboard && window.isSecureContext) navigator.clipboard.writeText(text).then(() => toast(ok), fallback);
  else fallback();
}

function act(name) {
  if (name === "locate" && S.sel && S.sel.t === "patent") focusPatent(S.sel.id);
  else if (name === "copy-patent" && S.sel && S.sel.t === "patent") {
    const p = findPub(S.sel.id);
    if (p) copyText(`${p.pub} ${patentTitle(p)}｜${p.domain || "未分类"}｜${(p.assignees || []).join("、") || "未标申请人"}`, "已复制引用");
  } else if (name === "copy-list") copyText(viewPatents().map((p) => `${p.pub} ${patentTitle(p)}`).join("\n"), `已复制 ${viewPatents().length} 篇清单`);
}

function nav(name) {
  if (name === "close") closeDrawer();
  else if (name === "back") {
    const prev = S.hist.pop();
    if (prev) { S.sel = prev; openDrawer(); }
  } else if (name === "prev") movePatent(-1);
  else if (name === "next") movePatent(1);
}

function themeIcon() {
  const pref = store.get("theme", "auto");
  $("#btn-theme").innerHTML = pref === "dark" ? I.moon : pref === "light" ? I.sun : I.auto;
  $("#btn-theme").title = "明暗：" + ({ auto: "跟随系统", light: "浅色", dark: "深色" }[pref]);
}

function applyTheme() {
  const pref = store.get("theme", "auto");
  const dark = pref === "dark" || (pref === "auto" && window.matchMedia && matchMedia("(prefers-color-scheme: dark)").matches);
  document.documentElement.dataset.theme = dark ? "dark" : "light";
  colorCache = {};
  themeIcon();
  if (DATA.patents.length) renderAll();
}

function cycleTheme() {
  const next = { auto: "light", light: "dark", dark: "auto" }[store.get("theme", "auto")];
  store.set("theme", next);
  applyTheme();
  toast("明暗：" + ({ auto: "跟随系统", light: "浅色", dark: "深色" }[next]));
}

function toggleHelp() {
  const old = $("#help");
  if (old) { old.remove(); return; }
  const keys = [["1 – 5", "切换五种图"], ["/", "搜索专利"], ["J / K 或 ↑ ↓", "抽屉里下一篇 / 上一篇"], ["Esc", "关抽屉、搜索或本面板"], ["Ctrl + 滚轮", "缩放（触控板双指捏合同效）"], ["滚轮", "放大之后继续缩放；缩回最小倍率就照常滚动页面"], ["双击", "放大到那一点"], ["?", "显示或关闭本面板"]]
    .map(([k, v]) => `<span>${k.split(" / ").map((x) => (x.length === 1 ? `<kbd>${x}</kbd>` : esc(x.replace("Ctrl", MOD)))).join(" / ")}</span><span>${v}</span>`).join("");
  const el = document.createElement("div");
  el.className = "modal";
  el.id = "help";
  el.innerHTML = `<div class="card"><h3>快捷键</h3><div class="keys">${keys}</div></div>`;
  el.addEventListener("click", (e) => { if (e.target === el) el.remove(); });
  document.body.appendChild(el);
}

function pickSearch(pub) {
  $("#q").value = "";
  S.q = "";
  S.qIx = -1;
  $("#search-pop").hidden = true;
  document.body.classList.remove("search-open");
  $("#q").blur();
  openPatent(pub, { focus: true });
}

function buildPrint() {
  const ps = viewPatents();
  const d = currentDomain();
  const rows = ps.map((p) => `<tr><td class="mono">${esc(p.pub)}</td><td>${esc(patentTitle(p))}</td><td>${esc(p.domain || "未分类")}</td><td>${esc((p.ipc_codes || []).join(" ") || p.ipc || "—")}</td><td>${esc((p.assignees || []).join("、") || "—")}</td><td>${esc(p.filing_date || p.publication_date || "—")}</td><td>${esc((p.tech_means || []).join("、") || "—")}</td><td>${esc((p.tech_effects || []).join("、") || "—")}</td></tr>`).join("");
  $("#print-root").innerHTML = `<div class="print-head"><h1>专利地图 · 已入库解读${d ? " · " + esc(d.name) : ""}</h1><p>${ps.length} 篇 · 库内分布，不是行业全景 · ${new Date().toLocaleString("zh-CN")}</p></div>
    <table class="p-table"><thead><tr><th>公开号</th><th>名称</th><th>领域</th><th>IPC</th><th>申请人</th><th>日期</th><th>技术手段</th><th>技术功效</th></tr></thead><tbody>${rows}</tbody></table>`;
}

/* ---------- 事件 ---------- */

function bindEvents() {
  const view = $("#view");
  view.addEventListener("mouseover", onOver);
  view.addEventListener("mouseout", onOut);
  document.addEventListener("mousemove", moveTip);

  document.addEventListener("click", (e) => {
    const t = e.target;
    let el;
    if (!(t instanceof Element)) return;
    if (!(t.closest && t.closest(".search")) && !$("#search-pop").hidden) $("#search-pop").hidden = true;
    if ((el = t.closest("[data-view]"))) { setView(el.dataset.view); return; }
    if ((el = t.closest("[data-act]"))) { act(el.dataset.act); return; }
    if ((el = t.closest("[data-zoom]"))) { if (el.dataset.zoom === "fit") resetCam(); else zoomCenter(el.dataset.zoom === "in" ? 1.25 : 1 / 1.25); return; }
    if ((el = t.closest("[data-nav]"))) { nav(el.dataset.nav); return; }
    if ((el = t.closest("[data-sr]"))) { pickSearch(el.dataset.sr); return; }
    if ((el = t.closest("[data-pub-link]"))) { openPatent(el.dataset.pubLink); return; }
    if ((el = t.closest("[data-domain]"))) { setDomain(el.dataset.domain === S.domain ? "" : el.dataset.domain); return; }
    if ((el = t.closest("[data-asg]"))) { select({ t: "applicant", id: el.dataset.asg }); return; }
    if ((el = t.closest("[data-cell]"))) { openCell(el.dataset.cell); return; }
    if ((el = t.closest("[data-list]"))) { openListKey(el.dataset.list); return; }
    if ((el = t.closest("[data-cluster]"))) {
      if (String(el.dataset.cluster).startsWith("ipc:")) openListKey("ipc:" + el.dataset.cluster.slice(4));
      else select({ t: "cluster", id: Number(el.dataset.cluster) });
      return;
    }
    if ((el = t.closest("[data-ax]"))) { const [k, a] = el.dataset.ax.split(":"); S.axes[k] = a; renderView(); renderFilters(); return; }
    if ((el = t.closest("[data-edge]"))) { const k = el.dataset.edge; S.edges[k] = !S.edges[k]; renderView(); renderFilters(); return; }
    if ((el = t.closest("[data-mx]"))) { S.mx = el.dataset.mx; closeDrawer(); renderView(); renderFilters(); return; }
    if ((el = t.closest("[data-dash]"))) { S.dash = el.dataset.dash; renderView(); renderFilters(); return; }
    if ((el = t.closest("[data-mode]"))) { S.mode3d = el.dataset.mode === "3d"; store.set("mode3d", S.mode3d); resetCam(); renderView(); renderFilters(); return; }
    if ((el = t.closest(".viewport [data-pub]"))) { openPatent(el.dataset.pub); }
  });

  const q = $("#q");
  q.addEventListener("input", () => { S.q = q.value; S.qIx = -1; renderSearch(); });
  q.addEventListener("blur", () => {
    setTimeout(() => {
      if ($("#search-pop") && !$("#search-pop").hidden) return;
      document.body.classList.remove("search-open");
    }, 160);
  });
  q.addEventListener("keydown", (e) => {
    const hits = S.q.trim() ? searchPatents(S.q.trim()) : [];
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      if (!hits.length) return;
      e.preventDefault();
      S.qIx = (S.qIx + (e.key === "ArrowDown" ? 1 : -1) + hits.length) % hits.length;
      renderSearch();
      const on = $("#search-pop .sr.on");
      if (on) on.scrollIntoView({ block: "nearest" });
    } else if (e.key === "Enter") {
      const hit = hits[S.qIx >= 0 ? S.qIx : 0];
      if (hit) pickSearch(hit.pub);
    } else if (e.key === "Escape") {
      q.value = ""; S.q = ""; renderSearch();
      document.body.classList.remove("search-open");
      q.blur();
    }
  });

  document.addEventListener("keydown", (e) => {
    const t = e.target;
    const typing = t instanceof Element && t.matches("input, textarea");
    if (e.key === "/" && !typing) {
      e.preventDefault();
      document.body.classList.add("search-open");
      q.focus();
      q.select();
      return;
    }
    if (e.key === "Escape") {
      if ($("#help")) { $("#help").remove(); return; }
      if (typing) { document.body.classList.remove("search-open"); t.blur(); return; }
      if (document.body.classList.contains("rail-on")) { document.body.classList.remove("rail-on"); return; }
      if (S.sel) closeDrawer();
      return;
    }
    if (typing || e.ctrlKey || e.metaKey || e.altKey) return;
    if (e.key === "?") { toggleHelp(); return; }
    if (e.key >= "1" && e.key <= "5") { setView(VIEWS[+e.key - 1].id); return; }
    if ((e.key === "Enter" || e.key === " ") && t instanceof Element && t.matches("[role='button']:not(button)")) {
      e.preventDefault();
      t.dispatchEvent(new MouseEvent("click", { bubbles: true }));
      return;
    }
    if (S.sel && S.sel.t === "patent") {
      const k = e.key.toLowerCase();
      if (k === "j" || e.key === "ArrowDown") { e.preventDefault(); movePatent(1); }
      else if (k === "k" || e.key === "ArrowUp") { e.preventDefault(); movePatent(-1); }
    }
  });

  $("#btn-theme").addEventListener("click", cycleTheme);
  $("#btn-print").addEventListener("click", () => { buildPrint(); window.print(); });
  $("#btn-rail").addEventListener("click", () => {
    if (window.innerWidth <= 1180) document.body.classList.toggle("rail-on");
    else { document.body.classList.toggle("rail-off"); S.railOff = document.body.classList.contains("rail-off"); store.set("railOff", S.railOff); }
  });
  window.addEventListener("beforeprint", buildPrint);
  window.addEventListener("afterprint", () => { $("#print-root").innerHTML = ""; });
  if (window.matchMedia) {
    const mq = matchMedia("(prefers-color-scheme: dark)");
    if (mq.addEventListener) mq.addEventListener("change", () => { if (store.get("theme", "auto") === "auto") applyTheme(); });
  }
  bindCamera();
}

/* ---------- 启动 ---------- */

function loadData(payload, ipc) {
  DATA = payload && typeof payload === "object" ? payload : {};
  if (!Array.isArray(DATA.patents)) DATA.patents = [];
  if (!Array.isArray(DATA.domains)) DATA.domains = [];
  DATA.embedding = DATA.embedding || {};
  DATA.ipc_titles = (ipc && ipc.titles) || {};
  DATA.ipc_version = (ipc && ipc.version) || "";
  buildDomainIndex();
  renderAll();
}

function applyUrlFlags() {
  try {
    const hash = String(location.hash || "").replace(/^#/, "");
    const hp = new URLSearchParams(hash.includes("=") ? hash : "");
    const q = new URLSearchParams(location.search);
    const v = hp.get("v") || q.get("v");
    if (v && VIEWS.some((x) => x.id === v)) { S.view = v; store.set("view", v); }
    const theme = q.get("theme");
    if (theme === "light" || theme === "dark" || theme === "auto") store.set("theme", theme);
  } catch (e) { /* 非法 hash 时忽略 */ }
}

async function boot() {
  applyUrlFlags();
  document.body.classList.toggle("rail-off", !!S.railOff);
  applyTheme();
  renderNotice();
  bindEvents();
  $("#app").hidden = false;
  if (window.__MAP_DEMO__) {
    loadData(window.__MAP_DEMO__.payload, window.__MAP_DEMO__.ipc);
  } else {
    $("#view").innerHTML = '<div class="loading"><span class="spin"></span>正在读取库内解读；第一次要算语义坐标，会慢一些…</div>';
    try {
      const [res, ipcRes] = await Promise.all([fetch("/api/patents"), fetch("/api/ipc-subclasses").catch(() => null)]);
      if (!res.ok) throw new Error(`接口返回 ${res.status}`);
      const ipc = ipcRes && ipcRes.ok ? await ipcRes.json() : {};
      loadData(await res.json(), ipc);
    } catch (e) {
      $("#view").innerHTML = `<div class="empty"><b>读接口失败</b>${esc(e)}</div>`;
    }
  }
  loadGithubMeta();
}

boot();
