// Autors: Guntis Šenvalds
(function () {
    if (document.getElementById("db-pro-toolbar")) return;

    // A. Poga "Instalet App" augseja izvelne
    const header = document.querySelector("header, nav");
    let deferredPrompt = null;
    window.addEventListener("beforeinstallprompt", (e) => {
        e.preventDefault();
        deferredPrompt = e;
    });

    if (header && !document.getElementById("nav-install-btn")) {
        const instBtn = document.createElement("button");
        instBtn.id = "nav-install-btn";
        instBtn.type = "button";
        instBtn.textContent = "Instalēt App";
        instBtn.style.cssText = "margin-left:0;white-space:nowrap;flex-shrink:0;padding:0.45rem 0.8rem;border-radius:10px;border:1px solid #34d399;background:rgba(16,185,129,0.15);color:#6ee7b7;font-weight:700;cursor:pointer;font-size:0.82rem;";
        instBtn.addEventListener("click", async () => {
            if (deferredPrompt) {
                deferredPrompt.prompt();
                await deferredPrompt.userChoice;
                deferredPrompt = null;
            } else {
                alert("Lai uzinstalētu Datoru Bunkurs kā lietotni:\n\n Android (Chrome): nospied izvēlni () -> 'Instalēt lietotni'\n iPhone (Safari): nospied Share pogu apakšā -> 'Add to Home Screen'\n Datorā (Chrome/Edge): nospied instalēšanas ikonu adreses joslas labajā pusē.");
            }
        });
        (document.querySelector(".header-tools") || header).appendChild(instBtn);
    }

    // B. Prezentacijas un tames riku josla
    const bar = document.createElement("div");
    bar.id = "db-pro-toolbar";
    bar.style.cssText = "max-width:1160px;margin:1.25rem auto 0;padding:0.85rem 1.25rem;border-radius:14px;background:rgba(15,23,42,0.88);border:1px solid rgba(148,163,184,0.22);display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:0.75rem;color:#e2e8f0;";
    bar.innerHTML = `
        <div style="font-size:0.88rem;color:#cbd5e1;">
            <strong style="color:#38bdf8;">Prezentācijas un tāmes rīki:</strong> ātrā formu aizpilde un A4 specifikācija ar QR kodu
        </div>
        <div style="display:flex;flex-wrap:wrap;gap:0.55rem;">
            <button id="db-demo-fill-btn" type="button" style="padding:0.48rem 0.9rem;border-radius:9px;border:1px solid #fbbf24;background:rgba(245,158,11,0.16);color:#fde68a;font-weight:600;cursor:pointer;font-size:0.83rem;">1 klikšķa Demo dati</button>
            <button id="db-print-quote-btn" type="button" style="padding:0.48rem 0.9rem;border-radius:9px;border:none;background:#0284c7;color:#fff;font-weight:600;cursor:pointer;font-size:0.83rem;">Drukāt A4 tāmi (PDF)</button>
        </div>
    `;

    const qrHub = document.getElementById("db-qr-hub");
    const footer = document.querySelector("footer");
    if (qrHub && qrHub.parentNode) {
        qrHub.parentNode.insertBefore(bar, qrHub);
    } else if (footer && footer.parentNode) {
        footer.parentNode.insertBefore(bar, footer);
    } else {
        document.body.appendChild(bar);
    }

    // Demo datu aizpilde tukšajos laukos
    document.getElementById("db-demo-fill-btn").addEventListener("click", (e) => {
        const inputs = document.querySelectorAll("input, textarea");
        let filled = 0;
        inputs.forEach((el) => {
            if (el.disabled || el.readOnly || el.type === "hidden" || el.type === "submit" || el.type === "button" || el.type === "checkbox" || el.type === "radio") return;
            if (el.id && el.id.startsWith("qr-")) return;
            if (el.value && el.value.trim().length > 0) return;

            const hint = ((el.name || "") + " " + (el.id || "") + " " + (el.placeholder || "")).toLowerCase();
            if (el.type === "email" || hint.includes("epast") || hint.includes("email")) {
                el.value = "demo.klients@datorubunkurs.lv";
            } else if (el.type === "tel" || hint.includes("talr") || hint.includes("phone") || hint.includes("tel")) {
                el.value = "+371 0000 0000";
            } else if (hint.includes("vards") || hint.includes("name") || hint.includes("klients")) {
                el.value = "Jānis Bērziņš (Demo)";
            } else if (hint.includes("model") || hint.includes("ieric") || hint.includes("device")) {
                el.value = "ASUS ROG Strix G16 / RTX 4070";
            } else if (el.tagName === "TEXTAREA" || hint.includes("aprakst") || hint.includes("problem") || hint.includes("piezim")) {
                if (!el.closest("#shop-section, .filters, .search-bar")) { el.value = "Profesionāla dzesēšanas sistēmas tīrīšana, termopastas maiņa un 3D slodzes tests."; }
            } else if (el.type === "text") {
                if (!el.closest("#shop-section, .filters, .search-bar") && el.type !== "search" && !/search|mekl/i.test(el.id + el.name + el.placeholder)) { el.value = "Jānis Bērziņš"; }
            } else {
                return;
            }
            el.dispatchEvent(new Event("input", { bubbles: true }));
            el.dispatchEvent(new Event("change", { bubbles: true }));
            filled++;
        });
        const orig = e.target.textContent;
        e.target.textContent = filled > 0 ? "Aizpildīti " + filled + " lauki!" : "Visi lauki jau aizpildīti";
        setTimeout(() => { e.target.textContent = orig; }, 2200);
    });

    // Drukajama A4 tame ar QR kodu
    document.getElementById("db-print-quote-btn").addEventListener("click", () => {
        const picks = [];
        const cfgLabels = {
            "cfg-cpu": "Procesors (CPU)",
            "cfg-gpu": "Videokarte (GPU)",
            "cfg-ram": "Operatīvā atmiņa (RAM)",
            "cfg-storage": "Datu nesējs (SSD / HDD)",
            "cfg-psu": "Barošanas bloks (PSU) un korpuss",
            "cfg-psu_case": "Barošanas bloks (PSU) un korpuss"
        };
        document.querySelectorAll("select[id^='cfg-']").forEach((sel) => {
            const opt = sel.options[sel.selectedIndex];
            if (opt && opt.text) {
                const label = cfgLabels[sel.id] || sel.id.replace(/^cfg[-_]?/i, "").toUpperCase();
                picks.push("<tr><td style='padding:8px;border-bottom:1px solid #cbd5e1;'><strong>" + label + "</strong></td><td style='padding:8px;border-bottom:1px solid #cbd5e1;'>" + opt.text + "</td></tr>");
            }
        });
        const rowsHtml = picks.length
            ? picks.join("")
            : "<tr><td colspan='2' style='padding:10px;color:#475569;'>Standarta Datoru Bunkurs 3D platformas demonstrācijas komplektācija.</td></tr>";

        const pageUrl = window.location.href;
        const qrSrc = window.location.origin + "/api/qr?size=120&text=" + encodeURIComponent(pageUrl);
        const now = new Date().toLocaleDateString("lv-LV");

        const win = window.open("", "_blank", "width=820,height=900");
        if (!win) return;
        win.document.write(`<!DOCTYPE html><html lang="lv"><head><meta charset="utf-8"><title>Datoru Bunkurs — A4 Tāme</title></head>
        <body style="font-family:Segoe UI,Arial,sans-serif;color:#0f172a;padding:32px;max-width:740px;margin:auto;">
            <div style="display:flex;justify-content:space-between;align-items:center;border-bottom:2px solid #0284c7;padding-bottom:16px;margin-bottom:20px;">
                <div>
                    <h1 style="margin:0;font-size:22px;color:#0f172a;">DATORU BUNKURS — Tehniskā Tāme</h1>
                    <p style="margin:4px 0 0;font-size:13px;color:#475569;">Datums: ${now} &bull; Autors: <strong>Guntis Šenvalds</strong></p>
                </div>
                <img src="${qrSrc}" alt="QR" style="width:96px;height:96px;border:1px solid #cbd5e1;padding:4px;border-radius:6px;">
            </div>
            <table style="width:100%;border-collapse:collapse;font-size:14px;margin-bottom:24px;">
                <thead><tr style="background:#f1f5f9;text-align:left;"><th style="padding:8px;border-bottom:2px solid #94a3b8;">Sadaļa</th><th style="padding:8px;border-bottom:2px solid #94a3b8;">Izvēlētais aprīkojums</th></tr></thead>
                <tbody>${rowsHtml}</tbody>
            </table>
            <p style="font-size:12px;color:#64748b;border-top:1px solid #e2e8f0;padding-top:12px;">
                Mācību un demonstrācijas projekts (https://datoru-bunkurs.onrender.com). Noskenē QR kodu, lai atvērtu projektu telefonā.
            </p>
            <script>window.onload = function(){ window.print(); };<\/script>
        </body></html>`);
        win.document.close();
    });
})();

/* === DEMO_PARAM_GUARD === */
document.addEventListener("DOMContentLoaded", () => {
    const isDemo = new URLSearchParams(window.location.search).get("demo") === "1";
    const demoBtn = document.getElementById("db-demo-fill-btn");
    if (demoBtn && !isDemo) {
        demoBtn.style.display = "none";
    }
});
