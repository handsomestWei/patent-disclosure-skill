/* 舞台相机：拖拽平移、滚轮缩放、3D 旋转；舞台尺寸变化时重画 */
const CAM_MIN = 1;
const CAM_MAX = 5;
const LABEL_K = 1.6; // 放大到这个倍率才给点加公开号标签
let camState = { k: 1, x: 0, y: 0 };
let drag = null;

const clamp = (v, a, b) => Math.max(a, Math.min(b, v));

function active3d() {
  return S.view === "terrain" && S.mode3d && !!(window.Terrain3D && Terrain3D.ready());
}

function applyCam() {
  const cam = $(".cam");
  const vp = $(".viewport");
  if (!cam || !vp) return;
  cam.style.transformOrigin = "0 0";
  cam.style.transform = active3d() ? "none" : `translate(${camState.x}px, ${camState.y}px) scale(${camState.k})`;
  const zoomed = !active3d() && camState.k >= LABEL_K;
  vp.classList.toggle("zoomed", zoomed);
  if (zoomed) {
    // 标签跟着点走，但字不跟着放大
    const inv = (1 / camState.k).toFixed(4);
    $$("g.zl", cam).forEach((g) => g.setAttribute("transform", `translate(${g.dataset.x} ${g.dataset.y}) scale(${inv})`));
  }
  if (typeof onCamChange === "function") onCamChange();
}

function clampCam() {
  const vp = $(".viewport");
  if (!vp) return;
  const w = vp.clientWidth;
  const h = vp.clientHeight;
  camState.x = clamp(camState.x, w - w * camState.k - 80, 80);
  camState.y = clamp(camState.y, h - h * camState.k - 80, 80);
}

function resetCam() {
  camState = { k: 1, x: 0, y: 0 };
  if (window.Terrain3D) Terrain3D.reset();
  applyCam();
}

function zoomAt(mx, my, factor) {
  const nk = clamp(camState.k * factor, CAM_MIN, CAM_MAX);
  if (nk === camState.k) return;
  const nx = (mx - camState.x) / camState.k;
  const ny = (my - camState.y) / camState.k;
  camState = { k: nk, x: mx - nx * nk, y: my - ny * nk };
  clampCam();
  applyCam();
}

/* 把图内坐标 (ux, uy) 居中并放大到 k 倍 */
function focusUser(ux, uy, k) {
  const vp = $(".viewport");
  if (!vp) return;
  const nk = clamp(k, CAM_MIN, CAM_MAX);
  camState = { k: nk, x: vp.clientWidth / 2 - ux * nk, y: vp.clientHeight / 2 - uy * nk };
  clampCam();
  applyCam();
}

function zoomCenter(factor) {
  if (active3d()) {
    Terrain3D.dolly(1 / factor);
    Terrain3D.render();
    syncTerrainSvg();
    return;
  }
  const vp = $(".viewport");
  if (vp) zoomAt(vp.clientWidth / 2, vp.clientHeight / 2, factor);
}

function atMinZoom() {
  return active3d() ? Terrain3D.atMin() : camState.k <= CAM_MIN + 0.001;
}

/* 纯滚轮只在已经放大之后才接手：舞台嵌在长页面里，默认状态下滚轮照常滚页面，不把人困在图里；
   缩回最小倍率就交还页面滚动。Ctrl/⌘+滚轮（触控板双指捏合）随时缩放 */
function onWheel(e) {
  const vp = e.target.closest && e.target.closest(".viewport");
  if (!vp || !e.deltaY) return;
  const mod = e.ctrlKey || e.metaKey;
  if (!mod && atMinZoom()) return;
  e.preventDefault();
  // Firefox 的滚轮按行计，先折成像素
  let dy = e.deltaY;
  if (e.deltaMode === 1) dy *= 16;
  else if (e.deltaMode === 2) dy *= vp.clientHeight;
  // 触控板双指捏合的 deltaY 很小，按指数走才顺
  const k = Math.exp(-clamp(dy, -60, 60) * 0.0032);
  if (active3d()) {
    Terrain3D.dolly(1 / k);
    Terrain3D.render();
    syncTerrainSvg();
    return;
  }
  const r = vp.getBoundingClientRect();
  zoomAt(e.clientX - r.left, e.clientY - r.top, k);
}

let swallowClick = null;

function onDown(e) {
  const vp = e.target.closest && e.target.closest(".viewport");
  if (!vp || (e.button != null && e.button !== 0)) return;
  hideTip();
  if (swallowClick) { $("#view").removeEventListener("click", swallowClick, { capture: true }); swallowClick = null; }
  drag = { id: e.pointerId, sx: e.clientX, sy: e.clientY, lx: e.clientX, ly: e.clientY, x: camState.x, y: camState.y, moved: false };
  vp.classList.add("is-drag");
  try { vp.setPointerCapture(e.pointerId); } catch (err) { /* 少数环境不支持指针捕获 */ }
}

function onMove(e) {
  if (!drag || e.pointerId !== drag.id) return;
  const dx = e.clientX - drag.sx;
  const dy = e.clientY - drag.sy;
  if (!drag.moved && Math.hypot(dx, dy) > 4) drag.moved = true;
  if (!drag.moved) return;
  if (active3d()) {
    Terrain3D.orbit((e.clientX - drag.lx) * 0.008, (e.clientY - drag.ly) * 0.006);
    drag.lx = e.clientX;
    drag.ly = e.clientY;
    Terrain3D.render();
    syncTerrainSvg();
    return;
  }
  camState.x = drag.x + dx;
  camState.y = drag.y + dy;
  clampCam();
  applyCam();
}

function onUp(e) {
  if (!drag || e.pointerId !== drag.id) return;
  const moved = drag.moved;
  drag = null;
  const vp = $(".viewport");
  if (vp) vp.classList.remove("is-drag");
  if (!moved) return;
  // 拖完吞掉紧随的 click，免得误开详情
  swallowClick = (ev) => { ev.stopPropagation(); ev.preventDefault(); };
  $("#view").addEventListener("click", swallowClick, { capture: true, once: true });
}

function onDbl(e) {
  const vp = e.target.closest && e.target.closest(".viewport");
  if (!vp) return;
  e.preventDefault();
  if (active3d()) {
    Terrain3D.dolly(1 / 1.45);
    Terrain3D.render();
    syncTerrainSvg();
    return;
  }
  const r = vp.getBoundingClientRect();
  zoomAt(e.clientX - r.left, e.clientY - r.top, 1.6);
}

function focusPatent(pub) {
  if (S.view !== "terrain" && S.view !== "citation") setView("terrain");
  const svg = $("#chart");
  const el = svg && svg.querySelector(`[data-pub="${pub}"]`);
  if (!el) return;
  if (active3d()) {
    Terrain3D.reset();
    Terrain3D.render();
    syncTerrainSvg();
  }
  const cx = parseFloat(el.getAttribute("cx"));
  const cy = parseFloat(el.getAttribute("cy"));
  if (Number.isFinite(cx) && Number.isFinite(cy)) focusUser(cx, cy, Math.max(1.9, camState.k));
}

function bindCamera() {
  const view = $("#view");
  view.addEventListener("wheel", onWheel, { passive: false });
  view.addEventListener("pointerdown", onDown);
  window.addEventListener("pointermove", onMove);
  window.addEventListener("pointerup", onUp);
  window.addEventListener("pointercancel", onUp);
  view.addEventListener("dblclick", onDbl);
  // 舞台宽高变了（窗口、导航栏、抽屉）就按新尺寸重排
  const ro = new ResizeObserver(() => {
    if (STAGE_VIEWS.has(S.view) && !drag) {
      if (ro.t) return;
      ro.t = requestAnimationFrame(() => { ro.t = 0; if (STAGE_VIEWS.has(S.view) && !drag) renderView(); });
    }
  });
  ro.observe(view);
}
