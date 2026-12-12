let servicesData = [];

function escapeHtml(str) {
    return String(str)
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;");
}

function showSection(name) {
    document.querySelectorAll(".page-section").forEach(s => s.classList.add("hidden"));
    document.querySelectorAll(".nav-btn").forEach(b => b.classList.toggle("active", b.dataset.section === name));
    document.getElementById(`sec-${name}`).classList.remove("hidden");
    if (name === "vault") checkVaultSession();
}

async function loadPCs() {
    const q = encodeURIComponent(document.getElementById("pc-search").value.trim());
    const cat = encodeURIComponent(document.getElementById("pc-category").value);
    const res = await fetch(`/api/pcs?q=${q}&category=${cat}`);
    const pcs = await res.json();

    const grid = document.getElementById("pc-grid");
    if (!pcs.length) {
        grid.innerHTML = `<p class="muted">Nav atrastu datoru pēc šī filtra.</p>`;
        return;
    }

    grid.innerHTML = pcs.map(pc => {
        const isSold = pc.status === "sold";
        return `
            <div class="card pc-card ${isSold ? "sold-card" : ""}">
                <div class="pc-top">
                    <span class="badge">${escapeHtml(pc.category)}</span>
                    <span class="price">${pc.price.toFixed(0)} €</span>
                </div>
                <h3>${escapeHtml(pc.title)}</h3>
                <p class="specs">${escapeHtml(pc.specs)}</p>
                <p class="muted small">${escapeHtml(pc.condition)}</p>
                <div class="pc-footer">
                    ${isSold
                        ? `<span class="sold-label">PĀRDOTS</span>`
                        : `<button onclick="openBuyModal(${pc.id}, '${escapeHtml(pc.title)}')">Pirkt / Rezervēt</button>`
                    }
                </div>
            </div>
        `;
    }).join("");
}

function openBuyModal(id, title) {
    document.getElementById("modal-pc-id").value = id;
    document.getElementById("modal-pc-title").textContent = `Rezervēt: ${title}`;
    document.getElementById("buy-modal").classList.remove("hidden");
}

function closeBuyModal() {
    document.getElementById("buy-modal").classList.add("hidden");
}

async function confirmOrder() {
    const pc_id = document.getElementById("modal-pc-id").value;
    const buyer_name = document.getElementById("buyer-name").value.trim();
    const buyer_contact = document.getElementById("buyer-contact").value.trim();
    const note = document.getElementById("buyer-note").value.trim();

    const res = await fetch("/api/orders", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ pc_id, buyer_name, buyer_contact, note })
    });
    const data = await res.json();
    if (!res.ok) {
        alert(data.error || "Kļūda!");
        return;
    }
    alert("Rezervācija nosūtīta! Meistars ar tevi sazināsies.");
    document.getElementById("buyer-name").value = "";
    document.getElementById("buyer-contact").value = "";
    document.getElementById("buyer-note").value = "";
    closeBuyModal();
}

async function loadServices() {
    const res = await fetch("/api/services");
    servicesData = await res.json();

    document.getElementById("services-list").innerHTML = servicesData.map(s => `
        <div class="service-row">
            <div>
                <strong>${escapeHtml(s.name)}</strong>
                <div class="muted small">${escapeHtml(s.mode)}  ~${s.minutes} min</div>
            </div>
            <span class="price-tag">${s.price.toFixed(0)} €</span>
        </div>
    `).join("");

    document.getElementById("calc-options").innerHTML = servicesData.map((s, idx) => `
        <label class="calc-item">
            <input type="checkbox" data-idx="${idx}" onchange="recalcEstimate()">
            <span>${escapeHtml(s.name)} (${escapeHtml(s.mode)})</span>
            <strong>${s.price.toFixed(0)} €</strong>
        </label>
    `).join("");
}

function recalcEstimate() {
    let total = 0;
    let mins = 0;
    document.querySelectorAll("#calc-options input:checked").forEach(cb => {
        const item = servicesData[parseInt(cb.dataset.idx, 10)];
        total += item.price;
        mins += item.minutes;
    });
    document.getElementById("calc-total").textContent = `${total.toFixed(2)} €`;
    document.getElementById("calc-time").textContent = `${mins} min`;
}

async function submitRepair() {
    const payload = {
        client_name: document.getElementById("rep-name").value.trim(),
        contact: document.getElementById("rep-contact").value.trim(),
        device: document.getElementById("rep-device").value.trim(),
        service_type: document.getElementById("rep-type").value,
        problem: document.getElementById("rep-problem").value.trim()
    };
    const res = await fetch("/api/repairs", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload)
    });
    const data = await res.json();
    const out = document.getElementById("rep-result");
    if (!res.ok) {
        out.textContent = data.error;
        return;
    }
    out.innerHTML = `Pieteikums reģistrēts! Tavs izsekošanas kods: <strong>${escapeHtml(data.ticket_code)}</strong>`;
    document.getElementById("rep-problem").value = "";
}

async function trackRepair() {
    const code = document.getElementById("track-code").value.trim();
    const out = document.getElementById("track-result");
    if (!code) return;
    const res = await fetch(`/api/repairs/track/${encodeURIComponent(code)}`);
    const data = await res.json();
    if (!res.ok) {
        out.textContent = data.error;
        return;
    }
    out.innerHTML = `
        <strong>${escapeHtml(data.ticket_code)}</strong> (${escapeHtml(data.device)})<br>
        Režīms: ${escapeHtml(data.service_type)} | Statuss: <strong>${escapeHtml(data.status)}</strong> | Tāme: <strong>${data.estimated_price} €</strong>
    `;
}

async function checkVaultSession() {
    const res = await fetch("/api/vault/status");
    const data = await res.json();
    setVaultUI(data.is_admin);
}

async function unlockVault() {
    const pin = document.getElementById("vault-pin").value;
    const res = await fetch("/api/vault/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ pin })
    });
    const data = await res.json();
    if (!res.ok) {
        document.getElementById("vault-login-msg").textContent = data.error;
        return;
    }
    document.getElementById("vault-pin").value = "";
    setVaultUI(true);
}

async function lockVault() {
    await fetch("/api/vault/logout", { method: "POST" });
    setVaultUI(false);
}

function setVaultUI(isAdmin) {
    document.getElementById("vault-locked").classList.toggle("hidden", isAdmin);
    document.getElementById("vault-unlocked").classList.toggle("hidden", !isAdmin);
    if (isAdmin) {
        loadVaultNotes();
        loadAdminOrders();
        loadAdminRepairs();
    }
}

async function loadVaultNotes() {
    const q = encodeURIComponent(document.getElementById("vault-search").value.trim());
    const res = await fetch(`/api/vault/notes?q=${q}`);
    if (!res.ok) return;
    const notes = await res.json();
    document.getElementById("vault-notes-list").innerHTML = notes.map(n => `
        <div class="vault-item">
            <div class="pc-top">
                <span class="badge">${escapeHtml(n.category)}  ${escapeHtml(n.difficulty)}</span>
                <button class="btn-danger-sm" onclick="deleteVaultNote(${n.id})">Dzēst</button>
            </div>
            <h4>${escapeHtml(n.title)}</h4>
            <p>${escapeHtml(n.solution)}</p>
            ${n.commands ? `<code>${escapeHtml(n.commands)}</code>` : ""}
        </div>
    `).join("");
}

async function addVaultNote() {
    const payload = {
        title: document.getElementById("vn-title").value.trim(),
        category: document.getElementById("vn-cat").value.trim() || "Diagnostika",
        difficulty: document.getElementById("vn-diff").value,
        solution: document.getElementById("vn-sol").value.trim(),
        commands: document.getElementById("vn-cmd").value.trim()
    };
    const res = await fetch("/api/vault/notes", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload)
    });
    if (!res.ok) return;
    document.getElementById("vn-title").value = "";
    document.getElementById("vn-sol").value = "";
    document.getElementById("vn-cmd").value = "";
    loadVaultNotes();
}

async function deleteVaultNote(id) {
    await fetch(`/api/vault/notes/${id}`, { method: "DELETE" });
    loadVaultNotes();
}

async function addNewPC() {
    const payload = {
        title: document.getElementById("new-pc-title").value.trim(),
        category: document.getElementById("new-pc-cat").value,
        specs: document.getElementById("new-pc-specs").value.trim(),
        condition: document.getElementById("new-pc-cond").value.trim() || "Lietots, pārbaudīts",
        price: parseFloat(document.getElementById("new-pc-price").value || "0")
    };
    const res = await fetch("/api/pcs", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload)
    });
    if (!res.ok) return;
    document.getElementById("new-pc-title").value = "";
    document.getElementById("new-pc-specs").value = "";
    document.getElementById("new-pc-price").value = "";
    loadPCs();
    loadAdminOrders();
    alert("Dators pievienots veikalam!");
}

async function loadAdminOrders() {
    const [ordersRes, pcsRes] = await Promise.all([fetch("/api/orders"), fetch("/api/pcs")]);
    if (!ordersRes.ok) return;
    const orders = await ordersRes.json();
    const pcs = await pcsRes.json();

    const ordersHtml = orders.map(o => `
        <div class="service-row">
            <div>
                <strong>${escapeHtml(o.pc_title)}</strong> (${o.price} €)<br>
                <span class="small">${escapeHtml(o.buyer_name)} — ${escapeHtml(o.buyer_contact)} (${escapeHtml(o.note)})</span>
            </div>
        </div>
    `).join("") || `<p class="muted small">Nav jaunu pirkuma pieteikumu.</p>`;

    const pcsManageHtml = pcs.map(p => `
        <div class="service-row">
            <span>${escapeHtml(p.title)} (${p.status})</span>
            <div>
                <button class="btn-outline-sm" onclick="togglePC(${p.id})">${p.status === "available" ? "Atzīmēt Pārdots" : "Atgriezt"}</button>
                <button class="btn-danger-sm" onclick="removePC(${p.id})"></button>
            </div>
        </div>
    `).join("");

    document.getElementById("admin-orders-list").innerHTML = ordersHtml + `<hr style="border-color:#263244;"><h4>Veikala pārvaldība</h4>` + pcsManageHtml;
}

async function togglePC(id) {
    await fetch(`/api/pcs/${id}/toggle`, { method: "PATCH" });
    loadPCs();
    loadAdminOrders();
}

async function removePC(id) {
    await fetch(`/api/pcs/${id}`, { method: "DELETE" });
    loadPCs();
    loadAdminOrders();
}

async function loadAdminRepairs() {
    const res = await fetch("/api/repairs");
    if (!res.ok) return;
    const repairs = await res.json();
    document.getElementById("admin-repairs-list").innerHTML = repairs.map(r => `
        <div class="repair-admin-row">
            <div>
                <strong>${escapeHtml(r.ticket_code)}</strong>  ${escapeHtml(r.client_name)} (${escapeHtml(r.contact)})<br>
                <span class="small">${escapeHtml(r.device)} [${escapeHtml(r.service_type)}]: ${escapeHtml(r.problem)}</span>
            </div>
            <div class="inline-form">
                <select id="st-${r.id}">
                    ${["Pieņemts", "Diagnostikā", "Procesā", "Gatavs"].map(s => `<option value="${s}" ${r.status === s ? "selected" : ""}>${s}</option>`).join("")}
                </select>
                <input type="number" id="pr-${r.id}" value="${r.estimated_price}" style="width:85px;">
                <button onclick="saveRepairStatus(${r.id})">Saglabāt</button>
            </div>
        </div>
    `).join("");
}

async function saveRepairStatus(id) {
    const status = document.getElementById(`st-${id}`).value;
    const estimated_price = parseFloat(document.getElementById(`pr-${id}`).value || "0");
    await fetch(`/api/repairs/${id}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ status, estimated_price })
    });
    alert("Remonta statuss atjaunināts!");
}

loadPCs();
loadServices();