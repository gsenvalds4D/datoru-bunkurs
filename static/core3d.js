(function () {
    const STORAGE_KEY = "bunkurs_3d_mode";
    let mode = localStorage.getItem(STORAGE_KEY) || "ultra"; // ultra | eco | off
    const activeViewports = new Set();

    function getMode() {
        return mode;
    }

    function setMode(newMode) {
        mode = newMode;
        localStorage.setItem(STORAGE_KEY, mode);
        document.documentElement.dataset.bunkurs3d = mode;
        activeViewports.forEach((vp) => {
            if (vp.renderer) {
                vp.renderer.setPixelRatio(mode === "ultra" ? Math.min(window.devicePixelRatio, 2) : 1);
            }
        });
        updateDockUI();
    }

    function createMaterials(accentHex = 0x38bdf8) {
        return {
            darkMetal: new THREE.MeshStandardMaterial({ color: 0x0f172a, metalness: 0.78, roughness: 0.28 }),
            slateMetal: new THREE.MeshStandardMaterial({ color: 0x1e293b, metalness: 0.72, roughness: 0.32 }),
            gold: new THREE.MeshStandardMaterial({ color: 0xfbbf24, metalness: 0.9, roughness: 0.2 }),
            pcb: new THREE.MeshStandardMaterial({ color: 0x064e3b, metalness: 0.35, roughness: 0.5 }),
            glass: new THREE.MeshPhysicalMaterial({ color: 0x93c5fd, transparent: true, opacity: 0.2, roughness: 0.1 }),
            glow: new THREE.MeshStandardMaterial({
                color: accentHex,
                emissive: accentHex,
                emissiveIntensity: 1.35,
                roughness: 0.25
            })
        };
    }

    function buildModel(type, accentHex = 0x38bdf8) {
        const root = new THREE.Group();
        const m = createMaterials(accentHex);
        const fans = [];

        if (type === "laptop") {
            const base = new THREE.Mesh(new THREE.BoxGeometry(3.2, 0.14, 2.2), m.slateMetal);
            const kb = new THREE.Mesh(new THREE.BoxGeometry(2.8, 0.03, 1.15), m.darkMetal);
            kb.position.set(0, 0.08, -0.2);
            const strip = new THREE.Mesh(new THREE.BoxGeometry(3.15, 0.04, 0.05), m.glow);
            strip.position.set(0, 0, 1.1);

            const lidGroup = new THREE.Group();
            lidGroup.position.set(0, 0.07, -1.05);
            lidGroup.rotation.x = -0.28;
            const lid = new THREE.Mesh(new THREE.BoxGeometry(3.2, 2.05, 0.09), m.darkMetal);
            lid.position.set(0, 1.02, 0);
            const screen = new THREE.Mesh(
                new THREE.BoxGeometry(2.96, 1.82, 0.03),
                new THREE.MeshStandardMaterial({ color: 0x0b1220, emissive: accentHex, emissiveIntensity: 0.35 })
            );
            screen.position.set(0, 1.02, 0.045);
            lidGroup.add(lid, screen);

            root.add(base, kb, strip, lidGroup);
        } else if (type === "gpu") {
            const shroud = new THREE.Mesh(new THREE.BoxGeometry(3.4, 1.35, 0.55), m.slateMetal);
            const backplate = new THREE.Mesh(new THREE.BoxGeometry(3.42, 1.36, 0.06), m.darkMetal);
            backplate.position.z = -0.3;
            const pcie = new THREE.Mesh(new THREE.BoxGeometry(1.45, 0.16, 0.05), m.gold);
            pcie.position.set(-0.35, -0.7, -0.22);
            const rgb = new THREE.Mesh(new THREE.BoxGeometry(3.1, 0.07, 0.06), m.glow);
            rgb.position.set(0, 0.68, 0.12);
            root.add(shroud, backplate, pcie, rgb);

            [-0.85, 0.85].forEach((fx) => {
                const ring = new THREE.Mesh(new THREE.TorusGeometry(0.54, 0.035, 12, 32), m.glow);
                ring.position.set(fx, 0, 0.29);
                const blades = new THREE.Group();
                blades.position.set(fx, 0, 0.28);
                for (let i = 0; i < 9; i++) {
                    const b = new THREE.Mesh(new THREE.BoxGeometry(0.46, 0.06, 0.02), m.darkMetal);
                    b.rotation.z = (i * Math.PI * 2) / 9;
                    b.rotation.x = 0.35;
                    blades.add(b);
                }
                root.add(ring, blades);
                fans.push(blades);
            });
        } else {
            const body = new THREE.Mesh(new THREE.BoxGeometry(1.6, 2.7, 2.9), m.darkMetal);
            const glass = new THREE.Mesh(new THREE.BoxGeometry(0.05, 2.55, 2.75), m.glass);
            glass.position.x = 0.81;
            const gpu = new THREE.Mesh(new THREE.BoxGeometry(0.75, 0.22, 1.75), m.slateMetal);
            gpu.position.set(0.2, -0.1, -0.15);
            const gpuLed = new THREE.Mesh(new THREE.BoxGeometry(0.04, 0.04, 1.65), m.glow);
            gpuLed.position.set(0.58, -0.05, -0.15);
            root.add(body, glass, gpu, gpuLed);

            [-0.82, 0, 0.82].forEach((fy) => {
                const ring = new THREE.Mesh(new THREE.TorusGeometry(0.36, 0.03, 10, 28), m.glow);
                ring.position.set(0, fy, 1.47);
                root.add(ring);
            });
        }

        return { root, fans, materials: m };
    }

    function createViewport(box, opts = {}) {
        const height = opts.height || 260;
        const camZ = opts.camZ || 5.2;
        const scene = new THREE.Scene();
        const camera = new THREE.PerspectiveCamera(42, Math.max(1, box.clientWidth) / height, 0.1, 100);
        camera.position.set(0, opts.camY || 0.35, camZ);

        const renderer = new THREE.WebGLRenderer({
            antialias: mode === "ultra",
            alpha: true,
            preserveDrawingBuffer: true
        });
        renderer.setPixelRatio(mode === "ultra" ? Math.min(window.devicePixelRatio, 2) : 1);
        renderer.setSize(Math.max(260, box.clientWidth), height);
        box.appendChild(renderer.domElement);

        scene.add(new THREE.AmbientLight(0xffffff, 0.95));
        const dir = new THREE.DirectionalLight(0xffffff, 1.45);
        dir.position.set(3, 6, 4);
        scene.add(dir);
        const point = new THREE.PointLight(opts.accent || 0x38bdf8, 2.1, 12);
        point.position.set(-2, 1, 3);
        scene.add(point);

        const state = {
            scene,
            camera,
            renderer,
            point,
            visible: true,
            dragging: false,
            autoRotate: opts.autoRotate !== false,
            rotY: opts.initRotY ?? 0.45,
            rotX: opts.initRotX ?? 0.14,
            px: 0,
            py: 0,
            destroyed: false
        };

        box.addEventListener("pointerdown", (e) => {
            state.dragging = true;
            state.autoRotate = false;
            state.px = e.clientX;
            state.py = e.clientY;
        });
        window.addEventListener("pointerup", () => { state.dragging = false; });
        window.addEventListener("pointermove", (e) => {
            if (!state.dragging) return;
            state.rotY += (e.clientX - state.px) * 0.012;
            state.rotX = Math.max(-0.55, Math.min(0.55, state.rotX + (e.clientY - state.py) * 0.01));
            state.px = e.clientX;
            state.py = e.clientY;
        });

        box.addEventListener("wheel", (e) => {
            e.preventDefault();
            camera.position.z = Math.max(2.8, Math.min(8.5, camera.position.z + e.deltaY * 0.004));
        }, { passive: false });

        const ro = new ResizeObserver(() => {
            if (box.clientWidth > 0 && !state.destroyed) {
                camera.aspect = box.clientWidth / height;
                camera.updateProjectionMatrix();
                renderer.setSize(box.clientWidth, height);
            }
        });
        ro.observe(box);

        const io = new IntersectionObserver((entries) => {
            state.visible = entries[0]?.isIntersecting ?? true;
        }, { threshold: 0.05 });
        io.observe(box);

        activeViewports.add(state);

        state.start = function (onTick) {
            function loop() {
                if (state.destroyed) return;
                requestAnimationFrame(loop);
                if (!state.visible || mode === "off") return;
                if (onTick) onTick(state);
                renderer.render(scene, camera);
            }
            loop();
        };

        state.destroy = function () {
            state.destroyed = true;
            ro.disconnect();
            io.disconnect();
            activeViewports.delete(state);
            renderer.dispose();
        };

        return state;
    }

    function captureCanvasPng(containerSelector, filename = "datoru_bunkurs_3d.png") {
        const canvas = document.querySelector(`${containerSelector} canvas`);
        if (!canvas) return false;
        const link = document.createElement("a");
        link.download = filename;
        link.href = canvas.toDataURL("image/png");
        link.click();
        return true;
    }

    function updateDockUI() {
        const dock = document.getElementById("bunkurs-3d-dock");
        if (!dock) return;
        dock.querySelectorAll("button[data-3dmode]").forEach((btn) => {
            const active = btn.dataset["3dmode"] === mode;
            btn.style.background = active ? "rgba(56,189,248,0.25)" : "transparent";
            btn.style.color = active ? "#38bdf8" : "#94a3b8";
        });
    }

    function mountQualityDock() {
        if (document.getElementById("bunkurs-3d-dock")) return;
        const dock = document.createElement("div");
        dock.id = "bunkurs-3d-dock";
        dock.style.cssText = "position:fixed; bottom:14px; left:14px; z-index:900; background:rgba(7,13,25,0.86); backdrop-filter:blur(10px); border:1px solid rgba(56,189,248,0.28); border-radius:999px; padding:0.25rem 0.45rem; display:flex; align-items:center; gap:0.25rem; font-size:0.72rem;";
        dock.innerHTML = `
            <span style="color:#cbd5e1; padding:0 0.35rem; font-weight:600;">3D Studio:</span>
            <button type="button" data-3dmode="ultra" style="border:none; border-radius:999px; padding:0.2rem 0.5rem; cursor:pointer; font-size:0.7rem;">Ultra</button>
            <button type="button" data-3dmode="eco" style="border:none; border-radius:999px; padding:0.2rem 0.5rem; cursor:pointer; font-size:0.7rem;">Eco</button>
            <button type="button" data-3dmode="off" style="border:none; border-radius:999px; padding:0.2rem 0.5rem; cursor:pointer; font-size:0.7rem;">Off</button>
        `;
        document.body.appendChild(dock);
        dock.querySelectorAll("button[data-3dmode]").forEach((btn) => {
            btn.addEventListener("click", () => setMode(btn.dataset["3dmode"]));
        });
        document.documentElement.dataset.bunkurs3d = mode;
        updateDockUI();
    }

    window.Bunkurs3D = {
        getMode,
        setMode,
        createMaterials,
        buildModel,
        createViewport,
        captureCanvasPng
    };

    document.addEventListener("DOMContentLoaded", mountQualityDock);
})();