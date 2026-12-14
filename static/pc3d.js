(function () {
    let scene, camera, renderer, pcGroup, glassMesh;
    let fans = [];
    let rgbMaterials = [];
    let gpuMesh = null;
    let ramMeshes = [];
    let autoRotate = true;
    let isDragging = false;
    let prevX = 0, prevY = 0;
    let targetRotY = -0.55, targetRotX = 0.12;
    let currentRgb = 0x38bdf8;
    let initialized = false;

    function buildUI(wrap) {
        wrap.innerHTML = `
            <div class="pc3d-viewport" id="pc3d-canvas-box">
                <div class="pc3d-hud">
                    <span class="pc3d-pill" id="pc3d-spec-badge">3D ATX CHASSIS &bull; Velc ar peli, lai grozītu 360°</span>
                    <span class="pc3d-pill" id="pc3d-score-pill">3D WebGL</span>
                </div>
            </div>
            <div class="pc3d-controls">
                <div class="rgb-swatches">
                    <span class="small muted">RGB apgaismojums:</span>
                    <button type="button" class="rgb-dot active" data-hex="0x38bdf8" style="background:#38bdf8;" title="Cyber Cyan"></button>
                    <button type="button" class="rgb-dot" data-hex="0x10b981" style="background:#10b981;" title="Emerald Zaļš"></button>
                    <button type="button" class="rgb-dot" data-hex="0xa855f7" style="background:#a855f7;" title="Ultra Violets"></button>
                    <button type="button" class="rgb-dot" data-hex="0xf97316" style="background:#f97316;" title="Uguns Oranžs"></button>
                    <button type="button" class="rgb-dot" data-hex="0xf8fafc" style="background:#f8fafc;" title="Ledus Balts"></button>
                </div>
                <div class="inline-form">
                    <button type="button" class="btn-outline-sm" id="pc3d-glass-btn">Noņemt stiklu</button>
                    <button type="button" class="btn-outline-sm" id="pc3d-inside-btn">Skats iekšpusē</button>
                    <button type="button" class="btn-outline-sm" id="pc3d-auto-btn">Auto-rotācija: ON</button>
                </div>
            </div>
        `;
    }

    function makeRgbMat(hex) {
        const mat = new THREE.MeshStandardMaterial({
            color: hex,
            emissive: hex,
            emissiveIntensity: 1.35,
            roughness: 0.25
        });
        rgbMaterials.push(mat);
        return mat;
    }

    function createFan(x, y, z, rotY, radius) {
        const fanGroup = new THREE.Group();
        fanGroup.position.set(x, y, z);
        fanGroup.rotation.y = rotY;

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

    function init3D() {
        const wrap = document.getElementById("cfg-xray-wrap");
        if (!wrap) return;
        if (typeof THREE === "undefined") {
            wrap.innerHTML = `<p class="muted small">3D dzinējs nav sasniedzams bez interneta pieslēguma.</p>`;
            return;
        }
        if (initialized) return;
        initialized = true;

        buildUI(wrap);
        const box = document.getElementById("pc3d-canvas-box");

        scene = new THREE.Scene();
        camera = new THREE.PerspectiveCamera(40, Math.max(1, box.clientWidth) / 310, 0.1, 100);
        camera.position.set(0, 0.35, 6.2);

        renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
        renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
        renderer.setSize(Math.max(280, box.clientWidth), 310);
        box.appendChild(renderer.domElement);

        scene.add(new THREE.AmbientLight(0xffffff, 0.85));
        const keyLight = new THREE.DirectionalLight(0xffffff, 1.4);
        keyLight.position.set(4, 6, 5);
        scene.add(keyLight);

        const rimLight = new THREE.PointLight(currentRgb, 2.2, 10);
        rimLight.position.set(0, 0.5, 1.2);
        scene.add(rimLight);

        pcGroup = new THREE.Group();
        scene.add(pcGroup);

        const metalDark = new THREE.MeshStandardMaterial({ color: 0x0f172a, metalness: 0.75, roughness: 0.32 });
        const frameMat = new THREE.MeshStandardMaterial({ color: 0x1e293b, metalness: 0.8, roughness: 0.25 });

        // Korpusa rāmis (augša, apakša, aizmugure, labā siena)
        const topPanel = new THREE.Mesh(new THREE.BoxGeometry(2.1, 0.12, 3.8), frameMat);
        topPanel.position.set(0, 1.85, 0);
        pcGroup.add(topPanel);

        const bottomPanel = new THREE.Mesh(new THREE.BoxGeometry(2.1, 0.14, 3.8), frameMat);
        bottomPanel.position.set(0, -1.85, 0);
        pcGroup.add(bottomPanel);

        const backWall = new THREE.Mesh(new THREE.BoxGeometry(0.1, 3.6, 3.8), metalDark);
        backWall.position.set(-0.98, 0, 0);
        pcGroup.add(backWall);

        const rearPanel = new THREE.Mesh(new THREE.BoxGeometry(2.05, 3.6, 0.1), metalDark);
        rearPanel.position.set(0, 0, -1.85);
        pcGroup.add(rearPanel);

        // Barošanas bloka (PSU) nodalījums apakšā
        const psuShroud = new THREE.Mesh(new THREE.BoxGeometry(1.9, 0.72, 3.65), metalDark);
        psuShroud.position.set(0, -1.42, 0);
        pcGroup.add(psuShroud);

        const psuStripe = new THREE.Mesh(new THREE.BoxGeometry(0.03, 0.05, 3.3), makeRgbMat(currentRgb));
        psuStripe.position.set(0.95, -1.18, 0);
        pcGroup.add(psuStripe);

        // Mātesplate
        const mobo = new THREE.Mesh(
            new THREE.BoxGeometry(0.08, 2.2, 2.0),
            new THREE.MeshStandardMaterial({ color: 0x111827, metalness: 0.5, roughness: 0.5 })
        );
        mobo.position.set(-0.86, 0.35, -0.45);
        pcGroup.add(mobo);

        // CPU dzesētājs ar RGB gredzenu
        const cpuBlock = new THREE.Mesh(new THREE.BoxGeometry(0.38, 0.55, 0.55), frameMat);
        cpuBlock.position.set(-0.65, 0.72, -0.55);
        pcGroup.add(cpuBlock);

        const cpuRing = new THREE.Mesh(new THREE.TorusGeometry(0.2, 0.03, 12, 28), makeRgbMat(currentRgb));
        cpuRing.rotation.y = Math.PI / 2;
        cpuRing.position.set(-0.45, 0.72, -0.55);
        pcGroup.add(cpuRing);

        // 4 operatīvās atmiņas (RAM) moduļi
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

        // Videokarte (GPU) ar RGB joslu un apakšējiem ventilatoriem
        gpuMesh = new THREE.Group();
        const gpuBody = new THREE.Mesh(new THREE.BoxGeometry(0.95, 0.24, 2.25), frameMat);
        const gpuRgb = new THREE.Mesh(new THREE.BoxGeometry(0.04, 0.04, 2.15), makeRgbMat(currentRgb));
        gpuRgb.position.set(0.47, 0.06, 0);
        gpuMesh.add(gpuBody, gpuRgb);
        gpuMesh.position.set(-0.32, -0.18, -0.25);
        pcGroup.add(gpuMesh);

        // 3 priekšējie RGB ventilatori
        pcGroup.add(createFan(0, 1.1, 1.72, 0, 0.48));
        pcGroup.add(createFan(0, 0.05, 1.72, 0, 0.48));
        pcGroup.add(createFan(0, -1.0, 1.72, 0, 0.48));

        // Rūdītā stikla sānu panelis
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

        // Peles un skārienekrāna vadība
        box.addEventListener("pointerdown", (e) => {
            isDragging = true;
            autoRotate = false;
            document.getElementById("pc3d-auto-btn").textContent = "Auto-rotācija: OFF";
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
            camera.position.z = Math.max(3.8, Math.min(8.2, camera.position.z + e.deltaY * 0.004));
        }, { passive: false });

        // RGB krāsu pogas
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

        document.getElementById("pc3d-glass-btn").addEventListener("click", (e) => {
            glassMesh.visible = !glassMesh.visible;
            e.target.textContent = glassMesh.visible ? "Noņemt stiklu" : "Uzlikt stiklu";
        });

        document.getElementById("pc3d-inside-btn").addEventListener("click", () => {
            autoRotate = false;
            document.getElementById("pc3d-auto-btn").textContent = "Auto-rotācija: OFF";
            targetRotY = -1.45;
            targetRotX = 0.08;
            camera.position.z = 4.6;
        });

        document.getElementById("pc3d-auto-btn").addEventListener("click", (e) => {
            autoRotate = !autoRotate;
            e.target.textContent = `Auto-rotācija: ${autoRotate ? "ON" : "OFF"}`;
        });

        // Automātiska izmēra pielāgošana, kad atver konfiguratora cilni
        const ro = new ResizeObserver(() => {
            if (box.clientWidth > 0) {
                camera.aspect = box.clientWidth / 310;
                camera.updateProjectionMatrix();
                renderer.setSize(box.clientWidth, 310);
            }
        });
        ro.observe(box);

        function animate() {
            requestAnimationFrame(animate);
            fans.forEach((f) => { f.rotation.z += 0.14; });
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

    // Pārņemam X-Ray funkciju, lai app.js nepārraksta 3D audeklu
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