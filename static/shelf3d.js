// === BUNKURS_3D_PERF_GUARD ===
window.__bunkursCanvases = window.__bunkursCanvases || new Set();
if (typeof THREE !== "undefined" && THREE.WebGLRenderer && !THREE.WebGLRenderer.__bunkursWrapped) {
  const _OrigRenderer = THREE.WebGLRenderer;
  THREE.WebGLRenderer = function(params) {
    const r = new _OrigRenderer(params);
    const maxPR = Math.min(window.devicePixelRatio || 1, 2);
    r.setPixelRatio(maxPR);
    const _origSetPR = r.setPixelRatio.bind(r);
    r.setPixelRatio = (pr) => _origSetPR(Math.min(pr || 1, 2));
    if (r.domElement) __bunkursCanvases.add(r.domElement);
    return r;
  };
  THREE.WebGLRenderer.prototype = _OrigRenderer.prototype;
  THREE.WebGLRenderer.__bunkursWrapped = true;
}

function __bunkurs3dRaf(cb) {
  if (document.hidden) {
    return setTimeout(() => __bunkurs3dRaf(cb), 300);
  }
  let anyVisible = __bunkursCanvases.size === 0;
  for (const c of __bunkursCanvases) {
    if (!document.body.contains(c)) continue;
    const rect = c.getBoundingClientRect();
    if (rect.width > 0 && rect.height > 0 && rect.bottom >= -120 && rect.top <= window.innerHeight + 120) {
      anyVisible = true;
      break;
    }
  }
  if (!anyVisible) {
    return setTimeout(() => __bunkurs3dRaf(cb), 250);
  }
  return window.requestAnimationFrame(cb);
}
// === END BUNKURS_3D_PERF_GUARD ===

(function () {
    function addConfiguratorSnapshotButton() {
        const ctrl = document.querySelector(".pc3d-controls .inline-form");
        if (!ctrl || document.getElementById("pc3d-snap-btn") || !window.Bunkurs3D) return;
        const btn = document.createElement("button");
        btn.type = "button";
        btn.id = "pc3d-snap-btn";
        btn.className = "btn-outline-sm";
        btn.textContent = "Saglabāt 3D bildi";
        btn.addEventListener("click", () => {
            Bunkurs3D.captureCanvasPng("#pc3d-canvas-box", "datoru_bunkurs_3d_komplekts.png");
        });
        ctrl.appendChild(btn);
    }

    function initStore3DShelf() {
        if (typeof THREE === "undefined" || !window.Bunkurs3D) return;
        const grid = document.getElementById("pc-grid");
        if (!grid || document.getElementById("store-3d-shelf-bar")) return;

        const bar = document.createElement("div");
        bar.id = "store-3d-shelf-bar";
        bar.style.cssText = "display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:0.5rem; margin-bottom:0.85rem;";
        bar.innerHTML = `
            <span class="small muted">Skatījuma režīms:</span>
            <button type="button" class="btn-outline-sm" id="toggle-store-3d-shelf">Atvērt 3D Veikala Stendu (360°)</button>
        `;
        grid.parentElement.insertBefore(bar, grid);

        const shelfCard = document.createElement("div");
        shelfCard.id = "store-3d-shelf-card";
        shelfCard.className = "card hidden";
        shelfCard.style.marginBottom = "1rem";
        shelfCard.innerHTML = `
            <div class="pc-top" style="margin-bottom:0.5rem;">
                <div>
                    <strong id="shelf3d-name">Datoru Bunkurs 3D Stends</strong>
                    <span class="price-tag" id="shelf3d-price" style="margin-left:0.5rem;"></span>
                </div>
                <div class="inline-form">
                    <button type="button" class="btn-outline-sm" id="shelf3d-prev">&larr; Iepriekšējā</button>
                    <button type="button" class="btn-outline-sm" id="shelf3d-next">Nākamā &rarr;</button>
                    <button type="button" class="btn-outline-sm" id="shelf3d-detail">Apskatīt detalizēti</button>
                </div>
            </div>
            <div class="pc3d-viewport" id="shelf3d-vp" style="height:270px;">
                <div class="pc3d-hud">
                    <span class="pc3d-pill" id="shelf3d-specs">Velc ar peli 360° &bull; Pārslēdz preces ar pogām</span>
                    <span class="pc3d-pill" id="shelf3d-idx">1 / 1</span>
                </div>
            </div>
        `;
        grid.parentElement.insertBefore(shelfCard, grid);

        let vp = null;
        let meshObj = null;
        let curIndex = 0;

        function renderItem(idx) {
            const list = Array.isArray(window.allPCsCache) ? window.allPCsCache : [];
            if (!list.length || !vp) return;
            curIndex = (idx + list.length) % list.length;
            const pc = list[curIndex];

            document.getElementById("shelf3d-name").textContent = pc.name;
            document.getElementById("shelf3d-price").textContent = `${pc.price} €`;
            document.getElementById("shelf3d-specs").textContent = pc.specs;
            document.getElementById("shelf3d-idx").textContent = `${curIndex + 1} / ${list.length}`;

            if (meshObj) vp.scene.remove(meshObj.root);
            const t = (pc.name + " " + pc.specs).toLowerCase();
            const mType = (t.includes("rtx") || t.includes("gtx") || t.includes("radeon")) && pc.item_type === "Komponente"
                ? "gpu"
                : (t.includes("portatīv") || t.includes("laptop") ? "laptop" : "pc");

            meshObj = Bunkurs3D.buildModel(mType, pc.is_new ? 0x38bdf8 : 0x10b981);
            vp.scene.add(meshObj.root);

            document.getElementById("shelf3d-detail").onclick = () => {
                if (typeof window.openProductDetail === "function") window.openProductDetail(pc.id);
            };
        }

        document.getElementById("toggle-store-3d-shelf").addEventListener("click", (e) => {
            const isHidden = shelfCard.classList.toggle("hidden");
            e.target.textContent = isHidden ? "Atvērt 3D Veikala Stendu (360°)" : "Aizvērt 3D Veikala Stendu";
            if (!isHidden) {
                if (!vp) {
                    vp = Bunkurs3D.createViewport(document.getElementById("shelf3d-vp"), { height: 270, camZ: 5.0 });
                    vp.start((st) => {
                        if (meshObj) {
                            meshObj.fans.forEach((f) => { f.rotation.z += 0.15; });
                            if (st.autoRotate) st.rotY += 0.008;
                            meshObj.root.rotation.y += (st.rotY - meshObj.root.rotation.y) * 0.1;
                            meshObj.root.rotation.x += (st.rotX - meshObj.root.rotation.x) * 0.1;
                        }
                    });
                }
                renderItem(curIndex);
            }
        });

        document.getElementById("shelf3d-prev").addEventListener("click", () => renderItem(curIndex - 1));
        document.getElementById("shelf3d-next").addEventListener("click", () => renderItem(curIndex + 1));
    }

    document.addEventListener("DOMContentLoaded", () => {
        setTimeout(addConfiguratorSnapshotButton, 200);
        initStore3DShelf();
    });
})();
function syncShelfWithPCs() {
  const pcs = window.allPCsCache || [];
  if (!pcs.length) return;
  if (typeof renderShelfItems === "function") renderShelfItems(pcs);
  else if (typeof populateShelf === "function") populateShelf(pcs);
  else if (typeof buildShelf === "function") buildShelf(pcs);
  else if (typeof updateShelf === "function") updateShelf(pcs);
}
window.addEventListener("bunkurs:pcs-updated", syncShelfWithPCs);
document.addEventListener("DOMContentLoaded", syncShelfWithPCs);

