const $ = (sel) => document.querySelector(sel);
const $$ = (sel) => document.querySelectorAll(sel);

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

// Cilņu pārslēgšana
$$(".nav-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
        $$(".nav-btn").forEach((b) => b.classList.remove("active"));
        btn.classList.add("active");
        const target = btn.dataset.tab;
        $$(".tab-section").forEach((sec) => sec.classList.add("hidden"));
        $(`#tab-${target}`).classList.remove("hidden");
        if (target === "vault") checkVault();
        if (target === "reviews") loadReviews();
    });
});

async function loadStats() {
    const res = await fetch("/api/stats");
    const stats = await res.json();
    $("#stat-pcs").textContent = stats.available_pcs;
    $("#stat-repairs").textContent = `${stats.completed_repairs}+`;
    $("#stat-rating").textContent = `${Number(stats.avg_rating).toFixed(1)} `;
}

// Datoru veikals
async function loadPCs() {
    const q = encodeURIComponent($("#pc-search").value);
    const cat = encodeURIComponent($("#pc-category").value);
    const sort = encodeURIComponent($("#pc-sort").value);
    const res = await fetch(`/api/pcs?q=${q}&category=${cat}&sort=${sort}`);
    const pcs = await res.json();

    const grid = $("#pc-grid");
    if (!pcs.length) {
        grid.innerHTML = `<p class="muted">Pēc izvēlētajiem kritērijiem datori netika atrasti.</p>`;
        return;
    }

    grid.innerHTML = pcs.map((pc) => {
        const specTags = pc.specs.split("|").map((s) => `<span class="spec-chip">${s.trim()}</span>`).join("");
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
            <div class="pc-footer">
                ${pc.status === "available"
                    ? `<button onclick="openReserve(${pc.id}, '${pc.name.replace(/'/g, "\\'")}', ${pc.price})">Pirkt / Rezervēt</button>`
                    : `<span class="sold-label">PĀRDOTS</span>`}
            </div>
        </article>`;
    }).join("");
}

$("#pc-search").addEventListener("input", loadPCs);
$("#pc-category").addEventListener("change", loadPCs);
$("#pc-sort").addEventListener("change", loadPCs);

function openReserve(id, name, price) {
    $("#reserve-pc-id").value = id;
    $("#reserve-pc-title").textContent = `Rezervēt: ${name} (${price} €)`;
    $("#reserve-modal").classList.remove("hidden");
}

$("#reserve-cancel").addEventListener("click", () => $("#reserve-modal").classList.add("hidden"));

$("#reserve-submit").addEventListener("click", async () => {
    const payload = {
        pc_id: $("#reserve-pc-id").value,
        customer_name: $("#ord-name").value,
        contact: $("#ord-contact").value,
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
        showToast("Rezervācija nosūtīta! Meistars ar tevi sazināsies.", "success");
    } else {
        showToast(data.error || "Kļūda saglabājot pasūtījumu", "error");
    }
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

// Remonta pieteikums & Statusa pārbaude
$("#repair-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const payload = {
        customer_name: $("#rep-name").value,
        contact: $("#rep-contact").value,
        device: $("#rep-device").value,
        service_type: $("#rep-type").value,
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
                Pieteikums pieņemts! Tavs izsekošanas kods: <strong>${data.code}</strong>
                <button type="button" class="btn-outline-sm" onclick="copyText('${data.code}', 'Kods ${data.code}')">Kopēt kodu</button>
            </div>`;
        $("#track-code").value = data.code;
        e.target.reset();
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
        $("#track-result").innerHTML = `
            <div class="track-card">
                <div><strong>${data.code}</strong> &mdash; ${data.device} (${data.service_type})</div>
                <div>Statuss: <span class="badge">${data.status}</span> &bull; Aprēķinātā cena: <strong>${data.price} &euro;</strong></div>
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
        showToast("Meistara Seifs atslēgts", "success");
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
    loadNotes();
    loadAdminOrders();
    loadAdminPCs();
    loadAdminRepairs();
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
    loadStats();
    showToast("Datora statuss atjaunināts");
}

async function deletePC(id) {
    await fetch(`/api/pcs/${id}`, { method: "DELETE" });
    loadPCs();
    loadAdminPCs();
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
                    <strong>${o.pc_name || "Dators"} (${o.pc_price || 0} &euro;)</strong>
                    <span class="badge">${o.status || "Jauns"}</span>
                </div>
                <div class="small">${o.customer_name} (${o.contact})</div>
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
                <strong>${r.code}</strong> &mdash; ${r.customer_name} (${r.contact})
                <div class="small">${r.device} [${r.service_type}]: ${r.problem}</div>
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
    loadStats();
    showToast("Remonta statuss un piezīme saglabāta!", "success");
}

// Sākotnējā datu ielāde
loadStats();
loadPCs();
loadServices();
loadReviews();