(function () {
    let scene, camera, renderer, pcGroup, glassMesh, gpuMesh, cpuBlock, cpuRing;
    let fans = [];
    let frontFanGroup = null;
    let airflowGroup = null;
    let rgbMaterials = [];
    let ramMeshes = [];
    let autoRotate = true;
    let exploded = false;
    let showAirflow = false;
    let isDragging = false;
    let prevX = 0, prevY = 0;
    let targetRotY = -0.55, targetRotX = 0.12;
    let currentRgb = 0x38bdf8;
    let initialized = false;

    function buildUI(wrap) {
        wrap.innerHTML = `
            <div class="pc3d-viewport" id="pc3d-canvas-box">
                <div class="pc3d-hud">
                    <span class="pc3d-pill" id="pc3d-spec-badge">3D ATX STUDIO &bull; Velc ar peli 360° &bull; Ritenītis: Zoom</span>
                    <span class="pc3d-pill" id="pc3d-score-pill">3D WebGL</span>
                </div>
            </div>
            <div class="pc3d-controls">
                <div class="rgb-swatches">
                    <span class="small muted">RGB:</span>
                    <button type="button" class="rgb-dot active" data-hex="0x38bdf8" style="background:#38bdf8;" title="Cyber Cyan"></button>
                    <button type="button" class="rgb-dot" data-hex="0x10b981" style="background:#10b981;" title="Emerald"></button>
                    <button type="button" class="rgb-dot" data-hex="0xa855f7" style="background:#a855f7;" title="Ultra Violet"></button>
                    <button type="button" class="rgb-dot" data-hex="0xf97316" style="background:#f97316;" title="Fire Orange"></button>
                    <button type="button" class="rgb-dot" data-hex="0xf8fafc" style="background:#f8fafc;" title="Arctic White"></button>
                </div>
                <div class="inline-form">
                    <button type="button" class="btn-outline-sm" id="pc3d-explode-btn">Izjaukts skats</button>
                    <button type="button" class="btn-outline-sm" id="pc3d-air-btn">Gaisa plūsma</button>
                    <button type="button" class="btn-outline-sm" id="pc3d-glass-btn">Noņemt stiklu</button>
                    <button type="button" class="btn-outline-sm" id="pc3d-auto-btn">Rotācija: ON</button>
                </div>
            </div>
        `;
    }

    function makeRgbMat(hex) {
        const mat = new THREE.MeshStandardMaterial({
            color: hex,
            emissive: hex,
            emissiveIntensity: 1.4,
            roughness: 0.25
        });
        rgbMaterials.push(mat);
        return mat;
    }

    function createFan(x, y, z, radius) {
        const fanGroup = new THREE.Group();
        fanGroup.position.set(x, y, z);

        const ring = new THREE.Mesh(
            new THREE.TorusGeometry(radius, 0.035, 12, 32),
            makeRgbMat(currentRgb)
        );
        fanGroup.add(ring);

        const blades = new THREE.Group();
        const bladeMat = new THREE.MeshStandardMaterial({ color: 0x1e293b, roughness: 0.4, metalness: 0.6 });
        for (let i = 0; i < 7; i++) {
            const b = new THREE.Mesh(new THREE.BoxGeometry(radius * 0.78, 0.05, 0.015), bladeMat);
            b.rotation.z = (i * Math.PI * 2) / 7;
            b.rotation.y = 0.35;
            blades.add(b);
        }
        fanGroup.add(blades);
        fans.push(blades);
        return fanGroup;
    }

    function buildAirflowArrows() {
        const g = new THREE.Group();
        const coolMat = new THREE.MeshBasicMaterial({ color: 0x38bdf8, transparent: true, opacity: 0.85 });
        const warmMat = new THREE.MeshBasicMaterial({ color: 0xf97316, transparent: true, opacity: 0.85 });

        [-0.9, 0.05, 1.0].forEach((y) => {
            const shaft = new THREE.Mesh(new THREE.CylinderGeometry(0.025, 0.025, 1.1, 8), coolMat);
            shaft.rotation.x = Math.PI / 2;
            shaft.position.set(0.15, y, 2.35);
            const tip = new THREE.Mesh(new THREE.ConeGeometry(0.08, 0.22, 10), coolMat);
            tip.rotation.x = -Math.PI / 2;
            tip.position.set(0.15, y, 1.75);
            g.add(shaft, tip);
        });

        [0.45, 1.15].forEach((y) => {
            const shaft = new THREE.Mesh(new THREE.CylinderGeometry(0.025, 0.025, 1.0, 8), warmMat);
            shaft.rotation.x = Math.PI / 2;
            shaft.position.set(-0.2, y, -2.35);
            const tip = new THREE.Mesh(new THREE.ConeGeometry(0.08, 0.22, 10), warmMat);
            tip.rotation.x = -Math.PI / 2;
            tip.position.set(-0.2, y, -2.9);
            g.add(shaft, tip);
        });

        g.visible = false;
        return g;
    }

    function init3D() {
        const wrap = document.getElementById("cfg-xray-wrap");
        if (!wrap || typeof THREE === "undefined" || initialized) return;
        initialized = true;

        buildUI(wrap);
        const box = document.getElementById("pc3d-canvas-box");

        scene = new THREE.Scene();
        camera = new THREE.PerspectiveCamera(40, Math.max(1, box.clientWidth) / 360, 0.1, 100);
        camera.position.set(0, 0.05, 7.8); camera.lookAt(0, -0.05, 0);

        renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
        renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
        renderer.setSize(Math.max(280, box.clientWidth), 360);
        box.appendChild(renderer.domElement);

        scene.add(new THREE.AmbientLight(0xffffff, 0.9));
        const keyLight = new THREE.DirectionalLight(0xffffff, 1.45);
        keyLight.position.set(4, 6, 5);
        scene.add(keyLight);

        const rimLight = new THREE.PointLight(currentRgb, 2.4, 12);
        rimLight.position.set(0, 0.5, 1.5);
        scene.add(rimLight);

        pcGroup = new THREE.Group();
        scene.add(pcGroup);

        const metalDark = new THREE.MeshStandardMaterial({ color: 0x0f172a, metalness: 0.75, roughness: 0.32 });
        const frameMat = new THREE.MeshStandardMaterial({ color: 0x1e293b, metalness: 0.8, roughness: 0.25 });

        const topPanel = new THREE.Mesh(new THREE.BoxGeometry(2.1, 0.12, 3.8), frameMat);
        topPanel.position.set(0, 1.85, 0);
        const bottomPanel = new THREE.Mesh(new THREE.BoxGeometry(2.1, 0.14, 3.8), frameMat);
        bottomPanel.position.set(0, -1.85, 0);
        const backWall = new THREE.Mesh(new THREE.BoxGeometry(0.1, 3.6, 3.8), metalDark);
        backWall.position.set(-0.98, 0, 0);
        const rearPanel = new THREE.Mesh(new THREE.BoxGeometry(2.05, 3.6, 0.1), metalDark);
        rearPanel.position.set(0, 0, -1.85);
        const psuShroud = new THREE.Mesh(new THREE.BoxGeometry(1.9, 0.72, 3.65), metalDark);
        psuShroud.position.set(0, -1.42, 0);
        const psuStripe = new THREE.Mesh(new THREE.BoxGeometry(0.03, 0.05, 3.3), makeRgbMat(currentRgb));
        psuStripe.position.set(0.95, -1.18, 0);
        pcGroup.add(topPanel, bottomPanel, backWall, rearPanel, psuShroud, psuStripe);

        const mobo = new THREE.Mesh(
            new THREE.BoxGeometry(0.08, 2.2, 2.0),
            new THREE.MeshStandardMaterial({ color: 0x111827, metalness: 0.5, roughness: 0.5 })
        );
        mobo.position.set(-0.86, 0.35, -0.45);
        pcGroup.add(mobo);

        cpuBlock = new THREE.Mesh(new THREE.BoxGeometry(0.38, 0.55, 0.55), frameMat);
        cpuBlock.position.set(-0.65, 0.72, -0.55);
        cpuRing = new THREE.Mesh(new THREE.TorusGeometry(0.2, 0.03, 12, 28), makeRgbMat(currentRgb));
        cpuRing.rotation.y = Math.PI / 2;
        cpuRing.position.set(-0.45, 0.72, -0.55);
        pcGroup.add(cpuBlock, cpuRing);

        for (let i = 0; i < 4; i++) {
            const stick = new THREE.Group();
            const body = new THREE.Mesh(new THREE.BoxGeometry(0.18, 0.72, 0.04), frameMat);
            const led = new THREE.Mesh(new THREE.BoxGeometry(0.04, 0.72, 0.045), makeRgbMat(currentRgb));
            led.position.x = 0.09;
            stick.add(body, led);
            stick.position.set(-0.72, 0.72, -0.05 + i * 0.11);
            pcGroup.add(stick);
            ramMeshes.push(stick);
        }

        gpuMesh = new THREE.Group();
        const gpuBody = new THREE.Mesh(new THREE.BoxGeometry(0.95, 0.24, 2.25), frameMat);
        const gpuRgb = new THREE.Mesh(new THREE.BoxGeometry(0.04, 0.04, 2.15), makeRgbMat(currentRgb));
        gpuRgb.position.set(0.47, 0.06, 0);
        gpuMesh.add(gpuBody, gpuRgb);
        gpuMesh.position.set(-0.32, -0.18, -0.25);
        pcGroup.add(gpuMesh);

        frontFanGroup = new THREE.Group();
        frontFanGroup.add(createFan(0, 1.1, 1.72, 0.48));
        frontFanGroup.add(createFan(0, 0.05, 1.72, 0.48));
        frontFanGroup.add(createFan(0, -1.0, 1.72, 0.48));
        pcGroup.add(frontFanGroup);

        const glassMat = new THREE.MeshPhysicalMaterial({
            color: 0x93c5fd,
            transparent: true,
            opacity: 0.18,
            roughness: 0.1,
            metalness: 0.1
        });
        glassMesh = new THREE.Mesh(new THREE.BoxGeometry(0.04, 3.55, 3.65), glassMat);
        glassMesh.position.set(0.98, 0, 0);
        pcGroup.add(glassMesh);

        airflowGroup = buildAirflowArrows();
        pcGroup.add(airflowGroup);

        box.addEventListener("pointerdown", (e) => {
            isDragging = true;
            autoRotate = false;
            document.getElementById("pc3d-auto-btn").textContent = "Rotācija: OFF";
            prevX = e.clientX;
            prevY = e.clientY;
        });
        window.addEventListener("pointerup", () => { isDragging = false; });
        window.addEventListener("pointermove", (e) => {
            if (!isDragging) return;
            targetRotY += (e.clientX - prevX) * 0.01;
            targetRotX = Math.max(-0.45, Math.min(0.45, targetRotX + (e.clientY - prevY) * 0.008));
            prevX = e.clientX;
            prevY = e.clientY;
        });

        box.addEventListener("wheel", (e) => {
            e.preventDefault();
            camera.position.z = Math.max(4.0, Math.min(8.6, camera.position.z + e.deltaY * 0.004));
        }, { passive: false });

        wrap.querySelectorAll(".rgb-dot").forEach((btn) => {
            btn.addEventListener("click", () => {
                wrap.querySelectorAll(".rgb-dot").forEach((b) => b.classList.remove("active"));
                btn.classList.add("active");
                currentRgb = Number(btn.dataset.hex);
                rimLight.color.setHex(currentRgb);
                rgbMaterials.forEach((m) => {
                    m.color.setHex(currentRgb);
                    m.emissive.setHex(currentRgb);
                });
            });
        });

        document.getElementById("pc3d-explode-btn").addEventListener("click", (e) => {
            exploded = !exploded;
            e.target.textContent = exploded ? "Salikt korpusu" : "Izjaukts skats";
            if (exploded) {
                autoRotate = false;
                document.getElementById("pc3d-auto-btn").textContent = "Rotācija: OFF";
                targetRotY = -0.85;
            }
        });

        document.getElementById("pc3d-air-btn").addEventListener("click", (e) => {
            showAirflow = !showAirflow;
            airflowGroup.visible = showAirflow;
            e.target.textContent = showAirflow ? "Paslēpt plūsmu" : "Gaisa plūsma";
        });

        document.getElementById("pc3d-glass-btn").addEventListener("click", (e) => {
            glassMesh.visible = !glassMesh.visible;
            e.target.textContent = glassMesh.visible ? "Noņemt stiklu" : "Uzlikt stiklu";
        });

        document.getElementById("pc3d-auto-btn").addEventListener("click", (e) => {
            autoRotate = !autoRotate;
            e.target.textContent = `Rotācija: ${autoRotate ? "ON" : "OFF"}`;
        });

        const ro = new ResizeObserver(() => {
            if (box.clientWidth > 0) {
                camera.aspect = box.clientWidth / 310;
                camera.updateProjectionMatrix();
                renderer.setSize(box.clientWidth, 360);
            }
        });
        ro.observe(box);

        let pulseT = 0;
        function animate() {
            requestAnimationFrame(animate);
            pulseT += 0.06;
            fans.forEach((f) => { f.rotation.z += 0.15; });

            // Plūstoša Exploded View animācija
            const targetGlassX = exploded ? 2.15 : 0.98;
            const targetGpuX = exploded ? 0.55 : -0.32;
            const targetFrontZ = exploded ? 0.85 : 0;
            const targetCpuX = exploded ? -0.15 : -0.65;

            glassMesh.position.x += (targetGlassX - glassMesh.position.x) * 0.1;
            gpuMesh.position.x += (targetGpuX - gpuMesh.position.x) * 0.1;
            frontFanGroup.position.z += (targetFrontZ - frontFanGroup.position.z) * 0.1;
            cpuBlock.position.x += (targetCpuX - cpuBlock.position.x) * 0.1;
            cpuRing.position.x = cpuBlock.position.x + 0.2;

            ramMeshes.forEach((r, idx) => {
                const tx = exploded ? (0.12 + idx * 0.08) : -0.72;
                r.position.x += (tx - r.position.x) * 0.1;
            });

            if (showAirflow && airflowGroup) {
                airflowGroup.position.z = Math.sin(pulseT) * 0.12;
            }

            if (autoRotate) targetRotY += 0.006;
            pcGroup.rotation.y += (targetRotY - pcGroup.rotation.y) * 0.08;
            pcGroup.rotation.x += (targetRotX - pcGroup.rotation.x) * 0.08;
            renderer.render(scene, camera);
        }
        animate();
    }

    function syncPartsWith3D() {
        const ramSel = document.getElementById("cfg-ram");
        const gpuSel = document.getElementById("cfg-gpu");
        if (ramSel && ramMeshes.length === 4) {
            const isQuad = ramSel.value.includes("32") || ramSel.value.includes("64");
            ramMeshes[0].visible = isQuad;
            ramMeshes[2].visible = isQuad;
        }
        if (gpuSel && gpuMesh) {
            const isFlagship = gpuSel.value.includes("4070") || gpuSel.value.includes("4080") || gpuSel.value.includes("7800");
            gpuMesh.scale.z = isFlagship ? 1.16 : 0.92;
        }
    }

    window.renderXrayCase = function (score) {
        init3D();
        syncPartsWith3D();
        const pill = document.getElementById("pc3d-score-pill");
        if (pill) pill.textContent = `Jauda: ${score}/100`;
    };

    document.addEventListener("DOMContentLoaded", () => {
        init3D();
        ["cfg-cpu", "cfg-gpu", "cfg-ram"].forEach((id) => {
            const el = document.getElementById(id);
            if (el) el.addEventListener("change", syncPartsWith3D);
        });
    });
})();