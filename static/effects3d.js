(function () {
    document.addEventListener("mousemove", (e) => {
        const card = e.target.closest(".pc-card, .stat-box");
        if (!card) return;
        const rect = card.getBoundingClientRect();
        const x = e.clientX - rect.left;
        const y = e.clientY - rect.top;
        const rx = ((y / rect.height) - 0.5) * -7;
        const ry = ((x / rect.width) - 0.5) * 7;

        card.style.setProperty("--mx", `${x}px`);
        card.style.setProperty("--my", `${y}px`);
        card.style.transform = `perspective(900px) rotateX(${rx.toFixed(2)}deg) rotateY(${ry.toFixed(2)}deg) translateY(-2px)`;
    });

    document.addEventListener("mouseout", (e) => {
        const card = e.target.closest(".pc-card, .stat-box");
        if (!card) return;
        if (!card.contains(e.relatedTarget)) card.style.transform = "";
    });

    document.addEventListener("DOMContentLoaded", () => {
        const hero = document.querySelector(".hero-strip");
        if (!hero || typeof THREE === "undefined") return;

        const box = document.createElement("div");
        box.id = "hero-3d-canvas";
        box.style.opacity = "0.55";
        hero.prepend(box);

        const scene = new THREE.Scene();
        const camera = new THREE.PerspectiveCamera(45, Math.max(1, hero.clientWidth) / Math.max(1, hero.clientHeight), 0.1, 100);
        camera.position.set(0, 0, 7);

        const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
        renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
        renderer.setSize(hero.clientWidth, hero.clientHeight);
        box.appendChild(renderer.domElement);

        // 3D hologrāfisks procesora / datu kodols labajā pusē
        const coreGroup = new THREE.Group();
        coreGroup.position.set(2.4, 0, -1.2);
        scene.add(coreGroup);

        const outerGeo = new THREE.IcosahedronGeometry(1.55, 1);
        const outerWire = new THREE.Mesh(
            outerGeo,
            new THREE.MeshBasicMaterial({ color: 0x38bdf8, wireframe: true, transparent: true, opacity: 0.24 })
        );
        const innerRing = new THREE.Mesh(
            new THREE.TorusGeometry(1.9, 0.02, 8, 48),
            new THREE.MeshBasicMaterial({ color: 0x10b981, transparent: true, opacity: 0.35 })
        );
        innerRing.rotation.x = 1.1;
        coreGroup.add(outerWire, innerRing);

        // 3D daļiņu mākonis visā platumā
        const count = 140;
        const pos = new Float32Array(count * 3);
        for (let i = 0; i < count; i++) {
            pos[i * 3] = (Math.random() - 0.5) * 14;
            pos[i * 3 + 1] = (Math.random() - 0.5) * 5;
            pos[i * 3 + 2] = (Math.random() - 0.5) * 6;
        }
        const pGeo = new THREE.BufferGeometry();
        pGeo.setAttribute("position", new THREE.BufferAttribute(pos, 3));
        const particles = new THREE.Points(
            pGeo,
            new THREE.PointsMaterial({ color: 0x38bdf8, size: 0.06, transparent: true, opacity: 0.55 })
        );
        scene.add(particles);

        let mx = 0, my = 0;
        window.addEventListener("mousemove", (e) => {
            mx = (e.clientX / window.innerWidth - 0.5) * 0.6;
            my = (e.clientY / window.innerHeight - 0.5) * 0.4;
        });

        window.addEventListener("resize", () => {
            if (hero.clientWidth > 0 && hero.clientHeight > 0) {
                camera.aspect = hero.clientWidth / hero.clientHeight;
                camera.updateProjectionMatrix();
                renderer.setSize(hero.clientWidth, hero.clientHeight);
            }
        });

        function animate() {
            requestAnimationFrame(animate);
            outerWire.rotation.y += 0.004;
            outerWire.rotation.x += 0.002;
            innerRing.rotation.z -= 0.006;
            particles.rotation.y += 0.0012;
            coreGroup.position.x += (2.4 + mx - coreGroup.position.x) * 0.04;
            coreGroup.position.y += (-my - coreGroup.position.y) * 0.04;
            renderer.render(scene, camera);
        }
        animate();
    });
})();