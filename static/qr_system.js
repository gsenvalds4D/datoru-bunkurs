// Autors: Guntis Šenvalds
(function () {
    if (document.getElementById("db-qr-hub")) return;

    function buildConfigUrl() {
        const origin = window.location.origin;
        const selectors = Array.from(document.querySelectorAll("select"));
        const picks = [];
        for (const sel of selectors) {
            if (sel.id && (sel.id.includes("cpu") || sel.id.includes("gpu") || sel.id.includes("ram") || sel.id.includes("ssd") || sel.id.includes("storage"))) {
                if (sel.value) picks.push(sel.id.replace(/^cfg[-_]?/, "") + ":" + sel.value);
            }
        }
        if (!picks.length) return origin;
        const encoded = encodeURIComponent(picks.join("|").slice(0, 58));
        return origin + "/?cfg=" + encoded;
    }

    function restoreConfigFromUrl() {
        const params = new URLSearchParams(window.location.search);
        const cfg = params.get("cfg");
        if (!cfg) return;
        const pairs = decodeURIComponent(cfg).split("|");
        for (const pair of pairs) {
            const idx = pair.indexOf(":");
            if (idx === -1) continue;
            const key = pair.slice(0, idx);
            const val = pair.slice(idx + 1);
            const sel = document.getElementById(key) || document.getElementById("cfg-" + key) || document.getElementById("cfg_" + key);
            if (sel) {
                sel.value = val;
                sel.dispatchEvent(new Event("change", { bubbles: true }));
            }
        }
    }

    function downloadSvgFromContainer(containerId, filename) {
        const box = document.getElementById(containerId);
        if (!box) return;
        const svg = box.querySelector("svg");
        if (!svg) return;
        const serializer = new XMLSerializer();
        const source = serializer.serializeToString(svg);
        const blob = new Blob([source], { type: "image/svg+xml;charset=utf-8" });
        const url = URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url;
        a.download = filename;
        document.body.appendChild(a);
        a.click();
        a.remove();
        setTimeout(() => URL.revokeObjectURL(url), 1000);
    }

    async function renderQrInto(containerId, text, size) {
        const box = document.getElementById(containerId);
        if (!box) return;
        const px = size || 132;
        box.style.width = (px + 16) + "px";
        box.style.height = (px + 16) + "px";
        try {
            const resp = await fetch("/api/qr?size=" + px + "&text=" + encodeURIComponent(text) + "&_t=" + Date.now());
            if (resp.ok) {
                const svgText = await resp.text();
                if (svgText && svgText.includes("<svg")) {
                    box.innerHTML = svgText;
                    const svgEl = box.querySelector("svg");
                    if (svgEl) {
                        svgEl.setAttribute("width", String(px));
                        svgEl.setAttribute("height", String(px));
                        svgEl.style.width = px + "px";
                        svgEl.style.height = px + "px";
                        svgEl.style.display = "block";
                    }
                    return;
                }
            }
        } catch (err) {
            console.warn("QR kļūda:", err);
        }
    }

    const header = document.querySelector("header, nav");
    if (header && !document.getElementById("nav-qr-btn")) {
        const btn = document.createElement("button");
        btn.id = "nav-qr-btn";
        btn.type = "button";
        btn.textContent = "QR Kods";
        btn.style.cssText = "margin-left:0;white-space:nowrap;flex-shrink:0;padding:0.45rem 0.85rem;border-radius:10px;border:1px solid #38bdf8;background:rgba(56,189,248,0.16);color:#38bdf8;font-weight:700;cursor:pointer;font-size:0.85rem;";
        btn.addEventListener("click", () => {
            const target = document.getElementById("db-qr-hub");
            if (target) target.scrollIntoView({ behavior: "smooth" });
        });
        (document.querySelector(".header-tools") || header).appendChild(btn);
    }

    const hub = document.createElement("section");
    hub.id = "db-qr-hub";
    hub.style.cssText = "width:calc(100% - 2rem);max-width:1560px;box-sizing:border-box;margin:2rem auto;padding:1.5rem;border-radius:16px;background:linear-gradient(145deg,rgba(15,23,42,0.96),rgba(30,41,59,0.92));border:1px solid rgba(56,189,248,0.35);color:#e2e8f0;box-shadow:0 16px 40px rgba(2,6,23,0.5);position:relative;z-index:5;";
    hub.innerHTML = `
        <div style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:0.75rem;margin-bottom:1.25rem;border-bottom:1px solid rgba(148,163,184,0.18);padding-bottom:0.85rem;">
            <div>
                <span style="display:inline-block;padding:0.2rem 0.6rem;border-radius:999px;background:rgba(56,189,248,0.15);color:#38bdf8;font-size:0.75rem;font-weight:700;letter-spacing:0.05em;">ISO/IEC 18004 QR SISTĒMA</span>
                <h2 style="margin:0.35rem 0 0;font-size:1.35rem;color:#f8fafc;">QR Kodu Centrs, Kvīšu Biļetes un Skeneris</h2>
            </div>
            <button id="qr-cam-toggle" type="button" style="padding:0.55rem 1rem;border-radius:10px;border:1px solid #38bdf8;background:rgba(56,189,248,0.16);color:#e0f2fe;font-weight:600;cursor:pointer;">Skenēt QR ar kameru</button>
        </div>

        <div id="qr-scanner-panel" style="display:none;margin-bottom:1.25rem;padding:1rem;border-radius:12px;background:rgba(2,6,23,0.65);border:1px dashed rgba(56,189,248,0.45);text-align:center;">
            <video id="qr-video" playsinline style="max-width:320px;width:100%;border-radius:10px;background:#000;"></video>
            <p id="qr-scan-status" style="margin:0.6rem 0 0;font-size:0.88rem;color:#94a3b8;">Pavērs kameru pret Datoru Bunkurs QR kodu...</p>
        </div>

        <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(290px,1fr));gap:1.15rem;">
            <div style="padding:1.1rem;border-radius:12px;background:rgba(15,23,42,0.75);border:1px solid rgba(148,163,184,0.16);">
                <h3 style="margin:0 0 0.4rem;font-size:1.05rem;color:#38bdf8;">1. Veikala & 3D PC Koplietošana</h3>
                <p style="margin:0 0 0.85rem;font-size:0.84rem;color:#94a3b8;">Noskenē telefonā, lai atvērtu veikalu vai aktuālo 3D datora salikumu.</p>
                <div style="display:flex;align-items:center;gap:1rem;">
                    <div id="qr-share-box" style="padding:8px;background:#fff;border-radius:10px;min-width:140px;min-height:140px;display:flex;align-items:center;justify-content:center;"></div>
                    <div style="display:flex;flex-direction:column;gap:0.5rem;flex:1;">
                        <button id="qr-refresh-cfg" type="button" style="padding:0.48rem 0.75rem;border-radius:8px;border:1px solid rgba(56,189,248,0.4);background:rgba(56,189,248,0.12);color:#bae6fd;cursor:pointer;font-size:0.82rem;">Atjaunot 3D saiti</button>
                        <button id="qr-copy-link" type="button" style="padding:0.48rem 0.75rem;border-radius:8px;border:1px solid rgba(148,163,184,0.3);background:rgba(30,41,59,0.9);color:#f8fafc;cursor:pointer;font-size:0.82rem;">Kopēt saiti</button>
                        <button id="qr-dl-share" type="button" style="padding:0.48rem 0.75rem;border-radius:8px;border:none;background:#0284c7;color:#fff;font-weight:600;cursor:pointer;font-size:0.82rem;">Lejupielādēt .SVG</button>
                    </div>
                </div>
            </div>

            <div style="padding:1.1rem;border-radius:12px;background:rgba(15,23,42,0.75);border:1px solid rgba(148,163,184,0.16);">
                <h3 style="margin:0 0 0.4rem;font-size:1.05rem;color:#34d399;">2. Kvīšu & PC Pasu QR Biļete</h3>
                <p style="margin:0 0 0.75rem;font-size:0.84rem;color:#94a3b8;">Ievadi numuru (piem., DB-1001), lai uzreiz iegūtu elektronisko QR biļeti.</p>
                <div style="display:flex;gap:0.45rem;margin-bottom:0.65rem;">
                    <select id="qr-doc-type" style="padding:0.45rem;border-radius:8px;background:#0f172a;color:#f8fafc;border:1px solid rgba(148,163,184,0.3);font-size:0.82rem;">
                        <option value="receipt">Remonta kvīts</option>
                        <option value="order">Pasūtījuma čeks</option>
                        <option value="certificate">PC 3D sertifikāts</option>
                    </select>
                    <input id="qr-doc-code" type="text" value="DB-1001" placeholder="Kods" style="flex:1;min-width:80px;padding:0.45rem 0.6rem;border-radius:8px;background:#0f172a;color:#f8fafc;border:1px solid rgba(148,163,184,0.3);font-size:0.84rem;">
                </div>
                <div style="display:flex;align-items:center;gap:1rem;">
                    <div id="qr-ticket-box" style="padding:8px;background:#fff;border-radius:10px;min-width:124px;min-height:124px;display:flex;align-items:center;justify-content:center;"></div>
                    <div style="display:flex;flex-direction:column;gap:0.5rem;flex:1;">
                        <button id="qr-gen-ticket" type="button" style="padding:0.48rem 0.75rem;border-radius:8px;border:none;background:#059669;color:#fff;font-weight:600;cursor:pointer;font-size:0.82rem;">Izveidot QR biļeti</button>
                        <a id="qr-open-ticket" href="/receipt/DB-1001" target="_blank" style="text-align:center;text-decoration:none;padding:0.48rem 0.75rem;border-radius:8px;border:1px solid rgba(52,211,153,0.4);color:#a7f3d0;font-size:0.82rem;">Atvērt dokumentu</a>
                        <button id="qr-dl-ticket" type="button" style="padding:0.45rem 0.75rem;border-radius:8px;border:1px solid rgba(148,163,184,0.3);background:rgba(30,41,59,0.9);color:#f8fafc;cursor:pointer;font-size:0.8rem;">Lejupielādēt .SVG</button>
                    </div>
                </div>
            </div>

            <div style="padding:1.1rem;border-radius:12px;background:rgba(15,23,42,0.75);border:1px solid rgba(148,163,184,0.16);">
                <h3 style="margin:0 0 0.4rem;font-size:1.05rem;color:#fbbf24;">3. Pielāgots QR Ģenerators</h3>
                <p style="margin:0 0 0.75rem;font-size:0.84rem;color:#94a3b8;">Izveido QR kodu rēķinam, Wi-Fi vai jebkurai saitei (līdz 100 simboliem).</p>
                <input id="qr-custom-input" type="text" maxlength="100" value="Datoru Bunkurs | Rēķins #2026-01" style="width:100%;box-sizing:border-box;margin-bottom:0.65rem;padding:0.45rem 0.6rem;border-radius:8px;background:#0f172a;color:#f8fafc;border:1px solid rgba(148,163,184,0.3);font-size:0.84rem;">
                <div style="display:flex;align-items:center;gap:1rem;">
                    <div id="qr-custom-box" style="padding:8px;background:#fff;border-radius:10px;min-width:124px;min-height:124px;display:flex;align-items:center;justify-content:center;"></div>
                    <div style="display:flex;flex-direction:column;gap:0.5rem;flex:1;">
                        <button id="qr-gen-custom" type="button" style="padding:0.48rem 0.75rem;border-radius:8px;border:none;background:#d97706;color:#fff;font-weight:600;cursor:pointer;font-size:0.82rem;">Ģenerēt QR</button>
                        <button id="qr-dl-custom" type="button" style="padding:0.48rem 0.75rem;border-radius:8px;border:1px solid rgba(148,163,184,0.3);background:rgba(30,41,59,0.9);color:#f8fafc;cursor:pointer;font-size:0.82rem;">Lejupielādēt .SVG</button>
                    </div>
                </div>
            </div>
        </div>
    `;

    const footer = document.querySelector("footer");
    if (footer && footer.parentNode) {
        footer.parentNode.insertBefore(hub, footer);
    } else {
        document.body.appendChild(hub);
    }

    let currentShareUrl = buildConfigUrl();
    renderQrInto("qr-share-box", currentShareUrl, 132);

    function updateTicketQr() {
        const type = document.getElementById("qr-doc-type").value;
        const code = (document.getElementById("qr-doc-code").value || "DB-1001").trim().toUpperCase();
        const url = window.location.origin + "/" + type + "/" + encodeURIComponent(code);
        document.getElementById("qr-open-ticket").href = "/" + type + "/" + encodeURIComponent(code);
        renderQrInto("qr-ticket-box", url, 116);
    }
    updateTicketQr();

    function updateCustomQr() {
        const val = (document.getElementById("qr-custom-input").value || window.location.origin).trim();
        renderQrInto("qr-custom-box", val, 116);
    }
    updateCustomQr();

    document.getElementById("qr-refresh-cfg").addEventListener("click", () => {
        currentShareUrl = buildConfigUrl();
        renderQrInto("qr-share-box", currentShareUrl, 132);
    });

    document.getElementById("qr-copy-link").addEventListener("click", async (e) => {
        currentShareUrl = buildConfigUrl();
        try {
            await navigator.clipboard.writeText(currentShareUrl);
            e.target.textContent = "Nokopēts!";
            setTimeout(() => { e.target.textContent = "Kopēt saiti"; }, 1800);
        } catch (_) {}
    });

    document.getElementById("qr-dl-share").addEventListener("click", () => downloadSvgFromContainer("qr-share-box", "datoru-bunkurs-qr.svg"));
    document.getElementById("qr-gen-ticket").addEventListener("click", updateTicketQr);
    document.getElementById("qr-dl-ticket").addEventListener("click", () => downloadSvgFromContainer("qr-ticket-box", "datoru-bunkurs-bilete-qr.svg"));
    document.getElementById("qr-gen-custom").addEventListener("click", updateCustomQr);
    document.getElementById("qr-dl-custom").addEventListener("click", () => downloadSvgFromContainer("qr-custom-box", "datoru-bunkurs-custom-qr.svg"));

    let camStream = null;
    document.getElementById("qr-cam-toggle").addEventListener("click", async (e) => {
        const panel = document.getElementById("qr-scanner-panel");
        const status = document.getElementById("qr-scan-status");
        const video = document.getElementById("qr-video");
        if (camStream) {
            camStream.getTracks().forEach(t => t.stop());
            camStream = null;
            panel.style.display = "none";
            e.target.textContent = "Skenēt QR ar kameru";
            return;
        }
        panel.style.display = "block";
        e.target.textContent = "Aizvērt kameru";
        if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
            status.textContent = "Šajā pārlūkā kamera nav pieejama.";
            return;
        }
        try {
            camStream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: "environment" } });
            video.srcObject = camStream;
            await video.play();
            if ("BarcodeDetector" in window) {
                const detector = new BarcodeDetector({ formats: ["qr_code"] });
                const scanLoop = async () => {
                    if (!camStream) return;
                    try {
                        const codes = await detector.detect(video);
                        if (codes.length > 0 && codes[0].rawValue) {
                            const val = codes[0].rawValue;
                            status.textContent = "Atpazīts QR: " + val;
                            if (val.startsWith("http://") || val.startsWith("https://")) {
                                window.location.href = val;
                                return;
                            }
                        }
                    } catch (_) {}
                    requestAnimationFrame(scanLoop);
                };
                scanLoop();
            } else {
                status.textContent = "Kamera aktīva. Tiešā skenēšana strādā Chrome / Edge / Android pārlūkos.";
            }
        } catch (err) {
            status.textContent = "Neizdevās piekļūt kamerai: " + err.message;
        }
    });

    restoreConfigFromUrl();
})();
