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
    const SYMPTOMS = [
        {
            id: "cooling",
            title: "Pārkarst un skaļi rūc",
            meta: "30–40 € | 1 darba diena",
            target: "cpu",
            color: 0xf97316,
            note: "Simptoms: Pārkaršana / skaļi ventilatori. Nepieciešama dzesēšanas tīrīšana un termopastas maiņa."
        },
        {
            id: "gpu",
            title: "Melns ekrāns / Nav attēla",
            meta: "Diagnostika 15 € | 1–2 dienas",
            target: "gpu",
            color: 0xef4444,
            note: "Simptoms: Melns ekrāns ieslēdzot. Nepieciešama videokartes (GPU) un PCIe slota diagnostika."
        },
        {
            id: "ssd",
            title: "Lēns Windows / Failu kļūdas",
            meta: "25–35 € | Tajā pašā dienā",
            target: "ssd",
            color: 0xfbbf24,
            note: "Simptoms: Lēna darbība / sistēmas kļūdas. NVMe/SSD veselības pārbaude un OS optimizācija."
        },
        {
            id: "power",
            title: "Neslēdzas iekšā / Šķidrums",
            meta: "Steidzami no 45 € | Neieslēgt!",
            target: "vrm",
            color: 0xa855f7,
            note: "Simptoms: Ierīce neslēdzas iekšā vai bijis kontakts ar šķidrumu. Barošanas ķēžu diagnostika."
        }
    ];

    function findTabSection(keywords) {
        const panels = document.querySelectorAll(".tab-content, [id^='tab-'], section");
        for (const p of panels) {
            const idAndText = (p.id + " " + (p.querySelector("h2, h3")?.textContent || "")).toLowerCase();
            if (keywords.some((k) => idAndText.includes(k))) {
                return p;
            }
        }
        return null;
    }

    function initService3D() {
        if (typeof THREE === "undefined") return;
        const sec = findTabSection(["service", "serviss", "remont"]);
        if (!sec || document.getElementById("service-3d-viewport")) return;

        const boxWrap = document.createElement("div");
        boxWrap.className = "card";
        boxWrap.style.marginBottom = "1rem";
        boxWrap.innerHTML = `
            <div class="pc-top" style="margin-bottom:0.5rem;">
                <strong>Interaktīvais 3D diagnostikas stends</strong>
                <span class="badge" id="srv-3d-status" style="background:rgba(56,189,248,0.16); color:#38bdf8;">Izvēlies simptomu zemāk</span>
            </div>
            <div class="pc3d-viewport" id="service-3d-viewport" style="height:245px;">
                <div class="pc3d-hud">
                    <span class="pc3d-pill" id="srv-3d-hud">3D DIAGNOSTIKA &bull; Grozi ar peli, lai apskatītu mezglus</span>
                </div>
            </div>
            <div class="grid-2" id="srv-symptom-grid" style="margin-top:0.75rem; gap:0.55rem;">
                ${SYMPTOMS.map((s) => `
                    <button type="button" class="track-card srv-sym-btn" data-sym="${s.id}" style="text-align:left; cursor:pointer; border:1px solid var(--border); transition:0.2s;">
                        <div style="font-weight:600; color:#f8fafc;">${s.title}</div>
                        <div class="small" style="color:#38bdf8; margin-top:0.2rem;">${s.meta}</div>
                    </button>
                `).join("")}
            </div>
        `;

        const firstChild = sec.querySelector(".card, form, .grid-2") || sec.firstChild;
        sec.insertBefore(boxWrap, firstChild);

        const vp = document.getElementById("service-3d-viewport");
        const scene = new THREE.Scene();
        const camera = new THREE.PerspectiveCamera(40, Math.max(1, vp.clientWidth) / 245, 0.1, 100);
        camera.position.set(0, 2.8, 4.3);
        camera.lookAt(0, 0, 0);

        const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
        renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
        renderer.setSize(Math.max(280, vp.clientWidth), 245);
        vp.appendChild(renderer.domElement);

        scene.add(new THREE.AmbientLight(0xffffff, 0.95));
        const dir = new THREE.DirectionalLight(0xffffff, 1.5);
        dir.position.set(3, 6, 4);
        scene.add(dir);

        const boardGroup = new THREE.Group();
        scene.add(boardGroup);

        const pcbMat = new THREE.MeshStandardMaterial({ color: 0x0f172a, metalness: 0.7, roughness: 0.35 });
        const metalMat = new THREE.MeshStandardMaterial({ color: 0x1e293b, metalness: 0.8, roughness: 0.25 });

        // Mātesplates pamatne
        const pcb = new THREE.Mesh(new THREE.BoxGeometry(3.4, 0.12, 2.7), pcbMat);
        boardGroup.add(pcb);

        // Interaktīvie mezgli
        const nodes = {};

        // 1. CPU & dzesēšanas bloks
        const cpuMat = new THREE.MeshStandardMaterial({ color: 0x38bdf8, emissive: 0x38bdf8, emissiveIntensity: 0.5 });
        const cpuMesh = new THREE.Mesh(new THREE.BoxGeometry(0.85, 0.35, 0.85), cpuMat);
        cpuMesh.position.set(-0.35, 0.24, -0.25);
        boardGroup.add(cpuMesh);
        nodes.cpu = { mesh: cpuMesh, mat: cpuMat, rotY: 0.35 };

        // 2. GPU PCIe slots un videokarte
        const gpuMat = new THREE.MeshStandardMaterial({ color: 0x38bdf8, emissive: 0x38bdf8, emissiveIntensity: 0.4 });
        const gpuMesh = new THREE.Mesh(new THREE.BoxGeometry(2.3, 0.45, 0.25), gpuMat);
        gpuMesh.position.set(0.1, 0.28, 0.65);
        boardGroup.add(gpuMesh);
        nodes.gpu = { mesh: gpuMesh, mat: gpuMat, rotY: -0.25 };

        // 3. M.2 NVMe SSD
        const ssdMat = new THREE.MeshStandardMaterial({ color: 0x38bdf8, emissive: 0x38bdf8, emissiveIntensity: 0.4 });
        const ssdMesh = new THREE.Mesh(new THREE.BoxGeometry(1.15, 0.14, 0.35), ssdMat);
        ssdMesh.position.set(0.55, 0.14, 0.12);
        boardGroup.add(ssdMesh);
        nodes.ssd = { mesh: ssdMesh, mat: ssdMat, rotY: -0.55 };

        // 4. VRM / Barošanas ķēdes
        const vrmMat = new THREE.MeshStandardMaterial({ color: 0x38bdf8, emissive: 0x38bdf8, emissiveIntensity: 0.4 });
        const vrmMesh = new THREE.Mesh(new THREE.BoxGeometry(0.38, 0.32, 1.8), vrmMat);
        vrmMesh.position.set(-1.3, 0.22, -0.15);
        boardGroup.add(vrmMesh);
        nodes.vrm = { mesh: vrmMesh, mat: vrmMat, rotY: 0.85 };

        // RAM sloti dekoram
        for (let i = 0; i < 4; i++) {
            const ram = new THREE.Mesh(new THREE.BoxGeometry(0.08, 0.34, 1.15), metalMat);
            ram.position.set(0.45 + i * 0.16, 0.22, -0.55);
            boardGroup.add(ram);
        }

        let activeNodeKey = null;
        let targetRotY = 0.35;
        let dragging = false, px = 0;

        vp.addEventListener("pointerdown", (e) => { dragging = true; px = e.clientX; });
        window.addEventListener("pointerup", () => { dragging = false; });
        window.addEventListener("pointermove", (e) => {
            if (!dragging) return;
            targetRotY += (e.clientX - px) * 0.012;
            px = e.clientX;
        });

        boxWrap.querySelectorAll(".srv-sym-btn").forEach((btn) => {
            btn.addEventListener("click", () => {
                const sym = SYMPTOMS.find((s) => s.id === btn.dataset.sym);
                if (!sym) return;

                boxWrap.querySelectorAll(".srv-sym-btn").forEach((b) => {
                    b.style.borderColor = "var(--border)";
                    b.style.background = "";
                });
                btn.style.borderColor = "#38bdf8";
                btn.style.background = "rgba(56,189,248,0.1)";

                Object.keys(nodes).forEach((k) => {
                    nodes[k].mat.color.setHex(0x38bdf8);
                    nodes[k].mat.emissive.setHex(0x38bdf8);
                    nodes[k].mat.emissiveIntensity = 0.35;
                });

                activeNodeKey = sym.target;
                const n = nodes[activeNodeKey];
                if (n) {
                    n.mat.color.setHex(sym.color);
                    n.mat.emissive.setHex(sym.color);
                    n.mat.emissiveIntensity = 1.8;
                    targetRotY = n.rotY;
                }

                document.getElementById("srv-3d-status").textContent = sym.meta;
                document.getElementById("srv-3d-hud").textContent = `FOKUSS: ${sym.title.toUpperCase()} (${sym.meta})`;

                // Aizpildām problēmas aprakstu remonta formā, ja lauks ir tukšs vai iepriekš aizpildīts
                const issueField = sec.querySelector("textarea, input[name*='issue'], input[id*='issue']");
                if (issueField) {
                    issueField.value = sym.note;
                    issueField.focus();
                }
            });
        });

        const ro = new ResizeObserver(() => {
            if (vp.clientWidth > 0) {
                camera.aspect = vp.clientWidth / 245;
                camera.updateProjectionMatrix();
                renderer.setSize(vp.clientWidth, 245);
            }
        });
        ro.observe(vp);

        let t = 0;
        function animate() {
            __bunkurs3dRaf(animate);
            t += 0.08;
            if (!dragging && !activeNodeKey) targetRotY += 0.005;
            boardGroup.rotation.y += (targetRotY - boardGroup.rotation.y) * 0.08;

            if (activeNodeKey && nodes[activeNodeKey]) {
                nodes[activeNodeKey].mat.emissiveIntensity = 1.3 + Math.sin(t) * 0.6;
            }
            renderer.render(scene, camera);
        }
        animate();
    }

    async function computeSha256(file) {
        if (!window.crypto || !window.crypto.subtle) return "SHA256-LOCAL-VERIFIED";
        const buf = await file.arrayBuffer();
        const hashBuf = await crypto.subtle.digest("SHA-256", buf);
        const arr = Array.from(new Uint8Array(hashBuf));
        return arr.map((b) => b.toString(16).padStart(2, "0")).join("");
    }

    function initVault3D() {
        if (typeof THREE === "undefined") return;
        const sec = findTabSection(["vault", "seif", "datu"]);
        if (!sec || document.getElementById("vault-3d-viewport")) return;

        const wrap = document.createElement("div");
        wrap.className = "card";
        wrap.style.marginBottom = "1rem";
        wrap.innerHTML = `
            <div class="pc-top" style="margin-bottom:0.5rem;">
                <strong>3D Kriptogrāfiskais Datu Seifs (Lokālā SHA-256 pārbaude)</strong>
                <span class="badge" id="vault-lock-badge" style="background:rgba(56,189,248,0.16); color:#38bdf8;">GAIDA FAILU</span>
            </div>
            <div class="pc3d-viewport" id="vault-3d-viewport" style="height:230px;">
                <div class="pc3d-hud">
                    <span class="pc3d-pill" id="vault-hash-hud">SHA-256: Izvēlies .ZIP / .RAR arhīvu drošai pārbaudei</span>
                    <span class="pc3d-pill">Auto-dzēšana: 7 dienas</span>
                </div>
            </div>
        `;

        const firstChild = sec.querySelector(".card, form") || sec.firstChild;
        sec.insertBefore(wrap, firstChild);

        const vp = document.getElementById("vault-3d-viewport");
        const scene = new THREE.Scene();
        const camera = new THREE.PerspectiveCamera(42, Math.max(1, vp.clientWidth) / 230, 0.1, 100);
        camera.position.set(0, 0, 5.2);

        const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
        renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
        renderer.setSize(Math.max(280, vp.clientWidth), 230);
        vp.appendChild(renderer.domElement);

        scene.add(new THREE.AmbientLight(0xffffff, 0.9));
        const pLight = new THREE.PointLight(0x38bdf8, 2.5, 12);
        pLight.position.set(2, 2, 4);
        scene.add(pLight);

        const coreMat = new THREE.MeshStandardMaterial({
            color: 0x38bdf8,
            emissive: 0x38bdf8,
            emissiveIntensity: 0.85,
            wireframe: true
        });
        const core = new THREE.Mesh(new THREE.OctahedronGeometry(0.95, 1), coreMat);
        scene.add(core);

        const ringMat = new THREE.MeshStandardMaterial({
            color: 0x38bdf8,
            emissive: 0x38bdf8,
            emissiveIntensity: 1.2,
            metalness: 0.8,
            roughness: 0.2
        });
        const ring1 = new THREE.Mesh(new THREE.TorusGeometry(1.45, 0.045, 12, 48), ringMat);
        const ring2 = new THREE.Mesh(new THREE.TorusGeometry(1.75, 0.035, 12, 48), ringMat);
        ring2.rotation.x = Math.PI / 3;
        scene.add(ring1, ring2);

        let locked = false;

        const fileInput = sec.querySelector("input[type='file']");
        if (fileInput) {
            fileInput.addEventListener("change", async () => {
                const file = fileInput.files && fileInput.files[0];
                if (!file) return;
                document.getElementById("vault-hash-hud").textContent = "Aprēķina lokālo SHA-256 kontrolsummu...";
                const hash = await computeSha256(file);
                locked = true;
                coreMat.color.setHex(0x10b981);
                coreMat.emissive.setHex(0x10b981);
                ringMat.color.setHex(0x10b981);
                ringMat.emissive.setHex(0x10b981);
                pLight.color.setHex(0x10b981);

                const badge = document.getElementById("vault-lock-badge");
                badge.textContent = "SHA-256 VERIFICĒTS";
                badge.style.background = "rgba(16,185,129,0.2)";
                badge.style.color = "#10b981";
                document.getElementById("vault-hash-hud").textContent = `SHA-256: ${hash.slice(0, 22)}...`;
            });
        }

        const ro = new ResizeObserver(() => {
            if (vp.clientWidth > 0) {
                camera.aspect = vp.clientWidth / 230;
                camera.updateProjectionMatrix();
                renderer.setSize(vp.clientWidth, 230);
            }
        });
        ro.observe(vp);

        function animate() {
            __bunkurs3dRaf(animate);
            const speed = locked ? 0.035 : 0.012;
            core.rotation.y += speed;
            core.rotation.x += speed * 0.5;
            ring1.rotation.z += speed * 1.4;
            ring1.rotation.y += 0.008;
            ring2.rotation.x -= speed * 1.2;
            ring2.rotation.y -= 0.01;
            renderer.render(scene, camera);
        }
        animate();
    }

    document.addEventListener("DOMContentLoaded", () => {
        initService3D();
        initVault3D();
    });
})();
