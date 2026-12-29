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
  const cards = Object.keys(clusters).sort().map((cid) => {
    const rows = clusters[cid].map((p) => `<button type="button" class="lnk" data-pub="${esc(p.pub)}">${esc(p.pub)} · ${esc(p.title || "")}</button>`).join("");
    return `<div class="card"><div class="card-h">特征簇 ${esc(cid)}<span class="r">${clusters[cid].length} 篇</span></div><div class="krows">${rows}</div></div>`;
  }).join("");
  const miss = missing.map((p) => `<button type="button" class="lnk" data-pub="${esc(p.pub)}">${esc(p.pub)} · ${esc(p.title || "")}</button>`).join("") || "<p>没有缺特征清单的已读文献。</p>";
  $("#view").innerHTML = `<div class="features-view"><p class="meta">已关联权要特征 ${featured.length} 篇，缺失 ${missing.length} 篇。缺失者不进入特征相似度。</p>${cards || "<div class='empty'><b>还没有 claim_features.json</b>先在解读或对照表流程里写出特征清单，并放到对应公开号目录。</div>"}<div class="card"><div class="card-h">未关联权要特征<span class="r">${missing.length} 篇</span></div><div class="krows">${miss}</div></div></div>`;
  $("#view").querySelectorAll("[data-pub]").forEach((el) => {
    el.addEventListener("click", () => openPatent(el.getAttribute("data-pub")));
  });
}
