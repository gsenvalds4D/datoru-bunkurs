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
    const TRADE_PRESETS = {
        pc: { label: "Gaming / Darba PC", model: "pc", baseVal: 420 },
        gpu: { label: "Videokarte (RTX / Radeon)", model: "gpu", baseVal: 240 },
        laptop: { label: "Portatīvais dators", model: "laptop", baseVal: 310 }
    };

    const GRADE_MULT = {
        "A+": { factor: 1.15, color: 0x10b981, text: "A+ (Kā jauns, pilna komplektācija)" },
        "A": { factor: 1.00, color: 0x38bdf8, text: "A (Teicams darba stāvoklis)" },
        "B": { factor: 0.78, color: 0xf59e0b, text: "B (Ir vizuāli skrāpējumi / nepieciešama apkope)" }
    };

    function findTradeSection() {
        const panels = document.querySelectorAll(".tab-content, [id^='tab-'], section");
        for (const p of panels) {
            const txt = (p.id + " " + (p.querySelector("h2, h3")?.textContent || "")).toLowerCase();
            if (txt.includes("trade") || txt.includes("maini") || txt.includes("pārdod")) return p;
        }
        return null;
    }

    function initTradeIn3D() {
        if (typeof THREE === "undefined" || !window.Bunkurs3D) return;
        const sec = findTradeSection();
        if (!sec || document.getElementById("tradein-3d-card")) return;

        const card = document.createElement("div");
        card.id = "tradein-3d-card";
        card.className = "card";
        card.style.marginBottom = "1rem";
        card.innerHTML = `
            <div class="pc-top" style="margin-bottom:0.5rem;">
                <strong>3D Trade-In Lāzerskeneris &amp; Ātrā novērtēšana</strong>
                <span class="badge" id="ti-3d-est-badge" style="background:rgba(16,185,129,0.18); color:#10b981;">Aptuv. vērtība: ~420 €</span>
            </div>
            <div class="pc3d-viewport" id="tradein-3d-vp" style="height:230px;">
                <div class="pc3d-hud">
                    <span class="pc3d-pill" id="ti-3d-hud">3D SKENERIS &bull; Izvēlies ierīci un stāvokli zemāk</span>
                </div>
            </div>
            <div class="inline-form" style="margin-top:0.75rem; flex-wrap:wrap;">
                <select id="ti-3d-type" style="flex:1; min-width:170px; margin:0;">
                    <option value="pc">Stacionārais dators (PC)</option>
                    <option value="gpu">Videokarte (GPU)</option>
                    <option value="laptop">Portatīvais dators</option>
                </select>
                <select id="ti-3d-grade" style="flex:1; min-width:170px; margin:0;">
                    <option value="A+">Stāvoklis A+ (Kā jauns)</option>
                    <option value="A" selected>Stāvoklis A (Ļoti labs)</option>
                    <option value="B">Stāvoklis B (Lietojuma pazīmes)</option>
                </select>
                <button type="button" class="btn-outline-sm" id="ti-3d-apply">Ievietot vērtību pieteikumā</button>
            </div>
        `;

        const firstChild = sec.querySelector(".card, form, .grid-2") || sec.firstChild;
        sec.insertBefore(card, firstChild);

        const vpBox = document.getElementById("tradein-3d-vp");
        const vp = Bunkurs3D.createViewport(vpBox, { height: 230, camZ: 5.1, initRotY: 0.5 });

        let currentGroup = null;
        let currentFans = [];

        // Lāzera skenēšanas plakne
        const laserMat = new THREE.MeshBasicMaterial({
            color: 0x38bdf8,
            transparent: true,
            opacity: 0.45,
            side: THREE.DoubleSide
        });
        const laserPlane = new THREE.Mesh(new THREE.PlaneGeometry(3.8, 0.08), laserMat);
        vp.scene.add(laserPlane);

        function rebuildScannerModel() {
            const tKey = document.getElementById("ti-3d-type").value;
            const gKey = document.getElementById("ti-3d-grade").value;
            const preset = TRADE_PRESETS[tKey] || TRADE_PRESETS.pc;
            const grade = GRADE_MULT[gKey] || GRADE_MULT.A;

            if (currentGroup) vp.scene.remove(currentGroup);
            const built = Bunkurs3D.buildModel(preset.model, grade.color);
            currentGroup = built.root;
            currentFans = built.fans;
            vp.scene.add(currentGroup);

            laserMat.color.setHex(grade.color);
            vp.point.color.setHex(grade.color);

            const est = Math.round(preset.baseVal * grade.factor);
            document.getElementById("ti-3d-est-badge").textContent = `Aptuv. vērtība: ~${est} €`;
            document.getElementById("ti-3d-hud").textContent = `SKENĒ: ${preset.label.toUpperCase()} • ${grade.text}`;
            return { preset, grade, est };
        }

        rebuildScannerModel();

        document.getElementById("ti-3d-type").addEventListener("change", rebuildScannerModel);
        document.getElementById("ti-3d-grade").addEventListener("change", rebuildScannerModel);

        document.getElementById("ti-3d-apply").addEventListener("click", () => {
            const { preset, grade, est } = rebuildScannerModel();
            const titleIn = sec.querySelector("input[id*='title'], input[name*='title']");
            const priceIn = sec.querySelector("input[type='number']");
            const condIn = sec.querySelector("input[id*='cond'], textarea");
            if (titleIn && !titleIn.value) titleIn.value = preset.label;
            if (priceIn) priceIn.value = est;
            if (condIn) condIn.value = grade.text;
        });

        let scanT = 0;
        vp.start((st) => {
            scanT += 0.05;
            currentFans.forEach((f) => { f.rotation.z += 0.14; });
            if (st.autoRotate) st.rotY += 0.008;
            if (currentGroup) {
                currentGroup.rotation.y += (st.rotY - currentGroup.rotation.y) * 0.1;
                currentGroup.rotation.x += (st.rotX - currentGroup.rotation.x) * 0.1;
            }
            laserPlane.position.y = Math.sin(scanT) * 1.15;
            laserPlane.position.z = 1.25;
        });
    }

    document.addEventListener("DOMContentLoaded", initTradeIn3D);
})();
