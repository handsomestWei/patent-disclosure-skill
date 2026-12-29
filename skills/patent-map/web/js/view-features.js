/* 权要特征视角：只聚类已关联 claim_features.json 的文献；缺失者单列 */
function renderFeatures() {
  const patents = viewPatents();
  const featured = patents.filter((p) => p.claim_features_status === "present");
  const missing = patents.filter((p) => p.claim_features_status !== "present");
  const clusters = {};
  featured.forEach((p) => {
    const cid = p.claim_feature_cluster || "cf-0";
    (clusters[cid] ||= []).push(p);
  });
  const row = (p) => `<button type="button" class="lnk" data-note="${esc(p.note_path)}">${esc(p.pub)} · ${esc(p.version || "版本未明")} · ${esc(p.title || "")}</button>`;
  const cards = Object.keys(clusters).sort().map((cid) => {
    const rows = clusters[cid].map(row).join("");
    return `<div class="card"><div class="card-h">特征簇 ${esc(cid)}<span class="r">${clusters[cid].length} 篇</span></div><div class="krows">${rows}</div></div>`;
  }).join("");
  const miss = missing.map(row).join("") || "<p>已读文献均已关联。</p>";
  $("#view").innerHTML = `<div class="features-view"><p class="meta">已关联权要特征 ${featured.length} 篇，未关联 ${missing.length} 篇。仅对同号同版且已核验的权项原文聚类。</p>${cards || "<div class='empty'><b>暂无可用的已核特征</b>请用解读包核验权项并重新入库。</div>"}<div class="card"><div class="card-h">未关联权要特征<span class="r">${missing.length} 篇</span></div><div class="krows">${miss}</div></div></div>`;
  $("#view").querySelectorAll("[data-note]").forEach((el) => {
    el.addEventListener("click", () => {
      const p = patents.find((item) => item.note_path === el.dataset.note);
      if (p) select({ t: "patent", id: p.pub, note: p.note_path });
    });
  });
}
