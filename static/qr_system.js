// Autors: Guntis Šenvalds
(function () {
    if (document.getElementById("db-qr-hub")) return;

    function buildConfigUrl() {
        const origin = window.location.origin;
        if (window.location.pathname.startsWith("/bunkurs-admin")) {
            return origin + "/";
        }
        const selectors = Array.from(document.querySelectorAll("select"));
        const picks = [];
        for (const sel of selectors) {
            if (sel.id && (sel.id.includes("cpu") || sel.id.includes("gpu") || sel.id.includes("ram") || sel.id.includes("ssd") || sel.id.includes("storage"))) {
                if (sel.value) picks.push(sel.id.replace(/^cfg[-_]?/, "") + ":" + sel.value);
            }
        }
        if (!picks.length) return origin + "/";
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
        btn.textContent = "QR kods";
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
                <h2 style="margin:0.35rem 0 0;font-size:1.35rem;color:#f8fafc;">QR kodu centrs, kvīšu biļetes un skeneris</h2>
            </div>
            <button id="qr-cam-toggle" type="button" style="padding:0.55rem 1rem;border-radius:10px;border:1px solid #38bdf8;background:rgba(56,189,248,0.16);color:#e0f2fe;font-weight:600;cursor:pointer;">Skenēt QR ar kameru</button>
        </div>

        <div id="qr-scanner-panel" style="display:none;margin-bottom:1.25rem;padding:1rem;border-radius:12px;background:rgba(2,6,23,0.65);border:1px dashed rgba(56,189,248,0.45);text-align:center;">
            <video id="qr-video" playsinline style="display:none;max-width:320px;width:100%;margin:0 auto;border-radius:10px;background:#000;"></video>
            <p id="qr-scan-status" style="margin:0.6rem 0 0;font-size:0.88rem;color:#94a3b8;">Pavērs kameru pret Datoru Bunkurs QR kodu...</p>
            <button id="qr-scan-close" type="button" style="display:none;margin-top:0.65rem;padding:0.38rem 0.85rem;border-radius:8px;border:1px solid rgba(148,163,184,0.35);background:rgba(30,41,59,0.9);color:#e2e8f0;font-size:0.8rem;cursor:pointer;">Aizvērt</button>
        </div>

        <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(290px,1fr));gap:1.15rem;">
            <div style="padding:1.1rem;border-radius:12px;background:rgba(15,23,42,0.75);border:1px solid rgba(148,163,184,0.16);">
                <h3 style="margin:0 0 0.4rem;font-size:1.05rem;color:#38bdf8;">1. Veikala un 3D PC koplietošana</h3>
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
                <h3 style="margin:0 0 0.4rem;font-size:1.05rem;color:#34d399;">2. Kvīšu un PC pasu QR biļete</h3>
                <p style="margin:0 0 0.75rem;font-size:0.84rem;color:#94a3b8;">Izvēlies dokumenta veidu un ievadi tā kodu vai ID, lai iegūtu elektronisko QR biļeti.</p>
                <div style="display:flex;gap:0.45rem;margin-bottom:0.65rem;">
                    <select id="qr-doc-type" style="padding:0.45rem;border-radius:8px;background:#0f172a;color:#f8fafc;border:1px solid rgba(148,163,184,0.3);font-size:0.82rem;">
                        <option value="receipt">Remonta kvīts</option>
                        <option value="order">Pasūtījuma čeks</option>
                        <option value="certificate">PC 3D sertifikāts</option>
                    </select>
                    <input id="qr-doc-code" type="text" value="DB-1001" placeholder="Kods" style="flex:1;min-width:80px;padding:0.45rem 0.6rem;border-radius:8px;background:#0f172a;color:#f8fafc;border:1px solid rgba(148,163,184,0.3);font-size:0.84rem;">
                </div>
                <p id="qr-doc-hint" style="margin:-0.25rem 0 0.6rem;font-size:0.78rem;color:#94a3b8;">Remonta kvīts kods, piem., DB-1001</p>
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
                <h3 style="margin:0 0 0.4rem;font-size:1.05rem;color:#fbbf24;">3. Pielāgots QR ģenerators</h3>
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

    const DOC_META = {
        receipt: {
            defaultCode: "DB-1001",
            placeholder: "Kods (piem., DB-1001)",
            hint: "Remonta kvīts kods, piem., DB-1001",
            numericOnly: false
        },
        order: {
            defaultCode: "1",
            placeholder: "ID (piem., 1)",
            hint: "Pasūtījuma skaitliskais ID, piem., 1",
            numericOnly: true
        },
        certificate: {
            defaultCode: "1",
            placeholder: "ID (piem., 1)",
            hint: "Datora (PC) skaitliskais ID, piem., 1",
            numericOnly: true
        }
    };

    function updateTicketQr() {
        const typeEl = document.getElementById("qr-doc-type");
        const codeEl = document.getElementById("qr-doc-code");
        const hintEl = document.getElementById("qr-doc-hint");
        const linkEl = document.getElementById("qr-open-ticket");
        const boxEl = document.getElementById("qr-ticket-box");
        const type = typeEl.value;
        const meta = DOC_META[type] || DOC_META.receipt;
        codeEl.placeholder = meta.placeholder;

        const raw = (codeEl.value || "").trim();
        let code = "";
        if (meta.numericOnly) {
            if (!/^\d+$/.test(raw) || Number(raw) <= 0) {
                if (hintEl) {
                    hintEl.textContent = "Šim dokumentam jāievada skaitlisks ID (piem., 1).";
                    hintEl.style.color = "#f87171";
                }
                linkEl.href = "#";
                linkEl.setAttribute("aria-disabled", "true");
                linkEl.style.opacity = "0.5";
                linkEl.style.pointerEvents = "none";
                boxEl.innerHTML = "<span style='font-size:0.75rem;color:#64748b;text-align:center;padding:0.25rem;'>Ievadi ID<br>(piem., 1)</span>";
                return;
            }
            code = String(Number(raw));
        } else {
            code = (raw || meta.defaultCode).toUpperCase();
        }

        if (hintEl) {
            hintEl.textContent = meta.hint;
            hintEl.style.color = "";
        }
        const path = "/" + type + "/" + encodeURIComponent(code);
        const url = window.location.origin + path;
        linkEl.href = path;
        linkEl.removeAttribute("aria-disabled");
        linkEl.style.opacity = "";
        linkEl.style.pointerEvents = "";
        renderQrInto("qr-ticket-box", url, 116);
    }
    document.getElementById("qr-doc-type").addEventListener("change", () => {
        const type = document.getElementById("qr-doc-type").value;
        const codeEl = document.getElementById("qr-doc-code");
        const meta = DOC_META[type] || DOC_META.receipt;
        const cur = (codeEl.value || "").trim();
        if (!cur || (meta.numericOnly && !/^\d+$/.test(cur)) || (!meta.numericOnly && /^\d+$/.test(cur))) {
            codeEl.value = meta.defaultCode;
        }
        updateTicketQr();
    });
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
        const btn = e.target;
        try {
            if (navigator.clipboard && window.isSecureContext) {
                await navigator.clipboard.writeText(currentShareUrl);
            } else {
                const ta = document.createElement("textarea");
                ta.value = currentShareUrl;
                ta.style.position = "fixed";
                ta.style.opacity = "0";
                document.body.appendChild(ta);
                ta.select();
                document.execCommand("copy");
                ta.remove();
            }
            btn.textContent = "Nokopēts!";
            setTimeout(() => { btn.textContent = "Kopēt saiti"; }, 1800);
        } catch (_) {
            btn.textContent = "Neizdevās";
            setTimeout(() => { btn.textContent = "Kopēt saiti"; }, 1800);
        }
    });

    document.getElementById("qr-dl-share").addEventListener("click", () => downloadSvgFromContainer("qr-share-box", "datoru-bunkurs-qr.svg"));
    document.getElementById("qr-gen-ticket").addEventListener("click", updateTicketQr);
    document.getElementById("qr-dl-ticket").addEventListener("click", () => downloadSvgFromContainer("qr-ticket-box", "datoru-bunkurs-bilete-qr.svg"));
    document.getElementById("qr-gen-custom").addEventListener("click", updateCustomQr);
    document.getElementById("qr-dl-custom").addEventListener("click", () => downloadSvgFromContainer("qr-custom-box", "datoru-bunkurs-custom-qr.svg"));

    let camStream = null;
    let camBusy = false;
    const camToggleBtn = document.getElementById("qr-cam-toggle");
    const camPanel = document.getElementById("qr-scanner-panel");
    const camStatus = document.getElementById("qr-scan-status");
    const camVideo = document.getElementById("qr-video");
    const camCloseBtn = document.getElementById("qr-scan-close");

    function stopCameraStream() {
        if (camStream) {
            camStream.getTracks().forEach(t => t.stop());
            camStream = null;
        }
        camVideo.srcObject = null;
        camVideo.style.display = "none";
    }

    function closeCameraPanel() {
        stopCameraStream();
        camPanel.style.display = "none";
        camCloseBtn.style.display = "none";
        camStatus.style.color = "";
        camToggleBtn.textContent = "Skenēt QR ar kameru";
        camToggleBtn.disabled = false;
    }

    function showCameraError(message) {
        stopCameraStream();
        camPanel.style.display = "block";
        camStatus.textContent = message;
        camStatus.style.color = "#f87171";
        camCloseBtn.style.display = "inline-block";
        camToggleBtn.textContent = "Skenēt QR ar kameru";
        camToggleBtn.disabled = false;
    }

    function translateCameraError(err) {
        const name = (err && err.name) ? err.name : "";
        const msg = (err && err.message) ? err.message.toLowerCase() : "";
        if (name === "NotAllowedError" || name === "PermissionDeniedError" || msg.includes("denied") || msg.includes("dismiss")) {
            if (msg.includes("dismiss")) {
                return "Kameras atļaujas logs tika aizvērts. Lai skenētu QR kodu, nospied 'Skenēt QR ar kameru' vēlreiz un izvēlies 'Atļaut'.";
            }
            return "Piekļuve kamerai ir bloķēta. Pārlūka adreses joslā noklikšķini uz vietnes iestatījumu ikonas (pie adreses), atļauj 'Kamera' un pārlādē lapu.";
        }
        if (name === "NotFoundError" || name === "DevicesNotFoundError") {
            return "Šajā ierīcē netika atrasta pieejama kamera.";
        }
        if (name === "NotReadableError" || name === "TrackStartError") {
            return "Kamera pašlaik tiek izmantota citā programmā. Aizver citu programmu un mēģini vēlreiz.";
        }
        if (name === "OverconstrainedError") {
            return "Neizdevās palaist izvēlēto kameru. Mēģini ar citu ierīci vai pārlūku.";
        }
        if (name === "SecurityError") {
            return "Kamera darbojas tikai drošā HTTPS savienojumā vai localhost vidē.";
        }
        if (name === "AbortError") {
            return "Kameras palaišana tika pārtraukta. Mēģini vēlreiz.";
        }
        return "Neizdevās piekļūt kamerai. Pārbaudi pārlūka kameras atļaujas un mēģini vēlreiz.";
    }

    camCloseBtn.addEventListener("click", closeCameraPanel);

    camToggleBtn.addEventListener("click", async () => {
        if (camBusy) return;
        if (camStream) {
            closeCameraPanel();
            return;
        }
        if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
            showCameraError("Šajā pārlūkā kamera nav pieejama. Izmanto modernu pārlūku (Chrome, Edge vai Safari) HTTPS savienojumā.");
            return;
        }
        camBusy = true;
        camToggleBtn.disabled = true;
        camToggleBtn.textContent = "Palaiž kameru...";
        camPanel.style.display = "block";
        camVideo.style.display = "none";
        camCloseBtn.style.display = "none";
        camStatus.style.color = "";
        camStatus.textContent = "Gaida kameras atļauju pārlūkā...";
        try {
            camStream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: "environment" } });
            camVideo.srcObject = camStream;
            camVideo.style.display = "block";
            await camVideo.play();
            camToggleBtn.textContent = "Aizvērt kameru";
            camStatus.textContent = "Pavērs kameru pret Datoru Bunkurs QR kodu...";
            if ("BarcodeDetector" in window) {
                const detector = new BarcodeDetector({ formats: ["qr_code"] });
                const scanLoop = async () => {
                    if (!camStream) return;
                    try {
                        const codes = await detector.detect(camVideo);
                        if (codes.length > 0 && codes[0].rawValue) {
                            const val = codes[0].rawValue;
                            camStatus.textContent = "Atpazīts QR: " + val;
                            if (val.startsWith("http://") || val.startsWith("https://")) {
                                stopCameraStream();
                                window.location.href = val;
                                return;
                            }
                        }
                    } catch (_) {}
                    requestAnimationFrame(scanLoop);
                };
                scanLoop();
            } else {
                camStatus.textContent = "Kamera aktīva. Tiešā skenēšana darbojas Chrome / Edge / Android pārlūkos.";
            }
        } catch (err) {
            showCameraError(translateCameraError(err));
        } finally {
            camBusy = false;
            camToggleBtn.disabled = false;
        }
    });

    restoreConfigFromUrl();
})();
