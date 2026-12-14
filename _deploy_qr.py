import os, re, subprocess

author = "Guntis \u0160envalds"

# 1. Atjauno qr_svg.py (ISO/IEC 18004 versijas 1-5, lidz 106 baitiem)
qr_py = f'''# Autors: {author}
# ISO/IEC 18004 QR Code (Byte mode, Error Correction L, Versions 1-5) SVG \u0123enerators

_VERSIONS = {{
    1: (21, 19, 7, None),
    2: (25, 34, 10, 18),
    3: (29, 55, 15, 22),
    4: (33, 80, 20, 26),
    5: (37, 108, 26, 30),
}}

_GF_EXP = [0] * 512
_GF_LOG = [0] * 256
_x = 1
for _i in range(255):
    _GF_EXP[_i] = _x
    _GF_LOG[_x] = _i
    _x <<= 1
    if _x & 0x100:
        _x ^= 0x11D
for _i in range(255, 512):
    _GF_EXP[_i] = _GF_EXP[_i - 255]


def _gf_mul(a: int, b: int) -> int:
    if a == 0 or b == 0:
        return 0
    return _GF_EXP[_GF_LOG[a] + _GF_LOG[b]]


def _rs_ec(data: list, ec_len: int) -> list:
    gen = [1]
    for i in range(ec_len):
        new_gen = [0] * (len(gen) + 1)
        factor = _GF_EXP[i]
        for j, c in enumerate(gen):
            new_gen[j] ^= c
            new_gen[j + 1] ^= _gf_mul(c, factor)
        gen = new_gen

    res = list(data) + [0] * ec_len
    for i in range(len(data)):
        coef = res[i]
        if coef != 0:
            for j in range(1, len(gen)):
                res[i + j] ^= _gf_mul(gen[j], coef)
    return res[len(data):]


def _encode_data(raw: bytes) -> tuple:
    ver = 5
    for v in (1, 2, 3, 4, 5):
        if len(raw) + 2 <= _VERSIONS[v][1]:
            ver = v
            break
    size, data_cap, ec_len, align = _VERSIONS[ver]
    payload = raw[: data_cap - 2]

    bits = [0, 1, 0, 0]
    for b in range(7, -1, -1):
        bits.append((len(payload) >> b) & 1)
    for byte in payload:
        for b in range(7, -1, -1):
            bits.append((byte >> b) & 1)

    max_bits = data_cap * 8
    for _ in range(min(4, max_bits - len(bits))):
        bits.append(0)
    while len(bits) % 8 != 0:
        bits.append(0)

    codewords = []
    for i in range(0, len(bits), 8):
        val = 0
        for bit in bits[i : i + 8]:
            val = (val << 1) | bit
        codewords.append(val)

    pad_bytes = (0xEC, 0x11)
    idx = 0
    while len(codewords) < data_cap:
        codewords.append(pad_bytes[idx % 2])
        idx += 1

    full_cw = codewords + _rs_ec(codewords, ec_len)
    out_bits = []
    for cw in full_cw:
        for b in range(7, -1, -1):
            out_bits.append((cw >> b) & 1)
    if ver > 1:
        out_bits.extend([0] * 7)
    return ver, size, align, out_bits


def _build_matrix(size: int, align, bits: list) -> list:
    grid = [[None] * size for _ in range(size)]
    func = [[False] * size for _ in range(size)]

    def set_mod(r: int, c: int, val: int):
        if 0 <= r < size and 0 <= c < size:
            grid[r][c] = val
            func[r][c] = True

    def place_finder(r0: int, c0: int):
        for dr in range(-1, 8):
            for dc in range(-1, 8):
                r, c = r0 + dr, c0 + dc
                if 0 <= r < size and 0 <= c < size:
                    if dr in (-1, 7) or dc in (-1, 7):
                        set_mod(r, c, 0)
                    elif dr in (0, 6) or dc in (0, 6) or (2 <= dr <= 4 and 2 <= dc <= 4):
                        set_mod(r, c, 1)
                    else:
                        set_mod(r, c, 0)

    place_finder(0, 0)
    place_finder(0, size - 7)
    place_finder(size - 7, 0)

    if align is not None:
        for dr in range(-2, 3):
            for dc in range(-2, 3):
                val = 1 if (abs(dr) == 2 or abs(dc) == 2 or (dr == 0 and dc == 0)) else 0
                set_mod(align + dr, align + dc, val)

    for i in range(8, size - 8):
        set_mod(6, i, 1 if i % 2 == 0 else 0)
        set_mod(i, 6, 1 if i % 2 == 0 else 0)

    set_mod(size - 8, 8, 1)

    fmt = 0x77C4
    fmt_bits = [(fmt >> i) & 1 for i in range(14, -1, -1)]
    coords1 = [(8, 0), (8, 1), (8, 2), (8, 3), (8, 4), (8, 5), (8, 7), (8, 8), (7, 8), (5, 8), (4, 8), (3, 8), (2, 8), (1, 8), (0, 8)]
    coords2 = [(size - 1 - i, 8) for i in range(7)] + [(8, size - 8 + i) for i in range(8)]
    for bit, (r, c) in zip(fmt_bits, coords1):
        set_mod(r, c, bit)
    for bit, (r, c) in zip(fmt_bits, coords2):
        set_mod(r, c, bit)

    bit_idx = 0
    col = size - 1
    upward = True
    while col > 0:
        if col == 6:
            col -= 1
        rows = range(size - 1, -1, -1) if upward else range(size)
        for r in rows:
            for dc in (0, -1):
                c = col + dc
                if not func[r][c]:
                    b = bits[bit_idx] if bit_idx < len(bits) else 0
                    bit_idx += 1
                    grid[r][c] = b ^ (1 if (r + c) % 2 == 0 else 0)
        upward = not upward
        col -= 2
    return grid


def generate_qr_svg(text: str, pixel_size: int = 96) -> str:
    _, size, align, bits = _encode_data(text.encode("utf-8"))
    grid = _build_matrix(size, align, bits)
    total = size + 4
    rects = []
    for r in range(size):
        for c in range(size):
            if grid[r][c] == 1:
                rects.append(f'<rect x="{{c + 2}}" y="{{r + 2}}" width="1" height="1"/>')
    body = "".join(rects)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{{pixel_size}}" height="{{pixel_size}}" '
        f'viewBox="0 0 {{total}} {{total}}" shape-rendering="crispEdges" aria-label="QR kods">'
        f'<rect width="{{total}}" height="{{total}}" fill="#ffffff"/>'
        f'<g fill="#0f172a">{{body}}</g></svg>'
    )
'''
with open("qr_svg.py", "w", encoding="utf-8", newline="\n") as f:
    f.write(qr_py)

# 2. Pievieno /api/qr marsrutu ieks app.py
with open("app.py", "r", encoding="utf-8") as f:
    app_txt = f.read()

if "/api/qr" not in app_txt:
    qr_route = '''

@app.route("/api/qr")
def api_qr_svg():
    from flask import Response
    raw_text = (request.args.get("text") or "").strip()
    rel_path = (request.args.get("path") or "").strip()
    try:
        size = max(64, min(360, int(request.args.get("size", 164))))
    except ValueError:
        size = 164
    if rel_path:
        base = request.host_url.rstrip("/")
        target = f"{base}/{rel_path.lstrip('/')}"
    elif raw_text:
        target = raw_text
    else:
        target = request.host_url.rstrip("/")
    svg = generate_qr_svg(target, pixel_size=size)
    return Response(svg, mimetype="image/svg+xml")
'''
    if 'if __name__ == "__main__":' in app_txt:
        app_txt = app_txt.replace('if __name__ == "__main__":', qr_route + '\n\nif __name__ == "__main__":')
    else:
        app_txt += qr_route
    with open("app.py", "w", encoding="utf-8", newline="\n") as f:
        f.write(app_txt)

# 3. Izveido static/qr_system.js ar QR Kodu Centru, Skeneri un pogu izvelne
qr_js = f'''// Autors: {author}
(function () {{
    if (document.getElementById("db-qr-hub")) return;

    function buildConfigUrl() {{
        const origin = window.location.origin;
        const selectors = Array.from(document.querySelectorAll("select"));
        const picks = [];
        for (const sel of selectors) {{
            if (sel.id && (sel.id.includes("cpu") || sel.id.includes("gpu") || sel.id.includes("ram") || sel.id.includes("ssd") || sel.id.includes("storage"))) {{
                if (sel.value) picks.push(sel.id.replace(/^cfg[-_]?/, "") + ":" + sel.value);
            }}
        }}
        if (!picks.length) return origin;
        const encoded = encodeURIComponent(picks.join("|").slice(0, 58));
        return origin + "/?cfg=" + encoded;
    }}

    function restoreConfigFromUrl() {{
        const params = new URLSearchParams(window.location.search);
        const cfg = params.get("cfg");
        if (!cfg) return;
        const pairs = decodeURIComponent(cfg).split("|");
        for (const pair of pairs) {{
            const idx = pair.indexOf(":");
            if (idx === -1) continue;
            const key = pair.slice(0, idx);
            const val = pair.slice(idx + 1);
            const sel = document.getElementById(key) || document.getElementById("cfg-" + key) || document.getElementById("cfg_" + key);
            if (sel) {{
                sel.value = val;
                sel.dispatchEvent(new Event("change", {{ bubbles: true }}));
            }}
        }}
    }}

    function downloadSvgFromContainer(containerId, filename) {{
        const box = document.getElementById(containerId);
        if (!box) return;
        const svg = box.querySelector("svg");
        if (!svg) return;
        const serializer = new XMLSerializer();
        const source = serializer.serializeToString(svg);
        const blob = new Blob([source], {{ type: "image/svg+xml;charset=utf-8" }});
        const url = URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url;
        a.download = filename;
        document.body.appendChild(a);
        a.click();
        a.remove();
        setTimeout(() => URL.revokeObjectURL(url), 1000);
    }}

    async function renderQrInto(containerId, text, size) {{
        const box = document.getElementById(containerId);
        if (!box) return;
        const resp = await fetch("/api/qr?size=" + (size || 156) + "&text=" + encodeURIComponent(text));
        if (resp.ok) {{
            box.innerHTML = await resp.text();
        }}
    }}

    const header = document.querySelector("header, nav");
    if (header && !document.getElementById("nav-qr-btn")) {{
        const btn = document.createElement("button");
        btn.id = "nav-qr-btn";
        btn.type = "button";
        btn.textContent = "QR Kods";
        btn.style.cssText = "margin-left:0.5rem;padding:0.45rem 0.85rem;border-radius:10px;border:1px solid #38bdf8;background:rgba(56,189,248,0.16);color:#38bdf8;font-weight:700;cursor:pointer;font-size:0.85rem;";
        btn.addEventListener("click", () => {{
            const target = document.getElementById("db-qr-hub");
            if (target) target.scrollIntoView({{ behavior: "smooth" }});
        }});
        header.appendChild(btn);
    }}

    const hub = document.createElement("section");
    hub.id = "db-qr-hub";
    hub.style.cssText = "max-width:1160px;margin:2rem auto;padding:1.5rem;border-radius:16px;background:linear-gradient(145deg,rgba(15,23,42,0.96),rgba(30,41,59,0.92));border:1px solid rgba(56,189,248,0.35);color:#e2e8f0;box-shadow:0 16px 40px rgba(2,6,23,0.5);position:relative;z-index:5;";
    hub.innerHTML = `
        <div style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:0.75rem;margin-bottom:1.25rem;border-bottom:1px solid rgba(148,163,184,0.18);padding-bottom:0.85rem;">
            <div>
                <span style="display:inline-block;padding:0.2rem 0.6rem;border-radius:999px;background:rgba(56,189,248,0.15);color:#38bdf8;font-size:0.75rem;font-weight:700;letter-spacing:0.05em;">ISO/IEC 18004 QR SIST\u0112MA</span>
                <h2 style="margin:0.35rem 0 0;font-size:1.35rem;color:#f8fafc;">QR Kodu Centrs, Kv\u012b\u0161u Bi\u013cetes un Skeneris</h2>
            </div>
            <button id="qr-cam-toggle" type="button" style="padding:0.55rem 1rem;border-radius:10px;border:1px solid #38bdf8;background:rgba(56,189,248,0.16);color:#e0f2fe;font-weight:600;cursor:pointer;">Sken\u0113t QR ar kameru</button>
        </div>

        <div id="qr-scanner-panel" style="display:none;margin-bottom:1.25rem;padding:1rem;border-radius:12px;background:rgba(2,6,23,0.65);border:1px dashed rgba(56,189,248,0.45);text-align:center;">
            <video id="qr-video" playsinline style="max-width:320px;width:100%;border-radius:10px;background:#000;"></video>
            <p id="qr-scan-status" style="margin:0.6rem 0 0;font-size:0.88rem;color:#94a3b8;">Pav\u0113rs kameru pret Datoru Bunkurs QR kodu...</p>
        </div>

        <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(290px,1fr));gap:1.15rem;">
            <div style="padding:1.1rem;border-radius:12px;background:rgba(15,23,42,0.75);border:1px solid rgba(148,163,184,0.16);">
                <h3 style="margin:0 0 0.4rem;font-size:1.05rem;color:#38bdf8;">1. Veikala & 3D PC Koplieto\u0161ana</h3>
                <p style="margin:0 0 0.85rem;font-size:0.84rem;color:#94a3b8;">Nosken\u0113 telefon\u0101, lai atv\u0113rtu veikalu vai aktu\u0101lo 3D datora salikumu.</p>
                <div style="display:flex;align-items:center;gap:1rem;">
                    <div id="qr-share-box" style="padding:8px;background:#fff;border-radius:10px;min-width:140px;min-height:140px;display:flex;align-items:center;justify-content:center;"></div>
                    <div style="display:flex;flex-direction:column;gap:0.5rem;flex:1;">
                        <button id="qr-refresh-cfg" type="button" style="padding:0.48rem 0.75rem;border-radius:8px;border:1px solid rgba(56,189,248,0.4);background:rgba(56,189,248,0.12);color:#bae6fd;cursor:pointer;font-size:0.82rem;">Atjaunot 3D saiti</button>
                        <button id="qr-copy-link" type="button" style="padding:0.48rem 0.75rem;border-radius:8px;border:1px solid rgba(148,163,184,0.3);background:rgba(30,41,59,0.9);color:#f8fafc;cursor:pointer;font-size:0.82rem;">Kop\u0113t saiti</button>
                        <button id="qr-dl-share" type="button" style="padding:0.48rem 0.75rem;border-radius:8px;border:none;background:#0284c7;color:#fff;font-weight:600;cursor:pointer;font-size:0.82rem;">Lejupiel\u0101d\u0113t .SVG</button>
                    </div>
                </div>
            </div>

            <div style="padding:1.1rem;border-radius:12px;background:rgba(15,23,42,0.75);border:1px solid rgba(148,163,184,0.16);">
                <h3 style="margin:0 0 0.4rem;font-size:1.05rem;color:#34d399;">2. Kv\u012b\u0161u & PC Pasu QR Bi\u013cete</h3>
                <p style="margin:0 0 0.75rem;font-size:0.84rem;color:#94a3b8;">Ievadi numuru (piem., DB-1001), lai uzreiz ieg\u016btu elektronisko QR bi\u013ceti.</p>
                <div style="display:flex;gap:0.45rem;margin-bottom:0.65rem;">
                    <select id="qr-doc-type" style="padding:0.45rem;border-radius:8px;background:#0f172a;color:#f8fafc;border:1px solid rgba(148,163,184,0.3);font-size:0.82rem;">
                        <option value="receipt">Remonta kv\u012bts</option>
                        <option value="order">Pas\u016bt\u012bjuma \u010deks</option>
                        <option value="certificate">PC 3D sertifik\u0101ts</option>
                    </select>
                    <input id="qr-doc-code" type="text" value="DB-1001" placeholder="Kods" style="flex:1;min-width:80px;padding:0.45rem 0.6rem;border-radius:8px;background:#0f172a;color:#f8fafc;border:1px solid rgba(148,163,184,0.3);font-size:0.84rem;">
                </div>
                <div style="display:flex;align-items:center;gap:1rem;">
                    <div id="qr-ticket-box" style="padding:8px;background:#fff;border-radius:10px;min-width:124px;min-height:124px;display:flex;align-items:center;justify-content:center;"></div>
                    <div style="display:flex;flex-direction:column;gap:0.5rem;flex:1;">
                        <button id="qr-gen-ticket" type="button" style="padding:0.48rem 0.75rem;border-radius:8px;border:none;background:#059669;color:#fff;font-weight:600;cursor:pointer;font-size:0.82rem;">Izveidot QR bi\u013ceti</button>
                        <a id="qr-open-ticket" href="/receipt/DB-1001" target="_blank" style="text-align:center;text-decoration:none;padding:0.48rem 0.75rem;border-radius:8px;border:1px solid rgba(52,211,153,0.4);color:#a7f3d0;font-size:0.82rem;">Atv\u0113rt dokumentu</a>
                        <button id="qr-dl-ticket" type="button" style="padding:0.45rem 0.75rem;border-radius:8px;border:1px solid rgba(148,163,184,0.3);background:rgba(30,41,59,0.9);color:#f8fafc;cursor:pointer;font-size:0.8rem;">Lejupiel\u0101d\u0113t .SVG</button>
                    </div>
                </div>
            </div>

            <div style="padding:1.1rem;border-radius:12px;background:rgba(15,23,42,0.75);border:1px solid rgba(148,163,184,0.16);">
                <h3 style="margin:0 0 0.4rem;font-size:1.05rem;color:#fbbf24;">3. Piel\u0101gots QR \u0122enerators</h3>
                <p style="margin:0 0 0.75rem;font-size:0.84rem;color:#94a3b8;">Izveido QR kodu r\u0113\u0137inam, Wi-Fi vai jebkurai saitei (l\u012bdz 100 simboliem).</p>
                <input id="qr-custom-input" type="text" maxlength="100" value="Datoru Bunkurs | R\u0113\u0137ins #2026-01" style="width:100%;box-sizing:border-box;margin-bottom:0.65rem;padding:0.45rem 0.6rem;border-radius:8px;background:#0f172a;color:#f8fafc;border:1px solid rgba(148,163,184,0.3);font-size:0.84rem;">
                <div style="display:flex;align-items:center;gap:1rem;">
                    <div id="qr-custom-box" style="padding:8px;background:#fff;border-radius:10px;min-width:124px;min-height:124px;display:flex;align-items:center;justify-content:center;"></div>
                    <div style="display:flex;flex-direction:column;gap:0.5rem;flex:1;">
                        <button id="qr-gen-custom" type="button" style="padding:0.48rem 0.75rem;border-radius:8px;border:none;background:#d97706;color:#fff;font-weight:600;cursor:pointer;font-size:0.82rem;">\u0122ener\u0113t QR</button>
                        <button id="qr-dl-custom" type="button" style="padding:0.48rem 0.75rem;border-radius:8px;border:1px solid rgba(148,163,184,0.3);background:rgba(30,41,59,0.9);color:#f8fafc;cursor:pointer;font-size:0.82rem;">Lejupiel\u0101d\u0113t .SVG</button>
                    </div>
                </div>
            </div>
        </div>
    `;

    const footer = document.querySelector("footer");
    if (footer && footer.parentNode) {{
        footer.parentNode.insertBefore(hub, footer);
    }} else {{
        document.body.appendChild(hub);
    }}

    let currentShareUrl = buildConfigUrl();
    renderQrInto("qr-share-box", currentShareUrl, 132);

    function updateTicketQr() {{
        const type = document.getElementById("qr-doc-type").value;
        const code = (document.getElementById("qr-doc-code").value || "DB-1001").trim().toUpperCase();
        const url = window.location.origin + "/" + type + "/" + encodeURIComponent(code);
        document.getElementById("qr-open-ticket").href = "/" + type + "/" + encodeURIComponent(code);
        renderQrInto("qr-ticket-box", url, 116);
    }}
    updateTicketQr();

    function updateCustomQr() {{
        const val = (document.getElementById("qr-custom-input").value || window.location.origin).trim();
        renderQrInto("qr-custom-box", val, 116);
    }}
    updateCustomQr();

    document.getElementById("qr-refresh-cfg").addEventListener("click", () => {{
        currentShareUrl = buildConfigUrl();
        renderQrInto("qr-share-box", currentShareUrl, 132);
    }});

    document.getElementById("qr-copy-link").addEventListener("click", async (e) => {{
        currentShareUrl = buildConfigUrl();
        try {{
            await navigator.clipboard.writeText(currentShareUrl);
            e.target.textContent = "Nokop\u0113ts!";
            setTimeout(() => {{ e.target.textContent = "Kop\u0113t saiti"; }}, 1800);
        }} catch (_) {{}}
    }});

    document.getElementById("qr-dl-share").addEventListener("click", () => downloadSvgFromContainer("qr-share-box", "datoru-bunkurs-qr.svg"));
    document.getElementById("qr-gen-ticket").addEventListener("click", updateTicketQr);
    document.getElementById("qr-dl-ticket").addEventListener("click", () => downloadSvgFromContainer("qr-ticket-box", "datoru-bunkurs-bilete-qr.svg"));
    document.getElementById("qr-gen-custom").addEventListener("click", updateCustomQr);
    document.getElementById("qr-dl-custom").addEventListener("click", () => downloadSvgFromContainer("qr-custom-box", "datoru-bunkurs-custom-qr.svg"));

    let camStream = null;
    document.getElementById("qr-cam-toggle").addEventListener("click", async (e) => {{
        const panel = document.getElementById("qr-scanner-panel");
        const status = document.getElementById("qr-scan-status");
        const video = document.getElementById("qr-video");
        if (camStream) {{
            camStream.getTracks().forEach(t => t.stop());
            camStream = null;
            panel.style.display = "none";
            e.target.textContent = "Sken\u0113t QR ar kameru";
            return;
        }}
        panel.style.display = "block";
        e.target.textContent = "Aizv\u0113rt kameru";
        if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {{
            status.textContent = "\u0160aj\u0101 p\u0101rl\u016bk\u0101 kamera nav pieejama.";
            return;
        }}
        try {{
            camStream = await navigator.mediaDevices.getUserMedia({{ video: {{ facingMode: "environment" }} }});
            video.srcObject = camStream;
            await video.play();
            if ("BarcodeDetector" in window) {{
                const detector = new BarcodeDetector({{ formats: ["qr_code"] }});
                const scanLoop = async () => {{
                    if (!camStream) return;
                    try {{
                        const codes = await detector.detect(video);
                        if (codes.length > 0 && codes[0].rawValue) {{
                            const val = codes[0].rawValue;
                            status.textContent = "Atpaz\u012bts QR: " + val;
                            if (val.startsWith("http://") || val.startsWith("https://")) {{
                                window.location.href = val;
                                return;
                            }}
                        }}
                    }} catch (_) {{}}
                    requestAnimationFrame(scanLoop);
                }};
                scanLoop();
            }} else {{
                status.textContent = "Kamera akt\u012bva. Tie\u0161\u0101 sken\u0113\u0161ana str\u0101d\u0101 Chrome / Edge / Android p\u0101rl\u016bkos.";
            }}
        }} catch (err) {{
            status.textContent = "Neizdev\u0101s piek\u013c\u016bt kamerai: " + err.message;
        }}
    }});

    restoreConfigFromUrl();
}})();
'''
os.makedirs("static", exist_ok=True)
with open(os.path.join("static", "qr_system.js"), "w", encoding="utf-8", newline="\n") as f:
    f.write(qr_js)

# 4. Atjauno visus templates/*.html failus (autora paraksts kajene + qr_system.js)
for root, _, files in os.walk("templates"):
    for fn in files:
        if fn.endswith(".html"):
            p = os.path.join(root, fn)
            with open(p, "r", encoding="utf-8") as f:
                html = f.read()
            changed = False
            if "Visas ties\u012bbas aizsarg\u0101tas." in html and author not in html:
                html = html.replace(
                    "Visas ties\u012bbas aizsarg\u0101tas.",
                    f'Visas ties\u012bbas aizsarg\u0101tas. | Izstr\u0101d\u0101ja: <strong style="color:#38bdf8;">{author}</strong>'
                )
                changed = True
            if re.search(r"</body>", html, flags=re.IGNORECASE) and "qr_system.js?v=2" not in html:
                html = re.sub(
                    r"</body>",
                    '    <script src="/static/qr_system.js?v=2"></script>\n</body>',
                    html,
                    count=1,
                    flags=re.IGNORECASE
                )
                changed = True
            if changed:
                with open(p, "w", encoding="utf-8", newline="\n") as f:
                    f.write(html)

# 5. Augsupielade uz GitHub
subprocess.run(["git", "config", "--global", "user.name", author], check=True)
subprocess.run(["git", "config", "--global", "user.email", "gsenvalds@gmail.com"], check=True)
subprocess.run(["git", "add", "-A"], check=True)
subprocess.run(["git", "commit", "-m", f"Autors: {author} - QR kodu sistema un autora paraksts"], check=False)
subprocess.run(["git", "push", "origin", "main"], check=True)