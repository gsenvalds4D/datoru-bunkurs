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
    let activeAnimId = null;

    function detectModelType(text) {
        const t = text.toLowerCase();
        if (t.includes("rtx") || t.includes("gtx") || t.includes("radeon") || t.includes("videokarte")) return "gpu";
        if (t.includes("ssd") || t.includes("nvme") || t.includes("980 pro")) return "ssd";
        if (t.includes("ddr4") || t.includes("ddr5") || t.includes("fury") || t.includes("atmiņa")) return "ram";
        if (t.includes("ryzen") && t.includes("komplekts")) return "cpu";
        return "pc";
    }

    function buildHardwareMesh(type) {
        const root = new THREE.Group();
        const darkMetal = new THREE.MeshStandardMaterial({ color: 0x0f172a, metalness: 0.78, roughness: 0.28 });
        const slateMetal = new THREE.MeshStandardMaterial({ color: 0x1e293b, metalness: 0.72, roughness: 0.32 });
        const goldMat = new THREE.MeshStandardMaterial({ color: 0xfbbf24, metalness: 0.9, roughness: 0.2 });
        const cyanGlow = new THREE.MeshStandardMaterial({ color: 0x38bdf8, emissive: 0x38bdf8, emissiveIntensity: 1.4 });
        const greenPcb = new THREE.MeshStandardMaterial({ color: 0x064e3b, metalness: 0.35, roughness: 0.5 });

        const spinningFans = [];

        if (type === "gpu") {
            // 3D Videokarte (GPU) ar 2 ventilatoriem, siltumcaurulēm un PCIe slotu
            const shroud = new THREE.Mesh(new THREE.BoxGeometry(3.4, 1.35, 0.55), slateMetal);
            const backplate = new THREE.Mesh(new THREE.BoxGeometry(3.42, 1.36, 0.06), darkMetal);
            backplate.position.z = -0.3;
            const pcb = new THREE.Mesh(new THREE.BoxGeometry(3.3, 1.25, 0.05), greenPcb);
            pcb.position.z = -0.22;
            const pcie = new THREE.Mesh(new THREE.BoxGeometry(1.45, 0.16, 0.05), goldMat);
            pcie.position.set(-0.35, -0.7, -0.22);
            const rgbStrip = new THREE.Mesh(new THREE.BoxGeometry(3.1, 0.07, 0.06), cyanGlow);
            rgbStrip.position.set(0, 0.68, 0.12);

            root.add(shroud, backplate, pcb, pcie, rgbStrip);

            [-0.85, 0.85].forEach((fx) => {
                const ring = new THREE.Mesh(new THREE.TorusGeometry(0.54, 0.035, 12, 32), cyanGlow);
                ring.position.set(fx, 0, 0.29);
                root.add(ring);

                const blades = new THREE.Group();
                blades.position.set(fx, 0, 0.28);
                for (let i = 0; i < 9; i++) {
                    const b = new THREE.Mesh(new THREE.BoxGeometry(0.46, 0.06, 0.02), darkMetal);
                    b.rotation.z = (i * Math.PI * 2) / 9;
                    b.rotation.x = 0.35;
                    blades.add(b);
                }
                root.add(blades);
                spinningFans.push(blades);
            });
        } else if (type === "ssd") {
            // 3D M.2 NVMe SSD
            const board = new THREE.Mesh(new THREE.BoxGeometry(3.2, 0.92, 0.06), darkMetal);
            const pins = new THREE.Mesh(new THREE.BoxGeometry(0.18, 0.84, 0.065), goldMat);
            pins.position.x = -1.65;
            const ctrl = new THREE.Mesh(new THREE.BoxGeometry(0.55, 0.55, 0.08), slateMetal);
            ctrl.position.set(-0.9, 0, 0.05);
            const nand1 = new THREE.Mesh(new THREE.BoxGeometry(0.75, 0.62, 0.08), slateMetal);
            nand1.position.set(0.05, 0, 0.05);
            const nand2 = new THREE.Mesh(new THREE.BoxGeometry(0.75, 0.62, 0.08), slateMetal);
            nand2.position.set(0.95, 0, 0.05);
            const labelGlow = new THREE.Mesh(new THREE.BoxGeometry(2.6, 0.06, 0.07), cyanGlow);
            labelGlow.position.set(0.1, 0.42, 0.02);
            root.add(board, pins, ctrl, nand1, nand2, labelGlow);
            root.rotation.x = 0.25;
        } else if (type === "ram") {
            // 3D Dual-Channel RGB RAM Kit
            [-0.32, 0.32].forEach((zOff) => {
                const stick = new THREE.Group();
                const hs = new THREE.Mesh(new THREE.BoxGeometry(3.3, 0.95, 0.14), slateMetal);
                const led = new THREE.Mesh(new THREE.BoxGeometry(3.32, 0.14, 0.15), cyanGlow);
                led.position.y = 0.5;
                const pins = new THREE.Mesh(new THREE.BoxGeometry(3.15, 0.12, 0.06), goldMat);
                pins.position.y = -0.52;
                stick.add(hs, led, pins);
                stick.position.z = zOff;
                root.add(stick);
            });
        } else if (type === "cpu") {
            // 3D Procesors + B550 komplekts
            const mobo = new THREE.Mesh(new THREE.BoxGeometry(2.6, 2.6, 0.1), darkMetal);
            const cpu = new THREE.Mesh(new THREE.BoxGeometry(0.95, 0.95, 0.14), slateMetal);
            cpu.position.set(0, 0.25, 0.12);
            const ihs = new THREE.Mesh(new THREE.BoxGeometry(0.82, 0.82, 0.05), goldMat);
            ihs.position.set(0, 0.25, 0.2);
            const vrm = new THREE.Mesh(new THREE.BoxGeometry(0.35, 1.8, 0.28), slateMetal);
            vrm.position.set(-0.9, 0.2, 0.18);
            const accent = new THREE.Mesh(new THREE.BoxGeometry(0.06, 1.7, 0.3), cyanGlow);
            accent.position.set(-0.9, 0.2, 0.18);
            root.add(mobo, cpu, ihs, vrm, accent);
        } else {
            // 3D Datora korpuss
            const body = new THREE.Mesh(new THREE.BoxGeometry(1.5, 2.5, 2.6), darkMetal);
            const glass = new THREE.Mesh(
                new THREE.BoxGeometry(0.05, 2.35, 2.45),
                new THREE.MeshPhysicalMaterial({ color: 0x38bdf8, transparent: true, opacity: 0.22 })
            );
            glass.position.x = 0.76;
            const gpu = new THREE.Mesh(new THREE.BoxGeometry(0.7, 0.2, 1.6), slateMetal);
            gpu.position.set(0.2, -0.1, -0.15);
            const gpuLed = new THREE.Mesh(new THREE.BoxGeometry(0.04, 0.04, 1.5), cyanGlow);
            gpuLed.position.set(0.55, -0.05, -0.15);
            root.add(body, glass, gpu, gpuLed);

            [-0.75, 0, 0.75].forEach((fy) => {
                const ring = new THREE.Mesh(new THREE.TorusGeometry(0.34, 0.03, 10, 28), cyanGlow);
                ring.position.set(0, fy, 1.32);
                root.add(ring);
            });
        }

        return { root, spinningFans };
    }

    function mountProduct3D(container, modelType, label) {
        if (activeAnimId) {
            cancelAnimationFrame(activeAnimId);
            activeAnimId = null;
        }
        container.innerHTML = `
            <div class="pc3d-viewport" id="pd-3d-box" style="height:260px;">
                <div class="pc3d-hud">
                    <span class="pc3d-pill">3D INTERAKTĪVAIS MODELIS (${label.toUpperCase()}) &bull; Velc ar peli 360°</span>
                </div>
            </div>
        `;
        const box = document.getElementById("pd-3d-box");
        const scene = new THREE.Scene();
        const camera = new THREE.PerspectiveCamera(42, Math.max(1, box.clientWidth) / 260, 0.1, 100);
        camera.position.set(0, 0.25, 4.8);

        const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
        renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
        renderer.setSize(Math.max(280, box.clientWidth), 260);
        box.appendChild(renderer.domElement);

        scene.add(new THREE.AmbientLight(0xffffff, 0.95));
        const d1 = new THREE.DirectionalLight(0xffffff, 1.5);
        d1.position.set(3, 5, 4);
        scene.add(d1);
        const p1 = new THREE.PointLight(0x38bdf8, 2.0, 10);
        p1.position.set(-2, 1, 3);
        scene.add(p1);

        const { root, spinningFans } = buildHardwareMesh(modelType);
        scene.add(root);

        let dragging = false, px = 0, py = 0, ry = 0.45, rx = 0.15, auto = true;
        box.addEventListener("pointerdown", (e) => { dragging = true; auto = false; px = e.clientX; py = e.clientY; });
        window.addEventListener("pointerup", () => { dragging = false; });
        window.addEventListener("pointermove", (e) => {
            if (!dragging) return;
            ry += (e.clientX - px) * 0.012;
            rx = Math.max(-0.6, Math.min(0.6, rx + (e.clientY - py) * 0.01));
            px = e.clientX;
            py = e.clientY;
        });
        box.addEventListener("wheel", (e) => {
            e.preventDefault();
            camera.position.z = Math.max(2.8, Math.min(7.2, camera.position.z + e.deltaY * 0.004));
        }, { passive: false });

        function loop() {
            const modal = document.getElementById("product-detail-modal");
            if (!modal || modal.classList.contains("hidden")) {
                renderer.dispose();
                return;
            }
            activeAnimId = __bunkurs3dRaf(loop);
            spinningFans.forEach((f) => { f.rotation.z += 0.16; });
            if (auto) ry += 0.008;
            root.rotation.y += (ry - root.rotation.y) * 0.1;
            root.rotation.x += (rx - root.rotation.x) * 0.1;
            renderer.render(scene, camera);
        }
        loop();
    }

    document.addEventListener("DOMContentLoaded", () => {
        const prevOpen = window.openProductDetail;
        if (typeof prevOpen !== "function") return;

        window.openProductDetail = function (pcId) {
            prevOpen(pcId);
            if (typeof THREE === "undefined") return;

            const body = document.getElementById("pd-body");
            const title = document.getElementById("pd-title")?.textContent || "";
            if (!body) return;

            const mType = detectModelType(`${title} ${body.textContent}`);
            const labels = { gpu: "3D Videokarte", ssd: "3D NVMe SSD", ram: "3D RAM Moduļi", cpu: "3D Procesors", pc: "3D Datora korpuss" };

            const holder = document.createElement("div");
            holder.style.marginTop = "0.9rem";
            holder.innerHTML = `
                <div class="pc-top" style="margin-bottom:0.45rem;">
                    <span class="badge" style="background:rgba(56,189,248,0.18); color:#38bdf8;">3D Apkate: ${labels[mType]}</span>
                    <button type="button" class="btn-outline-sm" id="toggle-pd-3d-btn">Slēpt 3D modeli</button>
                </div>
                <div id="pd-3d-mount"></div>
            `;
            body.insertBefore(holder, body.firstChild);

            const mount = document.getElementById("pd-3d-mount");
            mountProduct3D(mount, mType, labels[mType]);

            document.getElementById("toggle-pd-3d-btn").addEventListener("click", (e) => {
                const hidden = mount.classList.toggle("hidden");
                e.target.textContent = hidden ? "Parādīt 3D modeli" : "Slēpt 3D modeli";
            });
        };
    });
})();
