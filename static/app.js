function escapeHtml(value) {
  return String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

// Autors: Guntis Šenvalds
const $ = (sel) => document.querySelector(sel);
const $$ = (sel) => document.querySelectorAll(sel);

window.allPCsCache = window.allPCsCache || [];
let compareIds = [];
let latestBuild = null;
let selectedRes = "1080";
let currentUser = null;
let cart = JSON.parse(localStorage.getItem("db_cart") || "[]");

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

$("#mobile-menu-toggle").addEventListener("click", () => {
    $("#main-nav").classList.toggle("open");
});

function getDefaultPcImage(pc) {
    if (pc.image_filename) return `/static/product_images/${pc.image_filename}`;
    const txt = `${pc.name || ""} ${pc.title || ""} ${pc.category || ""} ${pc.specs || ""}`.toLowerCase();
    if (txt.includes("thinkpad") || txt.includes("laptop") || txt.includes("portat")) return "/static/product_images/laptop_pro.svg";
    if (txt.includes("rtx 40") || txt.includes("rtx 30") || txt.includes("rx 7") || txt.includes("videokarte") || (pc.item_type === "Komponente" && txt.includes("gb oc"))) return "/static/product_images/gpu_card.svg";
    if (pc.item_type === "Komponente" || txt.includes("nvme") || txt.includes("ssd") || txt.includes("kingston") || txt.includes("ryzen 5 5600x +")) return "/static/product_images/ssd_ram.svg";
    if (txt.includes("silent") || txt.includes("workstation") || txt.includes("office") || txt.includes("darbam")) return "/static/product_images/workstation_pc.svg";
    return "/static/product_images/gaming_pc.svg";
}

function switchTab(target) {
    $$(".nav-btn").forEach((b) => b.classList.toggle("active", b.dataset.tab === target));
    $$(".tab-section").forEach((sec) => sec.classList.add("hidden"));
    const panel = $(`#tab-${target}`);
    if (panel) {
        panel.classList.remove("hidden");
        const nav = document.querySelector(".navbar");
        const offset = nav ? nav.offsetHeight + 12 : 72;
        const y = panel.getBoundingClientRect().top + window.scrollY - offset;
        window.scrollTo({ top: Math.max(0, y), behavior: "smooth" });
    }
    const mainNav = $("#main-nav");
    if (mainNav) mainNav.classList.remove("open");
    if (target === "account") refreshCustomerProfile();
    if (target === "vault") loadVaultServices();
}

$$(".nav-btn").forEach((btn) => btn.addEventListener("click", () => switchTab(btn.dataset.tab)));

// -------------------- IEPIRKUMU GROZS --------------------

function saveCart() {
    localStorage.setItem("db_cart", JSON.stringify(cart));
    const count = cart.reduce((acc, item) => acc + item.qty, 0);
    $("#cart-count").textContent = count;
}

function addToCart(pcId) {
    const pc = allPCsCache.find((p) => p.id === pcId);
    if (!pc || pc.status !== "available") return;
    const existing = cart.find((x) => x.id === pcId);
    if (existing) {
        if (existing.qty >= pc.stock_qty) {
            showToast(`Noliktavā ir tikai ${pc.stock_qty} gab.`, "error");
            return;
        }
        existing.qty += 1;
    } else {
        cart.push({ id: pc.id, name: pc.name, price: Number(pc.price), qty: 1, max: pc.stock_qty });
    }
    saveCart();
    showToast(`"${pc.name}" pievienots grozam!`, "success");
}

function renderCartModal() {
    const list = $("#cart-items-list");
    if (!cart.length) {
        list.innerHTML = `<p class="muted small">Tavs grozs ir tukšs. Pievieno lietotus vai jaunus datorus un detaļas no veikala!</p>`;
        $("#cart-total-price").textContent = "0 €";
        return;
    }
    list.innerHTML = cart.map((it, idx) => `
        <div class="service-row">
            <div>
                <strong>${it.name}</strong>
                <div class="small muted">${it.price} &euro; &times; ${it.qty} gab.</div>
            </div>
            <div class="inline-form">
                <button type="button" class="btn-outline-sm" onclick="changeCartQty(${idx}, -1)">-</button>
                <strong>${it.qty}</strong>
                <button type="button" class="btn-outline-sm" onclick="changeCartQty(${idx}, 1)">+</button>
                <button type="button" class="btn-danger-sm" onclick="removeCartItem(${idx})">&times;</button>
            </div>
        </div>
    `).join("");

    const sub = cart.reduce((s, x) => s + x.price * x.qty, 0);
    const deliv = $("#cart-delivery").value.includes("pakomāts") ? 3 : 0;
    $("#cart-total-price").textContent = `${(sub + deliv).toFixed(0)} €`;
}

function changeCartQty(idx, delta) {
    const item = cart[idx];
    if (!item) return;
    const next = item.qty + delta;
    if (next <= 0) cart.splice(idx, 1);
    else if (next <= (item.max || 1)) item.qty = next;
    else showToast(`Pieejami tikai ${item.max} gab.`, "error");
    saveCart();
    renderCartModal();
}

function removeCartItem(idx) {
    cart.splice(idx, 1);
    saveCart();
    renderCartModal();
}

$("#cart-open-btn").addEventListener("click", () => {
    if (currentUser) {
        if (!$("#cart-name").value) $("#cart-name").value = currentUser.name;
        if (!$("#cart-contact").value) $("#cart-contact").value = `${currentUser.phone} (${currentUser.email})`;
    }
    renderCartModal();
    $("#cart-modal").classList.remove("hidden");
});
$("#cart-close-btn").addEventListener("click", () => $("#cart-modal").classList.add("hidden"));
$("#cart-delivery").addEventListener("change", renderCartModal);

$("#cart-submit-btn").addEventListener("click", async () => {
    if (!cart.length) {
        showToast("Grozs ir tukšs!", "error");
        return;
    }
    const res = await fetch("/api/orders", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
            items: cart,
            delivery_method: $("#cart-delivery").value,
            payment_method: $("#cart-payment").value,
            customer_name: $("#cart-name").value,
            contact: $("#cart-contact").value,
            promo_code: $("#cart-promo").value,
            note: $("#cart-note").value
        })
    });
    const data = await res.json();
    if (data.ok) {
        cart = [];
        saveCart();
        $("#cart-modal").classList.add("hidden");
        showToast(`Pasūtījums #DB-ORD-${data.order_id} noformēts! Atveram rēķinu...`, "success");
        if (data.order_id) window.open(`/order/${data.order_id}`, "_blank");
        loadPCs();
        loadStats();
        if (currentUser) refreshCustomerProfile();
    } else {
        showToast(data.error || "Kļūda noformējot grozu", "error");
    }
});

// -------------------- KLIENTU REĢISTRĀCIJA & AUTORIZĀCIJA --------------------

function openAuthModal(mode = "login") {
    $("#auth-modal").classList.remove("hidden");
    $("#auth-modal-err").textContent = "";
    const isLogin = mode === "login";
    $("#auth-tab-login").classList.toggle("active", isLogin);
    $("#auth-tab-reg").classList.toggle("active", !isLogin);
    $("#login-form").classList.toggle("hidden", !isLogin);
    $("#register-form").classList.toggle("hidden", isLogin);
}

$("#auth-header-btn").addEventListener("click", () => {
    if (currentUser) switchTab("account");
    else openAuthModal("login");
});

$("#auth-close-btn").addEventListener("click", () => $("#auth-modal").classList.add("hidden"));
$("#auth-tab-login").addEventListener("click", () => openAuthModal("login"));
$("#auth-tab-reg").addEventListener("click", () => openAuthModal("register"));

$("#login-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const res = await fetch("/api/auth/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email: $("#login-email").value, password: $("#login-pass").value })
    });
    const data = await res.json();
    if (data.ok) {
        $("#auth-modal").classList.add("hidden");
        $("#login-pass").value = "";
        showToast(`Sveiks atpakaļ, ${data.user.name}!`, "success");
        await refreshCustomerProfile();
    } else {
        $("#auth-modal-err").textContent = data.error;
    }
});

$("#register-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const res = await fetch("/api/auth/register", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
            name: $("#reg-name").value,
            email: $("#reg-email").value,
            phone: $("#reg-phone").value,
            password: $("#reg-pass").value
        })
    });
    const data = await res.json();
    if (data.ok) {
        $("#auth-modal").classList.add("hidden");
        $("#reg-pass").value = "";
        showToast(`Konts izveidots! Laipni lūgts, ${data.user.name}!`, "success");
        await refreshCustomerProfile();
    } else {
        $("#auth-modal-err").textContent = data.error;
    }
});

$("#acc-logout-btn").addEventListener("click", async () => {
    await fetch("/api/auth/logout", { method: "POST" });
    currentUser = null;
    showToast("Tu esi izrakstījies no konta.");
    await refreshCustomerProfile();
});

async function refreshCustomerProfile() {
    const res = await fetch("/api/auth/me");
    const data = await res.json();

    if (!data.authenticated) {
        currentUser = null;
        $("#auth-header-btn").textContent = "Ielogoties / Profils";
        $("#account-logged-out").classList.remove("hidden");
        $("#account-logged-in").classList.add("hidden");
        $("#vault-guest-warn").classList.remove("hidden");
        return;
    }

    currentUser = data.user;
    $("#auth-header-btn").textContent = ` ${currentUser.name.split(" ")[0]}`;
    $("#vault-guest-warn").classList.add("hidden");

    if (!$("#rep-name").value) $("#rep-name").value = currentUser.name;
    if (!$("#rep-contact").value) $("#rep-contact").value = `${currentUser.phone} (${currentUser.email})`;
    if (!$("#tr-name").value) $("#tr-name").value = currentUser.name;
    if (!$("#tr-contact").value) $("#tr-contact").value = `${currentUser.phone} (${currentUser.email})`;

    $("#account-logged-out").classList.add("hidden");
    $("#account-logged-in").classList.remove("hidden");
    $("#acc-name").textContent = currentUser.name;
    $("#acc-meta").textContent = `E-pasts: ${currentUser.email}  Telefons: ${currentUser.phone}`;

    $("#acc-orders-list").innerHTML = data.orders.length ? data.orders.map((o) => `
        <div class="vault-item">
            <div class="pc-top">
                <strong>#DB-ORD-${o.id} — ${o.item_name}</strong>
                <div class="inline-form">
                    <span class="badge">${o.status}</span>
                    <a href="/order/${o.id}" target="_blank" class="btn-outline-sm">Rēķins</a>
                </div>
            </div>
            <div class="small muted">
                ${o.delivery_method} &bull; ${o.payment_method || "Apmaksa saņemot"} &bull; <strong>${o.final_price || 0} &euro;</strong>
            </div>
        </div>
    `).join("") : `<p class="muted small">Tev vēl nav veikala pasūtījumu.</p>`;

    $("#acc-vault-list").innerHTML = data.vault_requests.length ? data.vault_requests.map((v) => `
        <div class="vault-item">
            <div class="pc-top"><strong>${v.ticket_code} — ${v.service_name}</strong><span class="badge">${v.status}</span></div>
            <div class="small muted">Augšupielādētais fails: <strong>${v.original_filename || "Nav"}</strong></div>
            <div class="small">Speciālista atbilde: <em>${v.admin_reply || "Gaida apstrādi"}</em></div>
            ${v.reply_stored_filename ? `<div style="margin-top:0.45rem;"><a href="/api/vault/download/${v.id}" class="btn-outline-sm">&#8681; Lejupielādēt atgūto failu (${v.reply_original_filename})</a></div>` : ""}
        </div>
    `).join("") : `<p class="muted small">Nav Seifa failu.</p>`;

    $("#acc-trade-list").innerHTML = (data.trade_ins && data.trade_ins.length) ? data.trade_ins.map((t) => `
        <div class="vault-item">
            <div class="pc-top"><strong>Trade-in: ${t.item_title}</strong><span class="badge">${t.status}</span></div>
            <div class="small">Piedāvājums: <em>${t.admin_offer || "Gaida meistara novērtējumu"}</em></div>
        </div>
    `).join("") : "";

    $("#acc-repairs-list").innerHTML = data.repairs.length ? data.repairs.map((r) => `
        <div class="service-row">
            <div><strong>${r.code} — ${r.device}</strong><div class="muted small">${r.problem}</div></div>
            <div class="inline-form">
                <span class="badge">${r.status}</span>
                <a href="/receipt/${r.code}" target="_blank" class="btn-outline-sm">QR Kvīts</a>
            </div>
        </div>
    `).join("") : `<p class="muted small">Nav remonta pieteikumu.</p>`;
}

// -------------------- TRADE-IN & SEIFS --------------------

$("#tradein-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const fd = new FormData();
    fd.append("customer_name", $("#tr-name").value);
    fd.append("contact", $("#tr-contact").value);
    fd.append("item_title", $("#tr-title").value);
    fd.append("specs", $("#tr-specs").value);
    fd.append("desired_price", $("#tr-price").value || "0");
    if ($("#tr-photo").files.length > 0) fd.append("photo", $("#tr-photo").files[0]);
    const res = await fetch("/api/trade-ins", { method: "POST", body: fd });
    const data = await res.json();
    if (data.ok) {
        $("#tradein-result").innerHTML = `<div class="track-card"><strong>Piedāvājums nosūtīts!</strong><div class="small">Meistars izskatīs tavu tehniku un sazināsies ar tevi.</div></div>`;
        e.target.reset();
        showToast("Trade-in pieteikums nosūtīts!", "success");
    } else {
        showToast(data.error || "Kļūda", "error");
    }
});

async function loadVaultServices() {
    const res = await fetch("/api/vault/services");
    const services = await res.json();
    $("#vault-srv-select").innerHTML = services.map((s) => `<option value="${s.id}">${s.name} (${s.price} €  ~${s.eta})</option>`).join("");
    $("#vault-services-list").innerHTML = services.map((s) => `
        <div class="service-row">
            <div>
                <strong>${s.name}</strong>
                <div class="muted small">${s.desc}</div>
                <div class="small" style="color:var(--accent-light);">Paredzamais laiks: ${s.eta}</div>
            </div>
            <span class="price-tag">${s.price} &euro;</span>
        </div>
    `).join("");
}

$("#vault-upload-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    if (!currentUser) {
        openAuthModal("login");
        showToast("Vispirms ielogojies savā klienta kontā!", "error");
        return;
    }
    const fd = new FormData();
    fd.append("service_id", $("#vault-srv-select").value);
    fd.append("notes", $("#vault-notes").value);
    fd.append("ownership_confirmed", $("#vault-ownership").checked ? "1" : "0");
    if ($("#vault-file-input").files.length > 0) {
        fd.append("archive_file", $("#vault-file-input").files[0]);
    }
    const res = await fetch("/api/vault/requests", { method: "POST", body: fd });
    const data = await res.json();
    if (data.ok) {
        $("#vault-upload-result").innerHTML = `
            <div class="track-card">
                <div><strong>Pieprasījums ${data.ticket_code} reģistrēts Seifā!</strong></div>
                <div class="small">Faila analīze: <code>${data.archive_info}</code></div>
            </div>`;
        e.target.reset();
        showToast(`Fails augšupielādēts! Kods: ${data.ticket_code}`, "success");
        refreshCustomerProfile();
    } else {
        showToast(data.error || "Kļūda augšupielādējot failu", "error");
    }
});

// -------------------- VEIKALS & PRECES DETALIZĒTĀ GALERIJA --------------------

function openProductDetail(pcId) {
    const pc = allPCsCache.find((p) => p.id === pcId);
    if (!pc) return;
    $("#pd-title").textContent = pc.name;
    const gallery = (pc.gallery && pc.gallery.length) ? pc.gallery : (pc.image_filename ? [pc.image_filename] : []);

    const mainImgHtml = gallery.length
        ? `<img id="pd-main-img" src="/static/product_images/${gallery[0]}" alt="${pc.name}" style="width:100%; max-height:330px; object-fit:contain; background:#050914; border-radius:12px; border:1px solid var(--border);">`
        : `<div style="height:180px; border-radius:12px; border:1px dashed var(--border); display:flex; align-items:center; justify-content:center; color:var(--muted);">Datoru Bunkurs — pārbaudīta komponente</div>`;

    const thumbsHtml = gallery.length > 1
        ? `<div class="inline-form" style="margin-top:0.6rem;">${gallery.map((g, i) => `
               <img src="/static/product_images/${g}" onclick="$('#pd-main-img').src='/static/product_images/${g}'"
                    style="width:62px; height:62px; object-fit:cover; border-radius:8px; cursor:pointer; border:2px solid ${i === 0 ? 'var(--accent-light)' : 'var(--border)'};">
           `).join("")}</div>`
        : "";

    $("#pd-body").innerHTML = `
        ${mainImgHtml}
        ${thumbsHtml}
        <div class="pc-top" style="margin-top:1rem;">
            <div class="inline-form">
                <span class="badge">${pc.is_new ? "JAUNS" : `LIETOTS  ${pc.grade}`}</span>
                <span class="badge">${pc.item_type}</span>
                <span class="warranty-tag">&#10003; ${pc.warranty}</span>
            </div>
            <span class="price" style="font-size:1.45rem;">${pc.price} &euro;</span>
        </div>
        <p class="small" style="margin:0.75rem 0;"><strong>Specifikācija:</strong> ${pc.specs}</p>
        <p class="small muted"><strong>Stāvoklis un pārbaude:</strong> ${pc.condition}</p>
        <div class="inline-form" style="margin-top:1rem;">
            ${pc.status === "available" ? `<button type="button" onclick="addToCart(${pc.id}); $('#product-detail-modal').classList.add('hidden');">+ Pievienot grozam</button>` : `<span class="sold-label">PĀRDOTS</span>`}
            <button type="button" class="btn-outline" onclick="askAboutProduct('${pc.name.replace(/'/g, "\\'")}')">Uzdot jautājumu par šo preci</button>
            <a href="/certificate/${pc.id}" target="_blank" class="btn-outline-sm">Testa sertifikāts</a>
        </div>
    `;
    $("#product-detail-modal").classList.remove("hidden");
}

function askAboutProduct(productName) {
    $("#product-detail-modal").classList.add("hidden");
    $("#ai-panel").classList.remove("hidden");
    $("#ai-input").value = `Vai "${productName}" ir uz vietas un derēs manam datoram? Kādas ir tā galvenās priekšrocības?`;
    $("#ai-input").focus();
    const aiForm = $("#ai-form");
    if (aiForm) aiForm.dispatchEvent(new Event("submit", { cancelable: true, bubbles: true }));
}

$("#pc-max-price").addEventListener("input", (e) => {
    $("#pc-max-price-val").textContent = `${e.target.value} €`;
});
$("#pc-max-price").addEventListener("change", loadPCs);

$("#pc-reset-filters").addEventListener("click", () => {
    $("#pc-search").value = "";
    $("#pc-type-filter").value = "";
    $("#pc-cond-filter").value = "";
    $("#pc-category").value = "";
    $("#pc-max-price").value = 1500;
    $("#pc-max-price-val").textContent = "1500 €";
    $("#pc-sort").value = "default";
    loadPCs();
});

async function loadPCs() {
    const q = encodeURIComponent($("#pc-search").value);
    const itemType = encodeURIComponent($("#pc-type-filter").value);
    const cond = encodeURIComponent($("#pc-cond-filter").value);
    const cat = encodeURIComponent($("#pc-category").value);
    const maxP = encodeURIComponent($("#pc-max-price").value);
    const sort = encodeURIComponent($("#pc-sort").value);
    const res = await fetch(`/api/pcs?q=${q}&item_type=${itemType}&condition=${cond}&category=${cat}&max_price=${maxP}&sort=${sort}`);
    const pcs = await res.json();
    window.allPCsCache = pcs; window.dispatchEvent(new CustomEvent("bunkurs:pcs-updated", { detail: window.allPCsCache }));

    const grid = $("#pc-grid");
    if (!pcs.length) {
        grid.innerHTML = `<p class="muted">Pēc izvēlētajiem filtriem preces netika atrastas.</p>`;
        return;
    }

    grid.innerHTML = pcs.map((pc) => {
        const specTags = pc.specs.split("|").map((s) => `<span class="spec-chip">${s.trim()}</span>`).join("");
        const isCompared = compareIds.includes(pc.id);
        const condBadge = pc.is_new
            ? `<span class="badge" style="background:rgba(16,185,129,0.18); color:#10b981;">JAUNS</span>`
            : `<span class="badge" style="background:rgba(245,158,11,0.18); color:#f59e0b;">LIETOTS &bull; ${pc.grade || "A+"}</span>`;

        const galCount = (pc.gallery || []).length;
        const imgSrc = getDefaultPcImage(pc);
        const mediaHtml = imgSrc
            ? `<div style="position:relative; margin-bottom:0.75rem; cursor:pointer; overflow:hidden; border-radius:10px; border:1px solid var(--border); background:#0b1324;" onclick="openProductDetail(${pc.id})">
                   <img src="${imgSrc}" alt="${pc.name || pc.title || 'Dators'}" style="width:100%; height:168px; object-fit:cover; display:block;">
                   ${galCount > 1 ? `<span class="badge" style="position:absolute; right:8px; bottom:8px; background:rgba(7,13,25,0.82); color:#fff;">1/${galCount} foto</span>` : ""}
               </div>`
            : `<div onclick="openProductDetail(${pc.id})" style="cursor:pointer; margin-bottom:0.75rem; height:96px; border-radius:10px; border:1px dashed var(--border); background:rgba(56,189,248,0.05); display:flex; align-items:center; justify-content:center; flex-direction:column; color:var(--muted);">
                   <strong style="font-size:0.84rem; color:var(--accent-light);">${pc.item_type === "Komponente" ? "KOMPONENTE / DETAĻA" : "STACIONĀRAIS DATORS"}</strong>
                   <span style="font-size:0.75rem;">${pc.category} &bull; Spied detalizētam skatam</span>
               </div>`;

        return `
        <article class="card pc-card ${pc.status === "sold" ? "sold-card" : ""}">
            <div>
                ${mediaHtml}
                <div class="pc-top" style="flex-wrap:wrap;">
                    <div class="inline-form">
                        ${condBadge}
                        <span class="badge">${pc.item_type || "Dators"}</span>
                    </div>
                    <span class="price">${Number(pc.price).toFixed(0)} &euro;</span>
                </div>
                <h3 style="margin:0.5rem 0 0.35rem; cursor:pointer;" onclick="openProductDetail(${pc.id})">${pc.name}</h3>
                <div class="spec-chips">${specTags}</div>
                <p class="muted small">${pc.condition}</p>
                <div class="pc-top small" style="margin-top:0.35rem;">
                    <span class="warranty-tag">&#10003; ${pc.warranty || "12 mēnešu garantija"}</span>
                    <span class="muted">Noliktavā: <strong>${pc.stock_qty || 1} gab.</strong></span>
                </div>
            </div>
            <div class="pc-footer pc-top" style="flex-wrap:wrap;">
                ${pc.status === "available"
                    ? `<div class="inline-form">
                           <button onclick="addToCart(${pc.id})">+ Grozā</button>
                           <button class="btn-outline-sm" onclick="openReserve(${pc.id}, '${pc.name.replace(/'/g, "\\'")}', ${pc.price})">Pirkt uzreiz</button>
                       </div>`
                    : `<span class="sold-label">PĀRDOTS</span>`}
                <div class="inline-form">
                    <button type="button" class="btn-outline-sm" onclick="openProductDetail(${pc.id})">Detaļas</button>
                    <button type="button" class="btn-outline-sm" onclick="toggleCompare(${pc.id})">${isCompared ? " Salīdzināts" : "+ Salīdzināt"}</button>
                </div>
            </div>
        </article>`;
    }).join("");
}

function toggleCompare(id) {
    if (compareIds.includes(id)) compareIds = compareIds.filter((x) => x !== id);
    else {
        if (compareIds.length >= 3) { showToast("Var salīdzināt līdz 3 precēm.", "error"); return; }
        compareIds.push(id);
    }
    renderCompareBar();
    loadPCs();
}

function renderCompareBar() {
    const bar = $("#compare-bar");
    if (!compareIds.length) { bar.classList.add("hidden"); return; }
    const names = compareIds.map((id) => allPCsCache.find((p) => p.id === id)?.name).filter(Boolean).join(" vs ");
    bar.classList.remove("hidden");
    bar.innerHTML = `<span>Salīdzināšanai (${compareIds.length}/3): <strong>${names}</strong></span>
        <div class="inline-form">
            <button type="button" class="btn-outline-sm" onclick="openCompareModal()">Atvērt tabulu</button>
            <button type="button" class="btn-danger-sm" onclick="clearCompare()">Notīrīt</button>
        </div>`;
}

function clearCompare() { compareIds = []; renderCompareBar(); loadPCs(); }

function openCompareModal() {
    const selected = compareIds.map((id) => allPCsCache.find((p) => p.id === id)).filter(Boolean);
    if (selected.length < 2) { showToast("Izvēlies vismaz 2 preces.", "error"); return; }
    $("#compare-table-wrap").innerHTML = `
        <table class="cmp-table">
            <thead><tr><th>Parametrs</th>${selected.map((p) => `<th>${p.name}</th>`).join("")}</tr></thead>
            <tbody>
                <tr><td>Stāvoklis</td>${selected.map((p) => `<td>${p.is_new ? "Jauns" : `Lietots (${p.grade})`}</td>`).join("")}</tr>
                <tr><td>Cena</td>${selected.map((p) => `<td><strong class="price-tag">${p.price} &euro;</strong></td>`).join("")}</tr>
                <tr><td>Specifikācija</td>${selected.map((p) => `<td>${p.specs}</td>`).join("")}</tr>
                <tr><td>Garantija</td>${selected.map((p) => `<td>${p.warranty}</td>`).join("")}</tr>
            </tbody>
        </table>`;
    $("#compare-modal").classList.remove("hidden");
}

$("#compare-close").addEventListener("click", () => $("#compare-modal").classList.add("hidden"));
$("#pc-search").addEventListener("input", loadPCs);
$("#pc-type-filter").addEventListener("change", loadPCs);
$("#pc-cond-filter").addEventListener("change", loadPCs);
$("#pc-category").addEventListener("change", loadPCs);
$("#pc-sort").addEventListener("change", loadPCs);

function openReserve(id, name, price, customTitle = "", promoCode = "") {
    $("#reserve-pc-id").value = id || "";
    $("#reserve-custom-title").value = customTitle;
    $("#reserve-base-price").value = price;
    $("#ord-promo").value = promoCode;
    if (currentUser) {
        $("#ord-name").value = currentUser.name;
        $("#ord-contact").value = `${currentUser.phone} (${currentUser.email})`;
    }
    $("#reserve-pc-title").textContent = `Pasūtīt: ${customTitle || name} (${price} €)`;
    $("#reserve-modal").classList.remove("hidden");
}

$("#reserve-cancel").addEventListener("click", () => $("#reserve-modal").classList.add("hidden"));

$("#reserve-submit").addEventListener("click", async () => {
    const res = await fetch("/api/orders", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
            pc_id: $("#reserve-pc-id").value || null,
            custom_title: $("#reserve-custom-title").value,
            base_price: $("#reserve-base-price").value,
            delivery_method: $("#ord-delivery").value,
            payment_method: $("#ord-payment").value,
            customer_name: $("#ord-name").value,
            contact: $("#ord-contact").value,
            promo_code: $("#ord-promo").value,
            note: $("#ord-note").value
        })
    });
    const data = await res.json();
    if (data.ok) {
        $("#reserve-modal").classList.add("hidden");
        $("#ord-note").value = "";
        showToast(`Pasūtījums #DB-ORD-${data.order_id} reģistrēts! Atveram rēķinu...`, "success");
        if (data.order_id) window.open(`/order/${data.order_id}`, "_blank");
        loadPCs();
        loadStats();
        if (currentUser) refreshCustomerProfile();
    } else {
        showToast(data.error || "Kļūda saglabājot pasūtījumu", "error");
    }
});

// -------------------- KOMANDU PALETE, AI, KONFIGURATORS, REMONTS --------------------

function openCmdPalette() {
    $("#cmd-modal").classList.remove("hidden");
    $("#cmd-input").value = "";
    renderCmdResults("");
    $("#cmd-input").focus();
}
function closeCmdPalette() { $("#cmd-modal").classList.add("hidden"); }
$("#cmd-open-btn").addEventListener("click", openCmdPalette);
$("#cmd-close").addEventListener("click", closeCmdPalette);

document.addEventListener("keydown", (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") { e.preventDefault(); openCmdPalette(); }
    else if (e.key === "Escape") {
        closeCmdPalette();
        $("#reserve-modal").classList.add("hidden");
        $("#compare-modal").classList.add("hidden");
        $("#auth-modal").classList.add("hidden");
        $("#cart-modal").classList.add("hidden");
        $("#product-detail-modal").classList.add("hidden");
    }
});

$("#cmd-input").addEventListener("input", (e) => renderCmdResults(e.target.value));

function renderCmdResults(query) {
    const q = query.trim().toLowerCase();
    const items = [
        { label: "Veikals: Jauni un lietoti datori un detaļas", tag: "Veikals", act: () => switchTab("store") },
        { label: "Pārdod / Maini savu veco tehniku (Trade-in)", tag: "Trade-in", act: () => switchTab("tradein") },
        { label: "Datu Seifs (.RAR / .ZIP augšupielāde)", tag: "Seifs", act: () => switchTab("vault") },
        { label: "PC Konfigurators", tag: "Rīks", act: () => switchTab("builder") },
        { label: "Mans klienta profils & rēķini", tag: "Konts", act: () => switchTab("account") }
    ];
    allPCsCache.forEach((pc) => items.push({ label: `${pc.name} (${pc.price} €)`, tag: pc.item_type, act: () => openProductDetail(pc.id) }));
    const filtered = items.filter((i) => !q || i.label.toLowerCase().includes(q)).slice(0, 8);
    $("#cmd-results").innerHTML = filtered.map((it, idx) => `<div class="cmd-item" data-idx="${idx}"><span>${it.label}</span><span class="badge">${it.tag}</span></div>`).join("");
    $$("#cmd-results .cmd-item").forEach((el) => el.addEventListener("click", () => { closeCmdPalette(); filtered[Number(el.dataset.idx)].act(); }));
}

$("#ai-fab").addEventListener("click", () => { $("#ai-panel").classList.toggle("hidden"); $("#ai-input").focus(); });
$("#ai-close").addEventListener("click", () => $("#ai-panel").classList.add("hidden"));
$("#ai-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const msg = $("#ai-input").value.trim();
    if (!msg) return;
    $("#ai-input").value = "";
    const box = $("#ai-messages");
    box.insertAdjacentHTML("beforeend", `<div class="ai-msg ai-user">${msg}</div>`);
    const res = await fetch("/api/ai/chat", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ message: msg }) });
    const data = await res.json();
    box.insertAdjacentHTML("beforeend", `<div class="ai-msg ai-bot" style="white-space:pre-line;">${data.reply}</div>`);
    if (typeof data !== "undefined" && data && (data.cards || data.actions)) { renderAiExtras(box, data); }
    box.scrollTop = box.scrollHeight;
});

async function loadStats() {
    const [statsRes, liveRes] = await Promise.all([fetch("/api/stats"), fetch("/api/workshop/live")]);
    const stats = await statsRes.json();
    const live = await liveRes.json();
    $("#stat-pcs").textContent = stats.available_pcs;
    $("#stat-repairs").textContent = `${stats.completed_repairs}+`;
    $("#stat-wait").textContent = `~${live.est_wait_hours} h`;
    $("#stat-rating").textContent = `${Number(stats.avg_rating).toFixed(1)} `;
    $("#live-bench-pill").innerHTML = `&#9679; ${live.status_text} &bull; Procesā: ${live.in_progress}, rindā: ${live.waiting}`;
}

$("#opt-budget").addEventListener("input", (e) => { $("#opt-budget-val").textContent = `${e.target.value} €`; });
$("#opt-run-btn").addEventListener("click", async () => {
    const btn = $("#opt-run-btn");
    const reasonEl = $("#opt-reason");
    const origText = btn.textContent;
    const promoVal = $("#cfg-promo").value.trim();
    const seq = ++cfgReqSeq;
    btn.disabled = true;
    btn.textContent = "Meklē...";
    reasonEl.classList.remove("opt-error");
    try {
        const res = await fetch("/api/configurator/optimize", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                budget: Number($("#opt-budget").value),
                goal: $("#opt-goal").value,
                promo_code: promoVal
            })
        });
        const data = await res.json().catch(() => ({}));
        if (!res.ok || data.error || !data.selection) {
            reasonEl.classList.add("opt-error");
            reasonEl.textContent = data.error || "Neizdevās optimizēt komplektāciju. Mēģini vēlreiz.";
            return;
        }
        if (seq !== cfgReqSeq) return;
        $("#cfg-cpu").value = data.selection.cpu;
        $("#cfg-gpu").value = data.selection.gpu;
        $("#cfg-ram").value = data.selection.ram;
        $("#cfg-storage").value = data.selection.storage;
        $("#cfg-psu").value = data.selection.psu_case;
        reasonEl.textContent = data.reason || "";
        applyCfgBuildData(data, {
            cpu: data.selection.cpu,
            gpu: data.selection.gpu,
            ram: data.selection.ram,
            storage: data.selection.storage,
            psu_case: data.selection.psu_case,
            promo_code: promoVal
        });
    } catch (_err) {
        reasonEl.classList.add("opt-error");
        reasonEl.textContent = "Savienojuma kļūda ar serveri. Pārbaudi internetu un mēģini vēlreiz.";
    } finally {
        btn.disabled = false;
        btn.textContent = origText;
    }
});

function renderXrayCase(score) {
    const glow = score >= 88 ? "#a855f7" : (score >= 78 ? "#10b981" : "#38bdf8");
    $("#cfg-xray-wrap").innerHTML = `<svg viewBox="0 0 380 120" width="100%" height="115"><rect x="10" y="10" width="360" height="100" rx="12" fill="#0b1324" stroke="${glow}" stroke-width="2"/><text x="190" y="64" text-anchor="middle" fill="#f8fafc" font-size="11" font-weight="700">AIRFLOW CHASSIS &bull; VEIKTSPĒJAS INDEKSS ${score}/100</text></svg>`;
}

$$(".res-btn[data-res]").forEach((btn) => btn.addEventListener("click", () => {
    $$(".res-btn[data-res]").forEach((b) => b.classList.remove("active"));
    btn.classList.add("active");
    selectedRes = btn.dataset.res;
    if (latestBuild) renderFpsBars(latestBuild.fps);
}));

function cfgEsc(v) {
    return String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

let cfgReqSeq = 0;
let cfgPromoTimer = null;

function renderFpsBars(fpsList) {
    if (!fpsList) return;
    const resLabel = selectedRes === "2160" ? "4K" : `${selectedRes}p`;
    $("#cfg-fps-bars").innerHTML = fpsList.map((f) => {
        const val = selectedRes === "2160" ? (f.fps_4k ?? Math.round(f.fps * 0.44)) : (selectedRes === "1440" ? f.fps_1440 : f.fps);
        const pct = Math.min(100, Math.round((val / 320) * 100));
        return `<div class="fps-bar-item"><div class="pc-top small"><span>${cfgEsc(f.game)} (${resLabel})</span><strong style="color:var(--accent-light);">~${val} FPS</strong></div><div class="fps-bar-track"><div class="fps-bar-fill" style="width:${pct}%;"></div></div></div>`;
    }).join("");
}

function renderPsuGauge(watts, psuWatts) {
    const pct = Math.min(100, Math.round((watts / psuWatts) * 100));
    const color = pct > 80 ? "#ef4444" : (pct > 65 ? "#f59e0b" : "#10b981");
    $("#cfg-psu-gauge").innerHTML = `<div><div class="muted small">PSU Slodze (${pct}%)</div><strong style="color:${color};">~${watts}W / ${psuWatts}W</strong></div>`;
}

function applyCfgQueryParams() {
    const params = new URLSearchParams(window.location.search);
    const map = [["cpu", "#cfg-cpu"], ["gpu", "#cfg-gpu"], ["ram", "#cfg-ram"], ["storage", "#cfg-storage"], ["psu", "#cfg-psu"]];
    let hasBuildParam = false;
    map.forEach(([k, sel]) => {
        const val = params.get(k);
        const el = $(sel);
        if (val && el && Array.from(el.options).some((o) => o.value === val)) {
            el.value = val;
            hasBuildParam = true;
        }
    });
    const promo = params.get("promo");
    if (promo && $("#cfg-promo")) {
        $("#cfg-promo").value = promo;
    }
    if (hasBuildParam && typeof switchTab === "function") {
        switchTab("builder");
    }
}

function copyCfgText(text, btn, okLabel) {
    const done = () => {
        if (!btn) return;
        const orig = btn.dataset.origLabel || btn.textContent;
        btn.dataset.origLabel = orig;
        btn.textContent = okLabel;
        setTimeout(() => { btn.textContent = orig; }, 1800);
    };
    if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text).then(done).catch(() => window.prompt("Kopē tekstu:", text));
    } else {
        window.prompt("Kopē tekstu:", text);
    }
}

function renderCfgExtras(data) {
    const balEl = $("#cfg-balance");
    if (balEl && data.balance) {
        const cls = data.balance.balanced ? "cfg-info-box cfg-ok" : "cfg-info-box cfg-warn-box";
        balEl.innerHTML = `<div class="${cls}"><strong>CPU/GPU līdzsvars:</strong> ${cfgEsc(data.balance.label)}</div>`;
    }

    const warnEl = $("#cfg-warnings");
    if (warnEl) {
        const warns = Array.isArray(data.warnings) ? data.warnings : [];
        warnEl.innerHTML = warns.map((w) => `<div class="cfg-info-box cfg-warn-box">&#9888; ${cfgEsc(w)}</div>`).join("");
    }

    const hintEl = $("#cfg-upgrade-hint");
    if (hintEl) {
        const h = data.upgrade_hint;
        if (h) {
            const totalExtra = h.total_extra_price ?? h.extra_price;
            const psuTxt = h.needs_psu && h.recommended_psu_watts
                ? ` + ${h.recommended_psu_watts}W PSU (+${h.psu_extra_price ?? 0} &euro;)`
                : "";
            hintEl.innerHTML = `<div class="cfg-info-box cfg-upgrade-box"><span><strong>Izdevīgākais uzlabojums:</strong> ${cfgEsc(h.slot_label)} &rarr; ${cfgEsc(h.part_name)}${psuTxt} (<strong>+${totalExtra} &euro;</strong>, +${h.score_gain} pkt.)</span><button type="button" id="cfg-apply-upgrade" class="btn-outline-sm">Piemērot</button></div>`;
            const applyBtn = $("#cfg-apply-upgrade");
            if (applyBtn) {
                applyBtn.addEventListener("click", () => {
                    const target = $(`#cfg-${h.slot}`);
                    if (target) target.value = h.part_id;
                    const psuEl = $("#cfg-psu");
                    if (h.needs_psu && h.recommended_psu_id && psuEl && Array.from(psuEl.options).some((o) => o.value === h.recommended_psu_id)) {
                        psuEl.value = h.recommended_psu_id;
                    }
                    evaluateConfigurator();
                });
            }
        } else {
            hintEl.innerHTML = `<div class="cfg-info-box cfg-ok">Šī jau ir jaudīgākā CPU/GPU/RAM kombinācija katalogā.</div>`;
        }
    }

    const promoEl = $("#cfg-promo-status");
    if (promoEl) {
        if (!data.promo_entered) {
            promoEl.textContent = "";
        } else if (data.promo_valid && data.discount > 0) {
            promoEl.innerHTML = `<span style="color:var(--success);font-weight:700;">Atlaide piemērota: -${Number(data.discount).toFixed(0)} &euro;</span>`;
        } else {
            promoEl.innerHTML = `<span style="color:#f59e0b;font-weight:600;">Atlaižu kods nav derīgs.</span>`;
        }
    }

    const brEl = $("#cfg-breakdown");
    if (brEl && Array.isArray(data.breakdown)) {
        const rows = data.breakdown.map((r) => `<tr><td>${cfgEsc(r.label)}</td><td>${cfgEsc(r.name)}</td><td style="text-align:right;white-space:nowrap;">${r.price} &euro;</td></tr>`).join("");
        const discRow = data.discount > 0 ? `<tr class="cfg-disc-row"><td colspan="2">Atlaižu kods</td><td style="text-align:right;white-space:nowrap;">-${Number(data.discount).toFixed(0)} &euro;</td></tr>` : "";
        brEl.innerHTML = `<details class="cfg-breakdown-wrap"><summary>Tāmes sadalījums pa detaļām</summary><table class="cfg-breakdown-table"><tbody>${rows}${discRow}</tbody></table></details>`;
    }
}

async function initConfigurator() {
    const res = await fetch("/api/configurator/parts");
    if (!res.ok) return;
    const parts = await res.json();
    const fill = (sel, items) => { $(sel).innerHTML = items.map((i) => `<option value="${cfgEsc(i.id)}">${cfgEsc(i.name)} (+${i.price} &euro;)</option>`).join(""); };
    fill("#cfg-cpu", parts.cpu);
    fill("#cfg-gpu", parts.gpu);
    fill("#cfg-ram", parts.ram);
    fill("#cfg-storage", parts.storage);
    fill("#cfg-psu", parts.psu_case);
    applyCfgQueryParams();

    ["#cfg-cpu", "#cfg-gpu", "#cfg-ram", "#cfg-storage", "#cfg-psu"].forEach((s) => {
        $(s).addEventListener("change", evaluateConfigurator);
    });
    const promoInput = $("#cfg-promo");
    if (promoInput) {
        promoInput.addEventListener("input", () => {
            clearTimeout(cfgPromoTimer);
            cfgPromoTimer = setTimeout(evaluateConfigurator, 300);
        });
        promoInput.addEventListener("change", evaluateConfigurator);
    }

    const copyBtn = $("#cfg-copy-btn");
    if (copyBtn) {
        copyBtn.addEventListener("click", () => {
            if (!latestBuild) return;
            const txt = `Datoru Bunkurs komplektācija:
${latestBuild.summary}
Indekss: ${latestBuild.score}/100 (${latestBuild.tier})
Jauda: ~${latestBuild.watts}W / ${latestBuild.psu_watts}W
Cena: ${Number(latestBuild.final_price).toFixed(0)} €`;
            copyCfgText(txt, copyBtn, "Nokopēts!");
        });
    }

    const shareBtn = $("#cfg-share-btn");
    if (shareBtn) {
        shareBtn.addEventListener("click", () => {
            if (!latestBuild || !latestBuild.selection) return;
            const u = new URL(window.location.href);
            u.searchParams.set("cpu", latestBuild.selection.cpu);
            u.searchParams.set("gpu", latestBuild.selection.gpu);
            u.searchParams.set("ram", latestBuild.selection.ram);
            u.searchParams.set("storage", latestBuild.selection.storage);
            u.searchParams.set("psu", latestBuild.selection.psu_case);
            if (latestBuild.selection.promo_code) u.searchParams.set("promo", latestBuild.selection.promo_code);
            else u.searchParams.delete("promo");
            copyCfgText(u.toString(), shareBtn, "Saite nokopēta!");
        });
    }

    evaluateConfigurator();
}

function applyCfgBuildData(data, payload) {
    latestBuild = { ...data, selection: payload };
    $("#cfg-tier").textContent = data.tier;
    $("#cfg-score-label").textContent = `${data.score} / 100`;
    $("#cfg-score-bar").style.width = `${data.score}%`;
    $("#cfg-summary").textContent = data.summary;
    $("#cfg-final-price").textContent = `${Number(data.final_price).toFixed(0)} €`;
    const oldPriceEl = $("#cfg-old-price");
    if (oldPriceEl) {
        if (data.discount > 0 && data.subtotal > data.final_price) {
            oldPriceEl.textContent = `${Number(data.subtotal).toFixed(0)} €`;
            oldPriceEl.classList.remove("hidden");
        } else {
            oldPriceEl.textContent = "";
            oldPriceEl.classList.add("hidden");
        }
    }
    renderPsuGauge(data.watts, data.psu_watts);
    renderFpsBars(data.fps);
    renderCfgExtras(data);
    renderXrayCase(data.score);
}

async function evaluateConfigurator() {
    const seq = ++cfgReqSeq;
    const payload = {
        cpu: $("#cfg-cpu").value,
        gpu: $("#cfg-gpu").value,
        ram: $("#cfg-ram").value,
        storage: $("#cfg-storage").value,
        psu_case: $("#cfg-psu").value,
        promo_code: $("#cfg-promo").value.trim()
    };
    try {
        const res = await fetch("/api/configurator/evaluate", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload)
        });
        if (!res.ok) return;
        const data = await res.json();
        if (seq !== cfgReqSeq || data.error) return;
        applyCfgBuildData(data, payload);
    } catch (_err) {
        // Klusa kļūdas apstrāde īslaicīgam savienojuma pārrāvumam
    }
}

$("#cfg-order-btn").addEventListener("click", () => {
    if (latestBuild) openReserve(null, "", latestBuild.subtotal, `Individuāls PC: ${latestBuild.summary}`, $("#cfg-promo").value);
});

$("#diag-analyze-btn").addEventListener("click", async () => {
    const text = $("#diag-input").value.trim();
    if (!text) return;
    const res = await fetch("/api/diagnostics/analyze", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ text }) });
    const d = await res.json();
    if (!d.error) $("#diag-output").innerHTML = `<div class="diag-card"><strong>${d.diagnosis}</strong><div class="small">${d.steps.join("  ")}</div></div>`;
});

async function loadServices() {
    const res = await fetch("/api/services");
    const services = await res.json();
    $("#services-list").innerHTML = services.map((s) => `<div class="service-row"><div><strong>${s.name}</strong><div class="muted small">${s.mode}</div></div><span class="price-tag">${s.price} &euro;</span></div>`).join("");
}

$("#repair-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const res = await fetch("/api/repairs", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
            customer_name: $("#rep-name").value,
            contact: $("#rep-contact").value,
            device: $("#rep-device").value,
            service_type: $("#rep-type").value,
            preferred_time: $("#rep-time").value,
            problem: $("#rep-problem").value
        })
    });
    const data = await res.json();
    if (data.ok) {
        $("#repair-result").innerHTML = `<div class="track-card">Pieteikums pieņemts! Kods: <strong>${data.code}</strong> &bull; <a href="/receipt/${data.code}" target="_blank">Atvērt QR kvīti</a></div>`;
        e.target.reset();
        loadStats();
    }
});

$("#track-btn").addEventListener("click", async () => {
    const code = $("#track-code").value.trim();
    if (!code) return;
    const res = await fetch(`/api/repairs/track/${encodeURIComponent(code)}`);
    const data = await res.json();
    $("#track-result").innerHTML = data.error ? `<span class="sold-label">${data.error}</span>` : `<div class="track-card"><strong>${data.code} — ${data.device}</strong><div>Statuss: <span class="badge">${data.status}</span> (${data.price} €)</div></div>`;
});

async function loadReviews() {
    const res = await fetch("/api/reviews");
    const reviews = await res.json();
    $("#reviews-grid").innerHTML = reviews.map((r) => `<article class="card review-card"><div class="pc-top"><strong>${escapeHtml(r.author)}</strong><span class="stars">${("".repeat(Math.max(1, Math.min(5, Number(r.rating) || 5))) + "".repeat(5 - Math.max(1, Math.min(5, Number(r.rating) || 5))))}</span></div><div class="badge" style="margin:0.35rem 0;">${r.service_used}</div><p class="small">${escapeHtml(r.comment)}</p></article>`).join("");
}

$("#review-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const res = await fetch("/api/reviews", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ author: $("#rev-author").value, service_used: $("#rev-service").value, rating: $("#rev-rating").value, comment: $("#rev-comment").value })
    });
    if (res.ok) { e.target.reset(); loadReviews(); showToast("Atsauksme pievienota!", "success"); }
});

applySavedTheme();
saveCart();
refreshCustomerProfile();
loadStats();
loadPCs();
initConfigurator();
loadServices();
loadVaultServices();
loadReviews();
function renderAiExtras(container, data) {
  if (!container || !data) return;
  if (Array.isArray(data.cards) && data.cards.length) {
    const grid = document.createElement("div");
    grid.className = "ai-cards-grid";
    grid.innerHTML = data.cards.map(c => `
      <div class="ai-pc-card" style="border:1px solid rgba(255,255,255,0.12);border-radius:8px;padding:10px;margin-top:8px;">
        <strong>${escapeHtml(c.name || "")}</strong>
        <div style="font-size:0.85em;opacity:0.85;">${escapeHtml(c.specs || "")}</div>
        <div style="display:flex;justify-content:space-between;align-items:center;margin-top:6px;">
          <span>${escapeHtml(c.price ?? "")} €</span>
          ${c.id ? `<button type="button" class="btn-sm" onclick="if(typeof openPCModal==='function')openPCModal(${Number(c.id)})">Apskatīt</button>` : ""}
        </div>
      </div>
    `).join("");
    container.appendChild(grid);
  }
  if (Array.isArray(data.actions) && data.actions.length) {
    const row = document.createElement("div");
    row.className = "ai-actions-row";
    row.style.cssText = "display:flex;flex-wrap:wrap;gap:6px;margin-top:8px;";
    data.actions.forEach(a => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "btn-outline ai-action-btn";
      btn.textContent = a.label || "Darbība";
      btn.addEventListener("click", () => {
        if (a.type === "copy" && a.value) {
          navigator.clipboard?.writeText(a.value);
          btn.textContent = " Nokopēts: " + a.value;
        } else if (a.type === "scroll" && a.value) {
          document.querySelector(a.value)?.scrollIntoView({ behavior: "smooth" });
        }
      });
      row.appendChild(btn);
    });
    container.appendChild(row);
  }
}


// === BUNKURS_CLIENT_UPGRADE ===
async function exportBunkursBackup() {
  try {
    const res = await fetch("/api/admin/export");
    if (!res.ok) {
      alert("Neizdevās eksportēt datubāzi (pārbaudi admin sesiju).");
      return;
    }
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `datoru_bunkurs_backup_${new Date().toISOString().slice(0, 10)}.json`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  } catch (e) {
    alert("Eksporta kļūda: " + e.message);
  }
}

async function importBunkursBackup(file) {
  if (!file) return;
  try {
    const text = await file.text();
    const parsed = JSON.parse(text);
    const res = await fetch("/api/admin/import", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(parsed),
    });
    const data = await res.json();
    if (!res.ok) {
      alert(data.error || "Importa kļūda.");
      return;
    }
    alert("Dati veiksmīgi atjaunoti! Lapa tiks pārlādēta.");
    window.location.reload();
  } catch (e) {
    alert("Nederīgs JSON fails: " + e.message);
  }
}

function injectAdminBackupControls() {
  if (document.getElementById("bunkurs-backup-bar")) return;
  const adminHost =
    document.querySelector("#admin-panel, #admin-section, .admin-panel, .admin-dashboard, [data-admin-panel]") ||
    Array.from(document.querySelectorAll("section, div")).find(el =>
      el.id && /admin/i.test(el.id) && el.querySelector("button, form, table")
    );
  if (!adminHost) return;

  const bar = document.createElement("div");
  bar.id = "bunkurs-backup-bar";
  bar.style.cssText = "display:flex;flex-wrap:wrap;gap:10px;align-items:center;padding:12px 14px;margin:12px 0;border-radius:10px;background:rgba(56,189,248,0.08);border:1px solid rgba(56,189,248,0.28);";
  bar.innerHTML = `
    <span style="font-weight:600;font-size:0.9rem;">Datubāzes rezerves kopija:</span>
    <button type="button" id="btn-export-db" class="btn-outline" style="cursor:pointer;">⬇ Eksportēt DB (.json)</button>
    <label class="btn-outline" style="cursor:pointer;display:inline-flex;align-items:center;gap:6px;">
      ⬆ Importēt DB (.json)
      <input type="file" id="inp-import-db" accept=".json,application/json" style="display:none;">
    </label>
    <a href="/track" target="_blank" class="btn-outline" style="text-decoration:none;">QR izsekošanas lapa</a>
  `;
  adminHost.prepend(bar);
  document.getElementById("btn-export-db")?.addEventListener("click", exportBunkursBackup);
  document.getElementById("inp-import-db")?.addEventListener("change", (ev) => {
    importBunkursBackup(ev.target.files?.[0]);
    ev.target.value = "";
  });
}

function handlePcDeepLink() {
  const pcId = new URLSearchParams(window.location.search).get("pc");
  if (!pcId) return;
  let tries = 0;
  const timer = setInterval(() => {
    tries += 1;
    if (typeof openPCModal === "function" && Array.isArray(window.allPCsCache) && window.allPCsCache.length) {
      clearInterval(timer);
      openPCModal(Number(pcId));
    } else if (tries > 25) {
      clearInterval(timer);
    }
  }, 200);
}

document.addEventListener("DOMContentLoaded", () => {
  injectAdminBackupControls();
  handlePcDeepLink();
  const obs = new MutationObserver(() => injectAdminBackupControls());
  obs.observe(document.body, { childList: true, subtree: true });
});


// === BUNKURS_LAYOUT_ORGANIZER ===
function organizeMisplaced3dBlocks() {
    const tabVault = document.getElementById("tab-vault");
    const tabRepair = document.getElementById("tab-repair");
    document.querySelectorAll("section, div").forEach((el) => {
        if (el.classList.contains("tab-section") || el.closest(".tab-section")) return;
        const heading = el.querySelector("h2, h3");
        if (!heading) return;
        const txt = heading.textContent || "";
        if (txt.includes("3D Kriptogrāfiskais Datu Seifs") && tabVault && !tabVault.contains(el)) {
            el.classList.add("bunkurs-3d-card");
            tabVault.prepend(el);
        } else if (txt.includes("Interaktīvais 3D diagnostikas stends") && tabRepair && !tabRepair.contains(el)) {
            el.classList.add("bunkurs-3d-card");
            tabRepair.prepend(el);
        }
    });
}
document.addEventListener("DOMContentLoaded", () => {
    setTimeout(organizeMisplaced3dBlocks, 120);
    setTimeout(organizeMisplaced3dBlocks, 600);
});
