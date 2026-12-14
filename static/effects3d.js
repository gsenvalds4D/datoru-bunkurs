(function () {
    // 1. 3D Tilt + gaismas atspīdums veikala kartītēm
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
        if (!card.contains(e.relatedTarget)) {
            card.style.transform = "";
        }
    });

    // 2. Telpisks 3D viļņu režģis sākumlapas augšdaļā
    document.addEventListener("DOMContentLoaded", () => {
        const hero = document.querySelector(".hero-strip");
        if (!hero) return;
        const canvas = document.createElement("canvas");
        canvas.id = "hero-3d-canvas";
        hero.prepend(canvas);

        const ctx = canvas.getContext("2d");
        let t = 0;

        function resize() {
            canvas.width = hero.clientWidth;
            canvas.height = hero.clientHeight;
        }
        window.addEventListener("resize", resize);
        resize();

        function draw() {
            t += 0.025;
            ctx.clearRect(0, 0, canvas.width, canvas.height);
            ctx.strokeStyle = "rgba(56, 189, 248, 0.22)";
            ctx.lineWidth = 1;

            const cols = 18;
            const rows = 7;
            const spacingX = canvas.width / cols;
            const spacingY = canvas.height / rows;

            for (let r = 0; r <= rows; r++) {
                ctx.beginPath();
                for (let c = 0; c <= cols; c++) {
                    const x = c * spacingX;
                    const wave = Math.sin(c * 0.45 + t + r * 0.6) * 7;
                    const y = r * spacingY + wave;
                    if (c === 0) ctx.moveTo(x, y);
                    else ctx.lineTo(x, y);
                }
                ctx.stroke();
            }
            requestAnimationFrame(draw);
        }
        draw();
    });
})();