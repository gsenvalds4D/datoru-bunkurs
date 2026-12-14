const $ = (sel) => document.querySelector(sel);
const $$ = (sel) => document.querySelectorAll(sel);

let allPCsCache = [];
let compareIds = [];
let latestBuild = null;
let selectedRes = "1080";

function showToast(message, type = "info") {
    const container = $("#toast-container");
    const el = document.createElement("div");
    el.className = `toast toast-${type}`;
    el.textContent = message;
    container.appendChild(el);
    setTimeout(() => {
        el.classList.add("toast-hide");
        setTimeout(() => el.remove(), 300);
    }, 3400);
}

function copyText(text, label = "Teksts") {
    navigator.clipboard.writeText(text).then(() => {
        showToast(`${label} nokopēts starpliktuvē!`, "success");
    });
}

// Gaišā / Tumšā režīma tēma
function applySavedTheme() {
    const isLight = localStorage.getItem("db_theme") === "light";
    document.body.classList.toggle("light-theme", isLight);
    $("#theme-toggle").innerHTML = isLight ? "&#9790;" : "&#9788;";
}

$("#theme-toggle").addEventListener("click", () => {
    const nextLight = !document.body.classList.contains("light-theme");
    localStorage.setItem("db_theme", nextLight ? "light" : "dark");
    applySavedTheme();
});

function switchTab(target) {
    $$(".nav-btn").forEach((b) => b.classList.toggle("active", b.dataset.tab === target));
    $$(".tab-section").forEach((sec) => sec.classList.add("hidden"));
    $(`#tab-${target}`).classList.remove("hidden");
    if (target === "vault") checkVault();
    if (target === "reviews") loadReviews();
}

$$(".nav-btn").forEach((btn) => {
    btn.addEventListener("click", () => switchTab(btn.dataset.tab));
});

// Komandu palete (Ctrl + K)
function openCmdPalette() {
    $("#cmd-modal").classList.remove("hidden");
    $("#cmd-input").value = "";
    renderCmdResults("");
    $("#cmd-input").focus();
}

function closeCmdPalette() {
    $("#cmd-modal").classList.add("hidden");
}

$("#cmd-open-btn").addEventListener("click", openCmdPalette);
$("#cmd-close").addEventListener("click", closeCmdPalette);

document.addEventListener("keydown", (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        openCmdPalette();
    } else if (e.key === "Escape") {
        closeCmdPalette();
        $("#reserve-modal").classList.add("hidden");
        $("#compare-modal").classList.add("hidden");
    }
});

$("#cmd-input").addEventListener("input", (e) => renderCmdResults(e.target.value));

function renderCmdResults(query) {
    const q = query.trim().toLowerCase();
    const items = [
        { label: "Sadaļa: Datoru veikals", tag: "Navigācija", act: () => switchTab("store") },
        { label: "Sadaļa: PC Konfigurators + AI Budžeta Optimizētājs", tag: "Rīks", act: () => switchTab("builder") },
        { label: "Sadaļa: Windows BSOD & Systeminfo Diagnostika", tag: "AI Lab", act: () => switchTab("repair") },
        { label: "Sadaļa: Meistara Seifs (PIN 2026)", tag: "Admin", act: () => switchTab("vault") },
        { label: "Atvērt Bunkurs AI asistentu", tag: "AI", act: () => { $("#ai-panel").classList.remove("hidden"); $("#ai-input").focus(); } }
    ];

    allPCsCache.forEach((pc) => {
        items.push({
            label: `${pc.name} (${pc.price} €) — Stresa testa sertifikāts`,
            tag: pc.category,
            act: () => window.open(`/certificate/${pc.id}`, "_blank")
        });
    });

    if (/^db-\d{4}$/i.test(q)) {
        const code = q.toUpperCase();
        items.unshift({
            label: `Pārbaudīt remonta kodu ${code}`,
            tag: "Statuss",
            act: () => {
                switchTab("repair");
                $("#track-code").value = code;
                $("#track-btn").click();
            }
        });
    }

    const filtered = items.filter((i) => !q || i.label.toLowerCase().includes(q) || i.tag.toLowerCase().includes(q)).slice(0, 8);
    const box = $("#cmd-results");
    box.innerHTML = filtered.map((it, idx) => `
        <div class="cmd-item" data-idx="${idx}">
            <span>${it.label}</span>
            <span class="badge">${it.tag}</span>
        </div>
    `).join("");

    $$("#cmd-results .cmd-item").forEach((el) => {
        el.addEventListener("click", () => {
            closeCmdPalette();
            filtered[Number(el.dataset.idx)].act();
        });
    });
}

// Bunkurs AI Asistents
$("#ai-fab").addEventListener("click", () => {
    $("#ai-panel").classList.toggle("hidden");
    $("#ai-input").focus();
});

$("#ai-close").addEventListener("click", () => {
    $("#ai-panel").classList.add("hidden");
});

$$(".ai-chip").forEach((chip) => {
    chip.addEventListener("click", () => sendAIMessage(chip.dataset.q));
});

$("#ai-form").addEventListener("submit", (e) => {
    e.preventDefault();
    const msg = $("#ai-input").value.trim();
    if (!msg) return;
    $("#ai-input").value = "";
    sendAIMessage(msg);
});

async function sendAIMessage(message) {
    const box = $("#ai-messages");
    const userBubble = document.createElement("div");
    userBubble.className = "ai-msg ai-user";
    userBubble.textContent = message;
    box.appendChild(userBubble);

    const typing = document.createElement("div");
    typing.className = "ai-msg ai-bot muted";
    typing.textContent = "Bunkurs AI analizē...";
    box.appendChild(typing);
    box.scrollTop = box.scrollHeight;

    try {
        const res = await fetch("/api/ai/chat", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ message })
        });
        const data = await res.json();
        typing.remove();

        const botBubble = document.createElement("div");
        botBubble.className = "ai-msg ai-bot";
        botBubble.innerHTML = `<div style="white-space: pre-line;">${data.reply}</div>`;

        if (data.cards && data.cards.length) {
            const cardsHtml = data.cards.map((c) => `
                <div class="ai-pc-card">
                    <div class="pc-top">
                        <strong>${c.name}</strong>
                        <span class="price-tag" style="font-size: 0.95rem;">${c.price} &euro;</span>
                    </div>
                    <div class="muted" style="font-size: 0.76rem; margin: 0.25rem 0;">${c.specs}</div>
                    <div class="inline-form">
                        <button type="button" class="btn-outline-sm" onclick="openReserve(${c.id}, '${c.name.replace(/'/g, "\\'")}', ${c.price})">Rezervēt</button>
                        <a href="/certificate/${c.id}" target="_blank" class="btn-outline-sm" style="text-decoration:none;">Sertifikāts</a>
                    </div>
                </div>
            `).join("");
            botBubble.insertAdjacentHTML("beforeend", cardsHtml);
        }

        if (data.actions && data.actions.length) {
            const actionsWrap = document.createElement("div");
            actionsWrap.className = "ai-actions";
            data.actions.forEach((act) => {
                const b = document.createElement("button");
                b.type = "button";
                b.className = "btn-outline-sm";
                b.textContent = act.label;
                b.addEventListener("click", () => {
                    if (act.type === "tab") {
                        switchTab(act.tab);
                    } else if (act.type === "url") {
                        window.open(act.url, "_blank");
                    } else if (act.type === "copy") {
                        copyText(act.text, "Teksts");
                    } else if (act.type === "prefill_repair") {
                        switchTab("repair");
                        $("#rep-type").value = act.service_type || "Klātienē";
                        $("#rep-problem").value = act.problem || "";
                        $("#rep-name").focus();
                        showToast("Remonta forma sagatavota!");
                    }
                });
                actionsWrap.appendChild(b);
            });
            botBubble.appendChild(actionsWrap);
        }

        box.appendChild(botBubble);
        box.scrollTop = box.scrollHeight;
    } catch (err) {
        typing.textContent = "Neizdevās sazināties ar Bunkurs AI serveri.";
    }
}

async function loadStats() {
    const [statsRes, liveRes] = await Promise.all([
        fetch("/api/stats"),
        fetch("/api/workshop/live")
    ]);
    const stats = await statsRes.json();
    const live = await liveRes.json();

    $("#stat-pcs").textContent = stats.available_pcs;
    $("#stat-repairs").textContent = `${stats.completed_repairs}+`;
    $("#stat-wait").textContent = `~${live.est_wait_hours} h`;
    $("#stat-rating").textContent = `${Number(stats.avg_rating).toFixed(1)} `;
    $("#live-bench-pill").innerHTML = `&#9679; ${live.status_text} &bull; Procesā: ${live.in_progress}, rindā: ${live.waiting}`;
}

// Datoru veikals + Salīdzināšana + Sertifikāti
async function loadPCs() {
    const q = encodeURIComponent($("#pc-search").value);
    const cat = encodeURIComponent($("#pc-category").value);
    const sort = encodeURIComponent($("#pc-sort").value);
    const res = await fetch(`/api/pcs?q=${q}&category=${cat}&sort=${sort}`);
    const pcs = await res.json();
    allPCsCache = pcs;

    const grid = $("#pc-grid");
    if (!pcs.length) {
        grid.innerHTML = `<p class="muted">Pēc izvēlētajiem kritērijiem datori netika atrasti.</p>`;
        return;
    }

    grid.innerHTML = pcs.map((pc) => {
        const specTags = pc.specs.split("|").map((s) => `<span class="spec-chip">${s.trim()}</span>`).join("");
        const isCompared = compareIds.includes(pc.id);
        return `
        <article class="card pc-card ${pc.status === "sold" ? "sold-card" : ""}">
            <div>
                <div class="pc-top">
                    <span class="badge">${pc.category}</span>
                    <span class="price">${Number(pc.price).toFixed(0)} &euro;</span>
                </div>
                <h3>${pc.name}</h3>
                <div class="spec-chips">${specTags}</div>
                <p class="muted small">${pc.condition}</p>
                <p class="warranty-tag">&#10003; ${pc.warranty || "12 mēnešu garantija"}</p>
            </div>
            <div class="pc-footer pc-top">
                ${pc.status === "available"
                    ? `<button onclick="openReserve(${pc.id}, '${pc.name.replace(/'/g, "\\'")}', ${pc.price})">Rezervēt</button>`
                    : `<span class="sold-label">PĀRDOTS</span>`}
                <div class="inline-form">
                    <a href="/certificate/${pc.id}" target="_blank" class="btn-outline-sm" style="text-decoration:none;" title="Atvērt laboratorijas stresa testa sertifikātu">Sertifikāts</a>
                    <button type="button" class="btn-outline-sm" onclick="toggleCompare(${pc.id})">
                        ${isCompared ? "" : "+ Salīdzināt"}
                    </button>
                </div>
            </div>
        </article>`;
    }).join("");
}

function toggleCompare(id) {
    if (compareIds.includes(id)) {
        compareIds = compareIds.filter((x) => x !== id);
    } else {
        if (compareIds.length >= 3) {
            showToast("Vienlaicīgi var salīdzināt līdz 3 datoriem.", "error");
            return;
        }
        compareIds.push(id);
    }
    renderCompareBar();
    loadPCs();
}

function renderCompareBar() {
    const bar = $("#compare-bar");
    if (!compareIds.length) {
        bar.classList.add("hidden");
        return;
    }
    const names = compareIds
        .map((id) => allPCsCache.find((p) => p.id === id)?.name)
        .filter(Boolean)
        .join(" vs ");
    bar.classList.remove("hidden");
    bar.innerHTML = `
        <span>Salīdzināšanai izvēlēti (${compareIds.length}/3): <strong>${names}</strong></span>
        <div class="inline-form">
            <button type="button" class="btn-outline-sm" onclick="openCompareModal()">Atvērt tabulu</button>
            <button type="button" class="btn-danger-sm" onclick="clearCompare()">Notīrīt</button>
        </div>`;
}

function clearCompare() {
    compareIds = [];
    renderCompareBar();
    loadPCs();
}

function openCompareModal() {
    const selected = compareIds.map((id) => allPCsCache.find((p) => p.id === id)).filter(Boolean);
    if (selected.length < 2) {
        showToast("Izvēlies vismaz 2 datorus salīdzināšanai.", "error");
        return;
    }
    $("#compare-table-wrap").innerHTML = `
        <table class="cmp-table">
            <thead>
                <tr>
                    <th>Parametrs</th>
                    ${selected.map((p) => `<th>${p.name}</th>`).join("")}
                </tr>
            </thead>
            <tbody>
                <tr><td>Kategorija</td>${selected.map((p) => `<td><span class="badge">${p.category}</span></td>`).join("")}</tr>
                <tr><td>Cena</td>${selected.map((p) => `<td><strong class="price-tag">${p.price} &euro;</strong></td>`).join("")}</tr>
                <tr><td>Komponentes</td>${selected.map((p) => `<td>${p.specs}</td>`).join("")}</tr>
                <tr><td>Stresa tests</td>${selected.map((p) => `<td><a href="/certificate/${p.id}" target="_blank">Apskatīt sertifikātu</a></td>`).join("")}</tr>
                <tr><td>Garantija</td>${selected.map((p) => `<td>${p.warranty}</td>`).join("")}</tr>
            </tbody>
        </table>`;
    $("#compare-modal").classList.remove("hidden");
}

$("#compare-close").addEventListener("click", () => $("#compare-modal").classList.add("hidden"));
$("#pc-search").addEventListener("input", loadPCs);
$("#pc-category").addEventListener("change", loadPCs);
$("#pc-sort").addEventListener("change", loadPCs);

function openReserve(id, name, price, customTitle = "", promoCode = "") {
    $("#reserve-pc-id").value = id || "";
    $("#reserve-custom-title").value = customTitle;
    $("#reserve-base-price").value = price;
    $("#ord-promo").value = promoCode;
    $("#reserve-pc-title").textContent = `Rezervēt: ${customTitle || name} (${price} €)`;
    $("#reserve-modal").classList.remove("hidden");
}

$("#reserve-cancel").addEventListener("click", () => $("#reserve-modal").classList.add("hidden"));

$("#reserve-submit").addEventListener("click", async () => {
    const payload = {
        pc_id: $("#reserve-pc-id").value || null,
        custom_title: $("#reserve-custom-title").value,
        base_price: $("#reserve-base-price").value,
        customer_name: $("#ord-name").value,
        contact: $("#ord-contact").value,
        promo_code: $("#ord-promo").value,
        note: $("#ord-note").value
    };
    const res = await fetch("/api/orders", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload)
    });
    const data = await res.json();
    if (data.ok) {
        $("#reserve-modal").classList.add("hidden");
        $("#ord-name").value = "";
        $("#ord-contact").value = "";
        $("#ord-note").value = "";
        const msg = data.discount_applied
            ? `Rezervācija pieņemta ar atlaidi! Gala cena: ${data.final_price} €`
            : "Rezervācija nosūtīta! Meistars ar tevi sazināsies.";
        showToast(msg, "success");
    } else {
        showToast(data.error || "Kļūda saglabājot pasūtījumu", "error");
    }
});

// Interaktīvais PC konfigurators + AI Budžeta Optimizētājs + X-Ray korpuss
$("#opt-budget").addEventListener("input", (e) => {
    $("#opt-budget-val").textContent = `${e.target.value} €`;
});

$("#opt-run-btn").addEventListener("click", async () => {
    const res = await fetch("/api/configurator/optimize", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
            budget: Number($("#opt-budget").value),
            goal: $("#opt-goal").value,
            promo_code: $("#cfg-promo").value
        })
    });
    const data = await res.json();
    if (data.selection) {
        $("#cfg-cpu").value = data.selection.cpu;
        $("#cfg-gpu").value = data.selection.gpu;
        $("#cfg-ram").value = data.selection.ram;
        $("#cfg-storage").value = data.selection.storage;
        $("#cfg-psu").value = data.selection.psu_case;
        $("#opt-reason").textContent = data.reason;
        evaluateConfigurator();
        showToast("AI piemeklēja optimālo komplektāciju!", "success");
    }
});

function renderXrayCase(selection, score) {
    const glow = score >= 88 ? "#a855f7" : (score >= 78 ? "#10b981" : "#38bdf8");
    const cpuLabel = $("#cfg-cpu").selectedOptions[0]?.text.split("(")[0].trim() || "CPU";
    const gpuLabel = $("#cfg-gpu").selectedOptions[0]?.text.split(" ").slice(1, 4).join(" ") || "GPU";
    const ramLabel = $("#cfg-ram").selectedOptions[0]?.text.split(" ")[0] || "RAM";
    const ssdLabel = $("#cfg-storage").selectedOptions[0]?.text.split(" ")[0] || "SSD";
    const psuLabel = $("#cfg-psu").selectedOptions[0]?.text.split(" ")[0] || "PSU";

    $("#cfg-xray-wrap").innerHTML = `
        <svg viewBox="0 0 380 210" width="100%" height="195" aria-label="Datora korpusa shēma">
            <rect x="14" y="12" width="352" height="186" rx="12" fill="#0b1324" stroke="${glow}" stroke-width="2"/>
            <!-- Priekšējie ventilatori un gaisa plūsma -->
            <rect x="24" y="26" width="16" height="44" rx="4" fill="#1e293b" stroke="${glow}" stroke-width="1.2"/>
            <rect x="24" y="80" width="16" height="44" rx="4" fill="#1e293b" stroke="${glow}" stroke-width="1.2"/>
            <path d="M46 48 L72 48 M46 102 L72 102" stroke="#38bdf8" stroke-width="1.5" stroke-dasharray="3 2"/>
            <!-- Mātesplate -->
            <rect x="82" y="24" width="210" height="122" rx="8" fill="#111c33" stroke="#334155" stroke-width="1.5"/>
            <!-- CPU Cooler -->
            <rect x="128" y="38" width="54" height="46" rx="8" fill="#0f172a" stroke="${glow}" stroke-width="2"/>
            <circle cx="155" cy="61" r="14" fill="none" stroke="${glow}" stroke-width="1.5" stroke-dasharray="4 2"/>
            <text x="155" y="64" text-anchor="middle" fill="#f8fafc" font-size="8" font-weight="700">CPU</text>
            <text x="155" y="96" text-anchor="middle" fill="#94a3b8" font-size="8.5">${cpuLabel}</text>
            <!-- RAM moduļi -->
            <rect x="196" y="36" width="8" height="48" rx="2" fill="${glow}"/>
            <rect x="208" y="36" width="8" height="48" rx="2" fill="${glow}"/>
            <text x="206" y="96" text-anchor="middle" fill="#94a3b8" font-size="8.5">${ramLabel}</text>
            <!-- NVMe SSD -->
            <rect x="230" y="68" width="48" height="14" rx="3" fill="#1e293b" stroke="#10b981"/>
            <text x="254" y="78" text-anchor="middle" fill="#34d399" font-size="7.5" font-weight="700">${ssdLabel}</text>
            <!-- Videokarte (GPU) -->
            <rect x="96" y="106" width="184" height="28" rx="6" fill="#0f172a" stroke="${glow}" stroke-width="2"/>
            <circle cx="132" cy="120" r="8" fill="none" stroke="${glow}" stroke-width="1.4"/>
            <circle cx="164" cy="120" r="8" fill="none" stroke="${glow}" stroke-width="1.4"/>
            <text x="226" y="123" text-anchor="middle" fill="#f8fafc" font-size="8.5" font-weight="700">${gpuLabel}</text>
            <!-- Barošanas bloks (PSU) -->
            <rect x="24" y="156" width="120" height="32" rx="6" fill="#0f172a" stroke="#f59e0b" stroke-width="1.5"/>
            <text x="84" y="176" text-anchor="middle" fill="#fbbf24" font-size="9" font-weight="700">PSU ${psuLabel}</text>
            <text x="255" y="176" text-anchor="middle" fill="#64748b" font-size="8.5">AIRFLOW CHASSIS &bull; USB-C</text>
        </svg>
    `;
}

$$(".res-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
        $$(".res-btn").forEach((b) => b.classList.remove("active"));
        btn.classList.add("active");
        selectedRes = btn.dataset.res;
        if (latestBuild) renderFpsBars(latestBuild.fps);
    });
});

function renderFpsBars(fpsList) {
    if (!fpsList) return;
    $("#cfg-fps-bars").innerHTML = fpsList.map((f) => {
        const val = selectedRes === "1440" ? f.fps_1440 : f.fps;
        const pct = Math.min(100, Math.round((val / 320) * 100));
        return `
            <div class="fps-bar-item">
                <div class="pc-top small">
                    <span>${f.game} (${selectedRes}p)</span>
                    <strong style="color: var(--accent-light);">~${val} FPS</strong>
                </div>
                <div class="fps-bar-track">
                    <div class="fps-bar-fill" style="width: ${pct}%;"></div>
                </div>
            </div>
        `;
    }).join("");
}

function renderPsuGauge(watts, psuWatts) {
    const pct = Math.min(100, Math.round((watts / psuWatts) * 100));
    const dash = `${pct}, 100`;
    const color = pct > 80 ? "#ef4444" : "#10b981";
    $("#cfg-psu-gauge").innerHTML = `
        <svg width="54" height="54" viewBox="0 0 36 36">
            <path d="M18 2.0845 a 15.9155 15.9155 0 0 1 0 31.831 a 15.9155 15.9155 0 0 1 0 -31.831"
                  fill="none" stroke="rgba(148,163,184,0.22)" stroke-width="3.4"/>
            <path d="M18 2.0845 a 15.9155 15.9155 0 0 1 0 31.831 a 15.9155 15.9155 0 0 1 0 -31.831"
                  fill="none" stroke="${color}" stroke-width="3.4" stroke-dasharray="${dash}"/>
            <text x="18" y="21" text-anchor="middle" font-size="8.5" font-weight="800" fill="currentColor">${pct}%</text>
        </svg>
        <div>
            <div class="muted small">PSU Slodze</div>
            <strong>~${watts}W / ${psuWatts}W</strong>
        </div>
    `;
}

async function initConfigurator() {
    const res = await fetch("/api/configurator/parts");
    const parts = await res.json();

    const fillSelect = (sel, items) => {
        $(sel).innerHTML = items.map((i) => `<option value="${i.id}">${i.name} (+${i.price} €)</option>`).join("");
    };
    fillSelect("#cfg-cpu", parts.cpu);
    fillSelect("#cfg-gpu", parts.gpu);
    fillSelect("#cfg-ram", parts.ram);
    fillSelect("#cfg-storage", parts.storage);
    fillSelect("#cfg-psu", parts.psu_case);

    ["#cfg-cpu", "#cfg-gpu", "#cfg-ram", "#cfg-storage", "#cfg-psu", "#cfg-promo"].forEach((sel) => {
        $(sel).addEventListener("change", evaluateConfigurator);
        $(sel).addEventListener("input", evaluateConfigurator);
    });

    renderSavedBuilds();
    evaluateConfigurator();
}

async function evaluateConfigurator() {
    const payload = {
        cpu: $("#cfg-cpu").value,
        gpu: $("#cfg-gpu").value,
        ram: $("#cfg-ram").value,
        storage: $("#cfg-storage").value,
        psu_case: $("#cfg-psu").value,
        promo_code: $("#cfg-promo").value
    };
    const res = await fetch("/api/configurator/evaluate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload)
    });
    const data = await res.json();
    latestBuild = { ...data, selection: payload };

    $("#cfg-tier").textContent = data.tier;
    $("#cfg-score-label").textContent = `${data.score} / 100`;
    $("#cfg-score-bar").style.width = `${data.score}%`;
    $("#cfg-summary").textContent = data.summary;
    $("#cfg-final-price").textContent = `${data.final_price.toFixed(0)} €`;

    renderPsuGauge(data.watts, data.psu_watts);
    renderFpsBars(data.fps);
    renderXrayCase(payload, data.score);

    if (data.balance) {
        $("#cfg-balance").innerHTML = `<span class="${data.balance.balanced ? "warranty-tag" : "sold-label"}">&#9881; ${data.balance.label}</span>`;
    }

    const badge = $("#cfg-discount-badge");
    if (data.promo_valid) {
        badge.textContent = `Atlaide -${data.discount.toFixed(0)} €`;
        badge.classList.remove("hidden");
    } else {
        badge.classList.add("hidden");
    }

    $("#cfg-warnings").innerHTML = data.warnings.length
        ? data.warnings.map((w) => `<div class="sold-label">&#9888; ${w}</div>`).join("")
        : `<span class="warranty-tag">&#10003; Visas komponentes ir pilnībā saderīgas.</span>`;
}

$("#cfg-save-btn").addEventListener("click", () => {
    if (!latestBuild) return;
    const saved = JSON.parse(localStorage.getItem("datoru_bunkurs_builds") || "[]");
    saved.unshift({
        id: Date.now(),
        tier: latestBuild.tier,
        price: latestBuild.final_price,
        summary: latestBuild.summary,
        selection: latestBuild.selection
    });
    localStorage.setItem("datoru_bunkurs_builds", JSON.stringify(saved.slice(0, 5)));
    renderSavedBuilds();
    showToast("Komplektācija saglabāta!", "success");
});

function renderSavedBuilds() {
    const saved = JSON.parse(localStorage.getItem("datoru_bunkurs_builds") || "[]");
    const box = $("#saved-builds-list");
    if (!saved.length) {
        box.innerHTML = `<p class="muted small">Vēl nav saglabātu komplektāciju.</p>`;
        return;
    }
    box.innerHTML = saved.map((b) => `
        <div class="vault-item">
            <div class="pc-top">
                <strong>${b.tier}</strong>
                <span class="price-tag" style="font-size: 1rem;">${Number(b.price).toFixed(0)} &euro;</span>
            </div>
            <div class="muted small" style="margin: 0.3rem 0;">${b.summary}</div>
            <div class="inline-form">
                <button type="button" class="btn-outline-sm" onclick="loadSavedBuild(${b.id})">Ielādēt</button>
                <button type="button" class="btn-danger-sm" onclick="removeSavedBuild(${b.id})">Dzēst</button>
            </div>
        </div>
    `).join("");
}

function loadSavedBuild(id) {
    const saved = JSON.parse(localStorage.getItem("datoru_bunkurs_builds") || "[]");
    const item = saved.find((x) => x.id === id);
    if (!item) return;
    $("#cfg-cpu").value = item.selection.cpu;
    $("#cfg-gpu").value = item.selection.gpu;
    $("#cfg-ram").value = item.selection.ram;
    $("#cfg-storage").value = item.selection.storage;
    $("#cfg-psu").value = item.selection.psu_case;
    $("#cfg-promo").value = item.selection.promo_code || "";
    evaluateConfigurator();
    showToast("Komplektācija ielādēta!");
}

function removeSavedBuild(id) {
    const saved = JSON.parse(localStorage.getItem("datoru_bunkurs_builds") || "[]").filter((x) => x.id !== id);
    localStorage.setItem("datoru_bunkurs_builds", JSON.stringify(saved));
    renderSavedBuilds();
}

$("#cfg-order-btn").addEventListener("click", () => {
    if (!latestBuild) return;
    openReserve(null, "", latestBuild.subtotal, `Individuāls PC: ${latestBuild.summary}`, $("#cfg-promo").value);
});

// Automātiskā BSOD un systeminfo diagnostika
$$(".diag-sample").forEach((btn) => {
    btn.addEventListener("click", () => {
        $("#diag-input").value = btn.dataset.sample;
        $("#diag-analyze-btn").click();
    });
});

$("#diag-file-input").addEventListener("change", (e) => {
    const file = e.target.files[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = (ev) => {
        $("#diag-input").value = ev.target.result;
        $("#diag-analyze-btn").click();
    };
    reader.readAsText(file);
});

$("#diag-analyze-btn").addEventListener("click", async () => {
    const text = $("#diag-input").value.trim();
    if (!text) {
        showToast("Iekopē kļūdas kodu vai systeminfo atskaiti.", "error");
        return;
    }
    const res = await fetch("/api/diagnostics/analyze", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text })
    });
    const d = await res.json();
    if (d.error) {
        showToast(d.error, "error");
        return;
    }
    $("#diag-output").innerHTML = `
        <div class="diag-card">
            <div class="pc-top">
                <strong>&#9888; ${d.diagnosis}</strong>
                <span class="badge">Kritiskums: ${d.severity}</span>
            </div>
            ${d.hardware_summary.length ? `<div class="muted small">Atpazītie dzelži: ${d.hardware_summary.join(" &bull; ")}</div>` : ""}
            <div class="small">Ieteicamais risinājums (${d.service_type}, ~<strong>${d.estimated_price} &euro;</strong>):</div>
            <ul class="small" style="padding-left:1.2rem;">
                ${d.steps.map((s) => `<li>${s}</li>`).join("")}
            </ul>
            <div>
                <button type="button" id="diag-prefill-btn" class="btn-outline-sm">Pārvērst par remonta pieteikumu &rarr;</button>
            </div>
        </div>
    `;
    $("#diag-prefill-btn").addEventListener("click", () => {
        $("#rep-device").value = d.device_guess;
        $("#rep-type").value = d.service_type;
        $("#rep-problem").value = d.prefill_problem;
        $("#rep-name").focus();
        showToast("Diagnostikas dati pārnesti uz pieteikuma formu!", "success");
    });
});

// Pakalpojumi & Kalkulators
async function loadServices() {
    const res = await fetch("/api/services");
    const services = await res.json();

    $("#services-list").innerHTML = services.map((s) => `
        <div class="service-row">
            <div>
                <strong>${s.name}</strong>
                <div class="muted small">${s.mode} &bull; ~${s.minutes} min</div>
            </div>
            <span class="price-tag">${s.price} &euro;</span>
        </div>
    `).join("");

    $("#calc-list").innerHTML = services.map((s, idx) => `
        <label class="calc-item">
            <input type="checkbox" data-price="${s.price}" data-min="${s.minutes}" id="srv-${idx}">
            <span>${s.name} <small class="muted">(${s.mode})</small></span>
            <strong>${s.price} &euro; / ${s.minutes} min</strong>
        </label>
    `).join("");

    $$("#calc-list input").forEach((cb) => cb.addEventListener("change", recalc));
}

function recalc() {
    let total = 0;
    let mins = 0;
    $$("#calc-list input:checked").forEach((cb) => {
        total += Number(cb.dataset.price);
        mins += Number(cb.dataset.min);
    });
    $("#calc-total").textContent = `${total.toFixed(2)} €`;
    $("#calc-time").textContent = `${mins} min`;
}

// Remonta pieteikums & Statusa pārbaude + QR Pieņemšanas akts
$("#repair-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const payload = {
        customer_name: $("#rep-name").value,
        contact: $("#rep-contact").value,
        device: $("#rep-device").value,
        service_type: $("#rep-type").value,
        preferred_time: $("#rep-time").value,
        problem: $("#rep-problem").value
    };
    const res = await fetch("/api/repairs", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload)
    });
    const data = await res.json();
    if (data.ok) {
        $("#repair-result").innerHTML = `
            <div class="track-card">
                <div>Pieteikums pieņemts! Tavs izsekošanas kods: <strong>${data.code}</strong></div>
                <div class="inline-form">
                    <button type="button" class="btn-outline-sm" onclick="copyText('${data.code}', 'Kods ${data.code}')">Kopēt kodu</button>
                    <a href="/receipt/${data.code}" target="_blank" class="btn-outline-sm" style="text-decoration:none;">Atvērt QR kvīti / aktu (PDF)</a>
                </div>
            </div>`;
        $("#track-code").value = data.code;
        e.target.reset();
        loadStats();
        showToast(`Remonta pieteikums ${data.code} izveidots!`, "success");
    } else {
        $("#repair-result").textContent = data.error;
    }
});

$("#track-btn").addEventListener("click", async () => {
    const code = $("#track-code").value.trim();
    if (!code) return;
    const res = await fetch(`/api/repairs/track/${encodeURIComponent(code)}`);
    const data = await res.json();
    if (data.error) {
        $("#track-result").innerHTML = `<span class="sold-label">${data.error}</span>`;
    } else {
        const step = data.status === "Gatavs" ? 3 : (data.status === "Procesā" ? 2 : 1);
        $("#track-result").innerHTML = `
            <div class="track-card">
                <div class="pc-top">
                    <strong>${data.code} &mdash; ${data.device} (${data.service_type})</strong>
                    <a href="/receipt/${data.code}" target="_blank" class="btn-outline-sm" style="text-decoration:none;">QR Kvīts / Akts</a>
                </div>
                <div class="step-bar">
                    <span class="step ${step >= 1 ? "done" : ""}">1. Pieņemts</span>
                    <span class="step ${step >= 2 ? "done" : ""}">2. Diagnostika / Darbs</span>
                    <span class="step ${step >= 3 ? "done" : ""}">3. Gatavs</span>
                </div>
                <div>Statuss: <span class="badge">${data.status}</span> &bull; Aprēķinātā cena: <strong>${data.price} &euro;</strong></div>
                ${data.preferred_time ? `<div class="muted small">Pieteiktais laiks: ${data.preferred_time}</div>` : ""}
                <div class="muted small">Meistara atzīme: ${data.tech_note || "Nav piezīmju"}</div>
            </div>`;
    }
});

// Klientu atsauksmes
async function loadReviews() {
    const res = await fetch("/api/reviews");
    const reviews = await res.json();
    $("#reviews-grid").innerHTML = reviews.map((r) => `
        <article class="card review-card">
            <div class="pc-top">
                <strong>${r.author}</strong>
                <span class="stars">${"".repeat(r.rating)}${"".repeat(5 - r.rating)}</span>
            </div>
            <div class="badge" style="margin-bottom: 0.5rem;">${r.service_used}</div>
            <p class="small">${r.comment}</p>
            <div class="muted small" style="margin-top: 0.6rem;">${r.created_at}</div>
        </article>
    `).join("");
}

$("#review-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const payload = {
        author: $("#rev-author").value,
        service_used: $("#rev-service").value,
        rating: $("#rev-rating").value,
        comment: $("#rev-comment").value
    };
    const res = await fetch("/api/reviews", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload)
    });
    const data = await res.json();
    if (data.ok) {
        e.target.reset();
        loadReviews();
        loadStats();
        showToast("Paldies! Tava atsauksme ir pievienota.", "success");
    } else {
        showToast(data.error, "error");
    }
});

// Meistara Seifs
async function checkVault() {
    const res = await fetch("/api/vault/status");
    const data = await res.json();
    if (data.unlocked) {
        $("#vault-locked").classList.add("hidden");
        $("#vault-unlocked").classList.remove("hidden");
        loadVaultData();
    } else {
        $("#vault-locked").classList.remove("hidden");
        $("#vault-unlocked").classList.add("hidden");
    }
}

$("#vault-unlock-btn").addEventListener("click", async () => {
    const pin = $("#vault-pin").value;
    const res = await fetch("/api/vault/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ pin })
    });
    const data = await res.json();
    if (data.ok) {
        $("#vault-error").textContent = "";
        $("#vault-pin").value = "";
        showToast("Meistara Seifs atslēgts — Bunkurs AI pārgāja Meistara Copilot režīmā!", "success");
        checkVault();
    } else {
        $("#vault-error").textContent = data.error;
    }
});

$("#vault-pin").addEventListener("keydown", (e) => {
    if (e.key === "Enter") $("#vault-unlock-btn").click();
});

$("#vault-lock-btn").addEventListener("click", async () => {
    await fetch("/api/vault/logout", { method: "POST" });
    showToast("Seifs aizslēgts");
    checkVault();
});

async function loadVaultData() {
    loadVaultAnalytics();
    loadNotes();
    loadAdminOrders();
    loadAdminPCs();
    loadAdminRepairs();
}

async function loadVaultAnalytics() {
    const res = await fetch("/api/vault/analytics");
    const a = await res.json();
    const totalRev = Math.max(1, a.store_revenue + a.repair_revenue);
    const storePct = Math.round((a.store_revenue / totalRev) * 100);
    const repPct = Math.round((a.repair_revenue / totalRev) * 100);

    $("#vault-analytics-bars").innerHTML = `
        <div class="vault-item" style="margin-top:0;">
            <div class="pc-top small"><span>Datoru tirdzniecība (${a.store_revenue} &euro;)</span><strong>${storePct}%</strong></div>
            <div class="progress-track"><div class="progress-fill" style="width:${storePct}%;"></div></div>
            <div class="pc-top small" style="margin-top:0.65rem;"><span>Pabeigtie remonti (${a.repair_revenue} &euro;)</span><strong>${repPct}%</strong></div>
            <div class="progress-track"><div class="progress-fill" style="width:${repPct}%; background:#f59e0b;"></div></div>
        </div>
        <div class="vault-item" style="margin-top:0;">
            <div class="small"><strong>Remonta darbu plūsma:</strong></div>
            <div class="step-bar" style="margin-top:0.55rem;">
                <span class="step">Gaida: ${a.repairs_by_status.Gaida}</span>
                <span class="step done">Procesā: ${a.repairs_by_status["Procesā"]}</span>
                <span class="step done">Gatavs: ${a.repairs_by_status.Gatavs}</span>
            </div>
            <div class="muted small" style="margin-top:0.65rem;">Bunkurs AI apstrādātie vaicājumi: <strong>${a.ai_queries}</strong></div>
        </div>
    `;
}

async function loadNotes() {
    const q = encodeURIComponent($("#note-search").value);
    const res = await fetch(`/api/vault/notes?q=${q}`);
    const notes = await res.json();
    $("#notes-list").innerHTML = notes.map((n) => `
        <div class="vault-item">
            <div class="pc-top">
                <strong>${n.title}</strong>
                <span class="badge">${n.category}</span>
            </div>
            <p class="small muted">Simptomi: ${n.symptoms}</p>
            <p class="small">${n.solution}</p>
            ${n.command ? `
                <div class="cmd-row">
                    <code>${n.command}</code>
                    <button type="button" class="btn-outline-sm" onclick="copyText('${n.command.replace(/\\/g, "\\\\").replace(/'/g, "\\'")}', 'Komanda')">Kopēt</button>
                </div>` : ""}
            <div style="margin-top: 0.5rem;">
                <button class="btn-danger-sm" onclick="deleteNote(${n.id})">Dzēst</button>
            </div>
        </div>
    `).join("");
}

$("#note-search").addEventListener("input", loadNotes);

$("#add-note-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    await fetch("/api/vault/notes", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
            title: $("#note-title").value,
            category: $("#note-cat").value,
            symptoms: $("#note-symptoms").value,
            solution: $("#note-solution").value,
            command: $("#note-cmd").value
        })
    });
    e.target.reset();
    showToast("Risinājums pievienots zināšanu bāzei", "success");
    loadNotes();
});

async function deleteNote(id) {
    await fetch(`/api/vault/notes/${id}`, { method: "DELETE" });
    showToast("Ieraksts dzēsts");
    loadNotes();
}

$("#add-pc-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const res = await fetch("/api/pcs", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
            name: $("#new-pc-name").value,
            category: $("#new-pc-cat").value,
            specs: $("#new-pc-specs").value,
            condition: $("#new-pc-cond").value,
            warranty: $("#new-pc-warranty").value,
            price: $("#new-pc-price").value
        })
    });
    if (res.ok) {
        e.target.reset();
        loadPCs();
        loadAdminPCs();
        loadStats();
        showToast("Jauns dators publicēts veikalā!", "success");
    }
});

async function loadAdminPCs() {
    const res = await fetch("/api/pcs");
    const pcs = await res.json();

    const soldRevenue = pcs
        .filter((p) => p.status === "sold")
        .reduce((acc, p) => acc + Number(p.price), 0);
    $("#kpi-revenue").textContent = `${soldRevenue.toFixed(0)} €`;

    $("#admin-pcs-list").innerHTML = pcs.map((p) => `
        <div class="service-row">
            <div>
                <strong>${p.name}</strong> (${p.price} &euro;)
                <span class="badge">${p.status === "available" ? "Pieejams" : "Pārdots"}</span>
            </div>
            <div class="inline-form">
                <button class="btn-outline-sm" onclick="toggleSold(${p.id})">
                    ${p.status === "available" ? "Atzīmēt Pārdots" : "Atgriezt veikalā"}
                </button>
                <button class="btn-danger-sm" onclick="deletePC(${p.id})">Dzēst</button>
            </div>
        </div>
    `).join("");
}

async function toggleSold(id) {
    await fetch(`/api/pcs/${id}/sold`, { method: "POST" });
    loadPCs();
    loadAdminPCs();
    loadVaultAnalytics();
    loadStats();
    showToast("Datora statuss atjaunināts");
}

async function deletePC(id) {
    await fetch(`/api/pcs/${id}`, { method: "DELETE" });
    loadPCs();
    loadAdminPCs();
    loadVaultAnalytics();
    loadStats();
    showToast("Dators izņemts no kataloga");
}

async function loadAdminOrders() {
    const res = await fetch("/api/orders");
    const orders = await res.json();
    const pendingCount = orders.filter((o) => o.status === "Jauns").length;
    $("#kpi-pending-orders").textContent = pendingCount;

    $("#orders-list").innerHTML = orders.length
        ? orders.map((o) => `
            <div class="vault-item">
                <div class="pc-top">
                    <strong>${o.pc_name} (${o.pc_price} &euro;)</strong>
                    <span class="badge">${o.status || "Jauns"}</span>
                </div>
                <div class="small">${o.customer_name} (${o.contact}) ${o.promo_code ? `&bull; Kods: <strong>${o.promo_code}</strong>` : ""}</div>
                <div class="muted small">${o.note || "Bez piezīmes"} &bull; ${o.created_at}</div>
                <div class="inline-form" style="margin-top: 0.5rem;">
                    <button class="btn-outline-sm" onclick="setOrderStatus(${o.id}, 'Apstiprināts')">Apstiprināt pārdošanu</button>
                    <button class="btn-danger-sm" onclick="setOrderStatus(${o.id}, 'Atcelts')">Atcelt</button>
                </div>
            </div>`).join("")
        : `<p class="muted small">Nav jaunu pirkuma pieteikumu.</p>`;
}

async function setOrderStatus(id, status) {
    await fetch(`/api/orders/${id}/status`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ status })
    });
    loadAdminOrders();
    loadAdminPCs();
    loadVaultAnalytics();
    loadPCs();
    loadStats();
    showToast(`Pasūtījuma statuss: ${status}`, "success");
}

async function loadAdminRepairs() {
    const res = await fetch("/api/repairs");
    const repairs = await res.json();
    const activeCount = repairs.filter((r) => r.status !== "Gatavs").length;
    $("#kpi-active-repairs").textContent = activeCount;

    $("#admin-repairs-list").innerHTML = repairs.map((r) => `
        <div class="repair-admin-row">
            <div style="flex: 1;">
                <div class="pc-top">
                    <strong>${r.code} &mdash; ${r.customer_name} (${r.contact})</strong>
                    <a href="/receipt/${r.code}" target="_blank" class="btn-outline-sm" style="text-decoration:none;">Atvērt QR aktu</a>
                </div>
                <div class="small">${r.device} [${r.service_type}]: ${r.problem} ${r.preferred_time ? `(Laiks: ${r.preferred_time})` : ""}</div>
                <input type="text" id="rnote-${r.id}" value="${(r.tech_note || "").replace(/"/g, "&quot;")}" placeholder="Meistara atzīme klientam..." style="margin-top: 0.4rem;">
            </div>
            <div class="inline-form">
                <select id="rst-${r.id}">
                    <option ${r.status === "Gaida" ? "selected" : ""}>Gaida</option>
                    <option ${r.status === "Procesā" ? "selected" : ""}>Procesā</option>
                    <option ${r.status === "Gatavs" ? "selected" : ""}>Gatavs</option>
                </select>
                <input type="number" id="rpr-${r.id}" value="${r.price}" style="width:90px" min="0" step="1">
                <button class="btn-outline-sm" onclick="saveRepair(${r.id})">Saglabāt</button>
            </div>
        </div>
    `).join("");
}

async function saveRepair(id) {
    await fetch(`/api/repairs/${id}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
            status: $(`#rst-${id}`).value,
            price: $(`#rpr-${id}`).value,
            tech_note: $(`#rnote-${id}`).value
        })
    });
    loadAdminRepairs();
    loadVaultAnalytics();
    loadStats();
    showToast("Remonta statuss un piezīme saglabāta!", "success");
}

applySavedTheme();
loadStats();
loadPCs();
initConfigurator();
loadServices();
loadReviews();