# Autors: Guntis Šenvalds
import json
import os
import random
import uuid
from datetime import datetime
from functools import wraps
from flask import Flask, Response, jsonify, render_template, request, send_from_directory, session
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename
from ai_assistant import ask_bunkurs_ai
from database import get_db, get_stats, init_db
from qr_svg import generate_qr_svg
from services import (
    PC_PARTS,
    VAULT_SERVICES,
    analyze_diagnostic_text,
    apply_promo,
    evaluate_custom_build,
    generate_pc_benchmark,
    generate_repairs_csv,
    inspect_uploaded_archive,
    optimize_pc_build,
)

try:
    from PIL import Image
    HAS_PILLOW = True
except ImportError:
    HAS_PILLOW = False

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "datoru-bunkurs-vault-2026")
app.config["MAX_CONTENT_LENGTH"] = 25 * 1024 * 1024
init_db()

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
UPLOAD_DIR = os.path.join(BASE_DIR, "uploads")
PRODUCT_IMG_DIR = os.path.join(BASE_DIR, "static", "product_images")
os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(PRODUCT_IMG_DIR, exist_ok=True)

ALLOWED_EXTENSIONS = {".rar", ".zip", ".7z", ".pdf", ".docx", ".xlsx", ".txt"}
ALLOWED_IMAGES = {".jpg", ".jpeg", ".png", ".webp"}

DEFAULT_SERVICES = [
    {"name": "Datora diagnostika un defektācija", "mode": "Klātienē", "price": 15, "minutes": 30},
    {"name": "Putekļu tīrīšana un termopastas maiņa", "mode": "Klātienē", "price": 30, "minutes": 60},
    {"name": "Windows 10/11 uzstādīšana un draiveri", "mode": "Klātienē", "price": 35, "minutes": 90},
    {"name": "Attālinātā sistēmas paātrināšana un tīrīšana", "mode": "Attālināti", "price": 20, "minutes": 40},
    {"name": "Vīrusu un reklāmprogrammu izņemšana", "mode": "Attālināti", "price": 25, "minutes": 45},
    {"name": "Datu atgūšana no bojāta SSD vai HDD", "mode": "Klātienē", "price": 50, "minutes": 120},
    {"name": "Operatīvās atmiņas (RAM) vai SSD uzstādīšana", "mode": "Klātienē", "price": 20, "minutes": 30}
]

DIAGNOSTIC_PS1 = """# Datoru Bunkurs — Automātiskās aparatūras diagnostikas skripts
$outFile = "$env:USERPROFILE\\Desktop\\bunkurs_diagnostika.txt"
$cs = Get-CimInstance Win32_ComputerSystem
$cpu = (Get-CimInstance Win32_Processor | Select-Object -First 1).Name
$gpu = (Get-CimInstance Win32_VideoController | Select-Object -First 1).Name
$os = (Get-CimInstance Win32_OperatingSystem).Caption
$ramGB = [math]::Round($cs.TotalPhysicalMemory / 1GB, 1)
$disks = Get-PhysicalDisk | ForEach-Object { "$($_.FriendlyName) [$($_.MediaType)] - Health: $($_.HealthStatus)" }
$bsod = Get-WinEvent -FilterHashtable @{LogName='System'; Id=1001} -MaxEvents 3 -ErrorAction SilentlyContinue | ForEach-Object { $_.Message.Split("`n")[0] }

$report = @(
    "=== DATORU BUNKURS DIAGNOSTIKA ===",
    "Modelis: $($cs.Manufacturer) $($cs.Model)",
    "OS: $os",
    "CPU: $cpu",
    "GPU: $gpu",
    "RAM: $ramGB GB",
    "Diski: $($disks -join '; ')",
    "Pēdējie BSOD ieraksti: $(if ($bsod) { $bsod -join ' | ' } else { 'Nav kritisku kļūdu' })"
)
$report | Out-File -FilePath $outFile -Encoding UTF8
Write-Host "Atskaite saglabāta uz darbvirsmas: $outFile" -ForegroundColor Cyan
"""


def admin_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not (session.get("admin_unlocked") or session.get("vault_unlocked")):
            return jsonify({"error": "Nepieciešama administratora autorizācija"}), 401
        return fn(*args, **kwargs)
    return wrapper


def customer_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("user_id"):
            return jsonify({"error": "Lūdzu vispirms ielogojies vai piereģistrējies!"}), 401
        return fn(*args, **kwargs)
    return wrapper


def _save_product_image(file_storage):
    if not file_storage or not file_storage.filename:
        return ""
    safe = secure_filename(file_storage.filename)
    ext = os.path.splitext(safe)[1].lower()
    if ext not in ALLOWED_IMAGES:
        return None
    if HAS_PILLOW:
        try:
            img = Image.open(file_storage.stream)
            if img.mode in ("RGBA", "P"):
                img = img.convert("RGB")
            if img.width > 1280:
                ratio = 1280 / float(img.width)
                img = img.resize((1280, int(img.height * ratio)), Image.Resampling.LANCZOS)
            stored = f"{uuid.uuid4().hex[:12]}.webp"
            img.save(os.path.join(PRODUCT_IMG_DIR, stored), format="WEBP", quality=84)
            return stored
        except Exception:
            file_storage.stream.seek(0)

    stored = f"{uuid.uuid4().hex[:12]}{ext}"
    file_storage.save(os.path.join(PRODUCT_IMG_DIR, stored))
    return stored


def _save_product_gallery(files_list):
    saved = []
    for f in files_list[:5]:
        if not f or not f.filename:
            continue
        res = _save_product_image(f)
        if res is None:
            return None
        if res:
            saved.append(res)
    return saved


def _enrich_pc_dict(row):
    d = dict(row)
    try:
        gallery = json.loads(d.get("gallery_json") or "[]")
    except Exception:
        gallery = []
    if d.get("image_filename") and d["image_filename"] not in gallery:
        gallery.insert(0, d["image_filename"])
    d["gallery"] = gallery
    if gallery and not d.get("image_filename"):
        d["image_filename"] = gallery[0]
    return d


# -------------------- PUBLISKĀS UN SLEPENĀS LAPAS --------------------

@app.route("/")
def index():
    return render_template("index.html")


@app.route("/bunkurs-admin")
def secret_admin_page():
    return render_template("admin.html")


@app.route("/receipt/<code>", methods=["GET"])
def repair_receipt(code):
    clean_code = code.strip().upper()
    conn = get_db()
    row = conn.execute("SELECT * FROM repairs WHERE code = ?", (clean_code,)).fetchone()
    conn.close()
    if not row:
        return f"<h2>Remonta akts '{clean_code}' netika atrasts.</h2>", 404
    qr = generate_qr_svg(request.url, pixel_size=88)
    return render_template("receipt.html", r=dict(row), qr_svg=qr)


@app.route("/order/<int:order_id>", methods=["GET"])
def order_receipt(order_id):
    conn = get_db()
    row = conn.execute("""
        SELECT o.*, COALESCE(NULLIF(o.custom_title, ''), p.name, 'Pasūtījums') AS pc_name
        FROM orders o
        LEFT JOIN pcs p ON o.pc_id = p.id
        WHERE o.id = ?
    """, (order_id,)).fetchone()
    conn.close()
    if not row:
        return "<h2>Pasūtījums netika atrasts.</h2>", 404
    o = dict(row)
    try:
        items = json.loads(o.get("items_json") or "[]")
    except Exception:
        items = []
    qr = generate_qr_svg(request.url, pixel_size=84)
    return render_template("order_receipt.html", o=o, items=items, qr_svg=qr)


@app.route("/certificate/<int:pc_id>", methods=["GET"])
def pc_certificate(pc_id):
    conn = get_db()
    row = conn.execute("SELECT * FROM pcs WHERE id = ?", (pc_id,)).fetchone()
    conn.close()
    if not row:
        return "<h2>Dators netika atrasts.</h2>", 404
    pc_dict = dict(row)
    qr = generate_qr_svg(request.url, pixel_size=84)
    return render_template("certificate.html", pc=pc_dict, bench=generate_pc_benchmark(pc_dict), qr_svg=qr)


# -------------------- KLIENTU REĢISTRĀCIJA & PROFILS --------------------

@app.route("/api/auth/register", methods=["POST"])
def auth_register():
    data = request.get_json(force=True)
    name = data.get("name", "").strip()
    email = data.get("email", "").strip().lower()
    phone = data.get("phone", "").strip()
    password = data.get("password", "").strip()

    if not name or not email or not phone or len(password) < 4:
        return jsonify({"error": "Aizpildi vārdu, e-pastu, telefonu un paroli (vismaz 4 simboli)."}), 400

    conn = get_db()
    if conn.execute("SELECT 1 FROM users WHERE email = ?", (email,)).fetchone():
        conn.close()
        return jsonify({"error": "Šāds e-pasts jau ir reģistrēts. Lūdzu ielogojies!"}), 409

    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    cur = conn.execute(
        "INSERT INTO users (name, email, phone, password_hash, role, created_at) VALUES (?, ?, ?, ?, 'customer', ?)",
        (name, email, phone, generate_password_hash(password), now)
    )
    user_id = cur.lastrowid
    conn.commit()
    conn.close()

    session["user_id"] = user_id
    return jsonify({"ok": True, "user": {"id": user_id, "name": name, "email": email, "phone": phone, "role": "customer"}})


@app.route("/api/auth/login", methods=["POST"])
def auth_login():
    data = request.get_json(force=True)
    email = data.get("email", "").strip().lower()
    password = data.get("password", "").strip()

    conn = get_db()
    user = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
    conn.close()
    if not user or not check_password_hash(user["password_hash"], password):
        return jsonify({"error": "Nepareizs e-pasts vai parole."}), 401

    session["user_id"] = user["id"]
    if user["role"] == "admin":
        session["admin_unlocked"] = True
        session["vault_unlocked"] = True

    return jsonify({
        "ok": True,
        "user": {
            "id": user["id"],
            "name": user["name"],
            "email": user["email"],
            "phone": user["phone"],
            "role": user["role"]
        }
    })


@app.route("/api/auth/logout", methods=["POST"])
def auth_logout():
    session.pop("user_id", None)
    return jsonify({"ok": True})


@app.route("/api/auth/me", methods=["GET"])
def auth_me():
    uid = session.get("user_id")
    if not uid:
        return jsonify({"authenticated": False})

    conn = get_db()
    user = conn.execute("SELECT id, name, email, phone, role, created_at FROM users WHERE id = ?", (uid,)).fetchone()
    if not user:
        conn.close()
        session.pop("user_id", None)
        return jsonify({"authenticated": False})

    orders = [dict(r) for r in conn.execute("""
        SELECT o.*, COALESCE(NULLIF(o.custom_title, ''), p.name, 'Pasūtījums') AS item_name,
               COALESCE(p.item_type, 'Dators') AS item_type,
               COALESCE(p.is_new, 1) AS is_new
        FROM orders o
        LEFT JOIN pcs p ON o.pc_id = p.id
        WHERE o.user_id = ?
        ORDER BY o.id DESC
    """, (uid,)).fetchall()]

    repairs = [dict(r) for r in conn.execute(
        "SELECT * FROM repairs WHERE user_id = ? ORDER BY id DESC", (uid,)
    ).fetchall()]

    vault_reqs = [dict(r) for r in conn.execute(
        "SELECT * FROM vault_requests WHERE user_id = ? ORDER BY id DESC", (uid,)
    ).fetchall()]

    trade_ins = [dict(r) for r in conn.execute(
        "SELECT * FROM trade_ins WHERE user_id = ? ORDER BY id DESC", (uid,)
    ).fetchall()]
    conn.close()

    return jsonify({
        "authenticated": True,
        "user": dict(user),
        "orders": orders,
        "repairs": repairs,
        "vault_requests": vault_reqs,
        "trade_ins": trade_ins
    })


# -------------------- TRADE-IN (PĀRDOD VAI MAINI SAVU TEHNIKU) --------------------

@app.route("/api/trade-ins", methods=["POST"])
def create_trade_in():
    if request.content_type and "multipart/form-data" in request.content_type:
        customer_name = request.form.get("customer_name", "").strip()
        contact = request.form.get("contact", "").strip()
        item_title = request.form.get("item_title", "").strip()
        specs = request.form.get("specs", "").strip()
        condition_note = request.form.get("condition_note", "").strip()
        desired_price = float(request.form.get("desired_price", 0) or 0)
        photo = _save_product_image(request.files.get("photo"))
        if photo is None:
            return jsonify({"error": "Atļautie attēlu formāti: JPG, PNG, WEBP"}), 400
    else:
        data = request.get_json(force=True)
        customer_name = data.get("customer_name", "").strip()
        contact = data.get("contact", "").strip()
        item_title = data.get("item_title", "").strip()
        specs = data.get("specs", "").strip()
        condition_note = data.get("condition_note", "").strip()
        desired_price = float(data.get("desired_price", 0) or 0)
        photo = ""

    user_id = session.get("user_id")
    conn = get_db()
    if user_id and (not customer_name or not contact):
        u = conn.execute("SELECT name, email, phone FROM users WHERE id = ?", (user_id,)).fetchone()
        if u:
            customer_name = customer_name or u["name"]
            contact = contact or f"{u['phone']} ({u['email']})"

    if not customer_name or not contact or not item_title or not specs:
        conn.close()
        return jsonify({"error": "Aizpildi vārdu, kontaktus, preces nosaukumu un parametrus."}), 400

    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    conn.execute("""
        INSERT INTO trade_ins (user_id, customer_name, contact, item_title, specs, condition_note, desired_price, photo_filename, status, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'Jauns', ?)
    """, (user_id, customer_name, contact, item_title, specs, condition_note, desired_price, photo, now))
    conn.commit()
    conn.close()
    return jsonify({"ok": True})


# -------------------- SEIFS & DATU ATGŪŠANAS PAKALPOJUMI --------------------

@app.route("/api/vault/services", methods=["GET"])
def api_vault_services():
    return jsonify(VAULT_SERVICES)


@app.route("/api/vault/requests", methods=["POST"])
@customer_required
def create_vault_request():
    uid = session["user_id"]
    service_id = request.form.get("service_id", "").strip()
    notes = request.form.get("notes", "").strip()
    ownership = request.form.get("ownership_confirmed", "1")
    if str(ownership).lower() not in ("1", "true", "on"):
        return jsonify({"error": "Lūdzu apstiprini, ka esi faila vai ierīces likumīgais īpašnieks."}), 400

    srv = next((s for s in VAULT_SERVICES if s["id"] == service_id), VAULT_SERVICES[0])
    uploaded = request.files.get("archive_file")
    original_filename = ""
    stored_filename = ""
    file_size = 0
    file_sha256 = ""
    archive_info = "Bez pievienota faila (klātienes / attālināts pakalpojums)"

    if uploaded and uploaded.filename:
        safe_name = secure_filename(uploaded.filename)
        ext = os.path.splitext(safe_name)[1].lower()
        if ext not in ALLOWED_EXTENSIONS:
            return jsonify({"error": f"Neatbalstīts faila formāts ({ext}). Atļauti: .rar, .zip, .7z, .pdf, .docx, .txt"}), 400

        stored_filename = f"{uuid.uuid4().hex[:12]}_{safe_name}"
        full_path = os.path.join(UPLOAD_DIR, stored_filename)
        uploaded.save(full_path)

        meta = inspect_uploaded_archive(full_path, safe_name)
        original_filename = safe_name
        file_size = meta["file_size"]
        file_sha256 = meta["file_sha256"]
        archive_info = meta["archive_info"]

    conn = get_db()
    while True:
        ticket_code = f"VF-{random.randint(2001, 9999)}"
        if not conn.execute("SELECT 1 FROM vault_requests WHERE ticket_code = ?", (ticket_code,)).fetchone():
            break

    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    conn.execute("""
        INSERT INTO vault_requests (
            ticket_code, user_id, service_name, original_filename, stored_filename,
            ownership_confirmed, file_size, file_sha256, archive_info, notes, price, status, admin_reply, created_at
        ) VALUES (?, ?, ?, ?, ?, 1, ?, ?, ?, ?, ?, 'Saņemts', 'Fails un pieprasījums nodots Seifa speciālistam.', ?)
    """, (
        ticket_code, uid, srv["name"], original_filename, stored_filename,
        file_size, file_sha256, archive_info, notes, srv["price"], now
    ))
    conn.commit()
    conn.close()

    return jsonify({
        "ok": True,
        "ticket_code": ticket_code,
        "archive_info": archive_info,
        "file_sha256": file_sha256
    })


@app.route("/api/vault/download/<int:req_id>", methods=["GET"])
def download_vault_reply(req_id):
    uid = session.get("user_id")
    is_admin = bool(session.get("admin_unlocked") or session.get("vault_unlocked"))
    conn = get_db()
    row = conn.execute("SELECT user_id, reply_original_filename, reply_stored_filename FROM vault_requests WHERE id = ?", (req_id,)).fetchone()
    conn.close()
    if not row or not row["reply_stored_filename"]:
        return "<h2>Atbildes fails vēl nav pievienots.</h2>", 404
    if not is_admin and row["user_id"] != uid:
        return "<h2>Nav piekļuves tiesību.</h2>", 403
    return send_from_directory(UPLOAD_DIR, row["reply_stored_filename"], as_attachment=True, download_name=row["reply_original_filename"])


# -------------------- VEIKALS, GROZS, KONFIGURATORS, REMONTS, AI --------------------

@app.route("/api/stats", methods=["GET"])
def api_stats():
    return jsonify(get_stats())


@app.route("/api/workshop/live", methods=["GET"])
def api_workshop_live():
    conn = get_db()
    waiting = conn.execute("SELECT COUNT(*) FROM repairs WHERE status = 'Gaida'").fetchone()[0]
    in_progress = conn.execute("SELECT COUNT(*) FROM repairs WHERE status = 'Procesā'").fetchone()[0]
    conn.close()
    est_hours = round(0.5 + waiting * 1.2 + in_progress * 0.6, 1)
    return jsonify({
        "waiting": waiting,
        "in_progress": in_progress,
        "benches_active": 2,
        "est_wait_hours": est_hours,
        "status_text": "Brīva vieta diagnostikai šodien" if waiting <= 2 else "Paaugstināta darbnīcas noslodze"
    })


@app.route("/api/ai/chat", methods=["POST"])
def api_ai_chat():
    data = request.get_json(force=True)
    message = data.get("message", "")
    is_admin = bool(session.get("admin_unlocked") or session.get("vault_unlocked"))
    result = ask_bunkurs_ai(message, vault_unlocked=is_admin)
    return jsonify(result)


@app.route("/api/services", methods=["GET"])
def api_services():
    services_path = os.path.join(BASE_DIR, "data", "services.json")
    if os.path.exists(services_path):
        with open(services_path, "r", encoding="utf-8") as f:
            return jsonify(json.load(f))
    return jsonify(DEFAULT_SERVICES)


@app.route("/api/configurator/parts", methods=["GET"])
def api_configurator_parts():
    return jsonify(PC_PARTS)


@app.route("/api/configurator/evaluate", methods=["POST"])
def api_configurator_evaluate():
    data = request.get_json(force=True)
    return jsonify(evaluate_custom_build(data))


@app.route("/api/configurator/optimize", methods=["POST"])
def api_configurator_optimize():
    data = request.get_json(force=True)
    budget = float(data.get("budget", 750))
    goal = data.get("goal", "gaming")
    promo_code = data.get("promo_code", "")
    return jsonify(optimize_pc_build(budget, goal, promo_code))


@app.route("/api/diagnostics/analyze", methods=["POST"])
def api_diagnostics_analyze():
    data = request.get_json(force=True)
    text = data.get("text", "").strip()
    if not text:
        return jsonify({"error": "Iekopē BSOD kļūdas kodu vai systeminfo tekstu"}), 400
    return jsonify(analyze_diagnostic_text(text))


@app.route("/api/diagnostics/script.ps1", methods=["GET"])
def api_diagnostics_script():
    return Response(
        DIAGNOSTIC_PS1.encode("utf-8-sig"),
        mimetype="text/plain; charset=utf-8",
        headers={"Content-Disposition": "attachment; filename=bunkurs_scan.ps1"}
    )


@app.route("/api/pcs", methods=["GET"])
def list_pcs():
    q = request.args.get("q", "").strip()
    category = request.args.get("category", "").strip()
    item_type = request.args.get("item_type", "").strip()
    condition = request.args.get("condition", "").strip()
    max_price = request.args.get("max_price", "").strip()
    sort = request.args.get("sort", "default").strip()

    sql = "SELECT * FROM pcs WHERE 1=1"
    params = []
    if q:
        sql += " AND (name LIKE ? OR specs LIKE ? OR condition LIKE ?)"
        like = f"%{q}%"
        params.extend([like, like, like])
    if category:
        sql += " AND category = ?"
        params.append(category)
    if item_type:
        sql += " AND item_type = ?"
        params.append(item_type)
    if condition == "new":
        sql += " AND is_new = 1"
    elif condition == "used":
        sql += " AND is_new = 0"
    if max_price:
        try:
            mp = float(max_price)
            if mp > 0:
                sql += " AND price <= ?"
                params.append(mp)
        except ValueError:
            pass

    if sort == "price_asc":
        sql += " ORDER BY CASE WHEN status = 'available' THEN 0 ELSE 1 END, price ASC"
    elif sort == "price_desc":
        sql += " ORDER BY CASE WHEN status = 'available' THEN 0 ELSE 1 END, price DESC"
    else:
        sql += " ORDER BY CASE WHEN status = 'available' THEN 0 ELSE 1 END, id DESC"

    conn = get_db()
    rows = [_enrich_pc_dict(r) for r in conn.execute(sql, params).fetchall()]
    conn.close()
    return jsonify(rows)


@app.route("/api/orders", methods=["POST"])
def create_order():
    data = request.get_json(force=True)
    pc_id = data.get("pc_id")
    custom_title = data.get("custom_title", "").strip()
    cart_items = data.get("items") or []
    delivery_method = data.get("delivery_method", "Saņemšana klātienē").strip()
    payment_method = data.get("payment_method", "Apmaksa saņemot uz vietas").strip()
    customer_name = data.get("customer_name", "").strip()
    contact = data.get("contact", "").strip()
    note = data.get("note", "").strip()
    promo_code = data.get("promo_code", "").strip()
    user_id = session.get("user_id")

    conn = get_db()
    if user_id and (not customer_name or not contact):
        u = conn.execute("SELECT name, email, phone FROM users WHERE id = ?", (user_id,)).fetchone()
        if u:
            customer_name = customer_name or u["name"]
            contact = contact or f"{u['phone']} ({u['email']})"

    if not customer_name or not contact or (not pc_id and not custom_title and not cart_items):
        conn.close()
        return jsonify({"error": "Aizpildi vārdu, kontaktinformāciju un izvēlies preci."}), 400

    delivery_fee = 3.0 if ("Omniva" in delivery_method or "DPD" in delivery_method) else 0.0

    if cart_items:
        subtotal = 0.0
        resolved_items = []
        for it in cart_items:
            pid = int(it.get("id", 0))
            qty = max(1, int(it.get("qty", 1)))
            row = conn.execute("SELECT id, name, price, stock_qty, is_new, item_type FROM pcs WHERE id = ?", (pid,)).fetchone()
            if row:
                actual_qty = min(qty, max(1, int(row["stock_qty"])))
                subtotal += float(row["price"]) * actual_qty
                resolved_items.append({
                    "id": row["id"],
                    "name": row["name"],
                    "qty": actual_qty,
                    "price": float(row["price"]),
                    "is_new": row["is_new"],
                    "item_type": row["item_type"]
                })
                new_qty = max(0, int(row["stock_qty"]) - actual_qty)
                new_status = "sold" if new_qty == 0 else "available"
                conn.execute("UPDATE pcs SET stock_qty = ?, status = ? WHERE id = ?", (new_qty, new_status, row["id"]))

        promo = apply_promo(subtotal, promo_code)
        final_total = round(promo["final_price"] + delivery_fee, 2)
        summary_title = ", ".join(f"{x['name']} x{x['qty']}" for x in resolved_items) or "Groza pasūtījums"
        first_pc_id = resolved_items[0]["id"] if len(resolved_items) == 1 else None

        cur = conn.execute(
            """INSERT INTO orders (user_id, pc_id, custom_title, items_json, delivery_method, payment_method, promo_code, final_price, customer_name, contact, note, status, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'Jauns', ?)""",
            (user_id, first_pc_id, summary_title, json.dumps(resolved_items, ensure_ascii=False), delivery_method, payment_method, promo["code"], final_total, customer_name, contact, note, datetime.now().strftime("%Y-%m-%d %H:%M"))
        )
        order_id = cur.lastrowid
        conn.commit()
        conn.close()
        return jsonify({"ok": True, "order_id": order_id, "final_price": final_total, "discount_applied": promo["valid"]})

    base_price = float(data.get("base_price", 0))
    resolved_single = []
    if pc_id:
        pc_row = conn.execute("SELECT id, name, price, stock_qty, is_new, item_type FROM pcs WHERE id = ?", (pc_id,)).fetchone()
        if pc_row:
            base_price = float(pc_row["price"])
            resolved_single.append({
                "id": pc_row["id"],
                "name": pc_row["name"],
                "qty": 1,
                "price": base_price,
                "is_new": pc_row["is_new"],
                "item_type": pc_row["item_type"]
            })
            new_qty = max(0, int(pc_row["stock_qty"]) - 1)
            new_status = "sold" if new_qty == 0 else "available"
            conn.execute("UPDATE pcs SET stock_qty = ?, status = ? WHERE id = ?", (new_qty, new_status, pc_id))

    promo = apply_promo(base_price, promo_code)
    final_total = round(promo["final_price"] + delivery_fee, 2)
    cur = conn.execute(
        """INSERT INTO orders (user_id, pc_id, custom_title, items_json, delivery_method, payment_method, promo_code, final_price, customer_name, contact, note, status, created_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'Jauns', ?)""",
        (user_id, pc_id or None, custom_title, json.dumps(resolved_single, ensure_ascii=False), delivery_method, payment_method, promo["code"], final_total, customer_name, contact, note, datetime.now().strftime("%Y-%m-%d %H:%M"))
    )
    order_id = cur.lastrowid
    conn.commit()
    conn.close()
    return jsonify({"ok": True, "order_id": order_id, "final_price": final_total, "discount_applied": promo["valid"]})


@app.route("/api/repairs", methods=["POST"])
def create_repair():
    data = request.get_json(force=True)
    customer_name = data.get("customer_name", "").strip()
    contact = data.get("contact", "").strip()
    device = data.get("device", "").strip()
    service_type = data.get("service_type", "Klātienē").strip()
    problem = data.get("problem", "").strip()
    preferred_time = data.get("preferred_time", "").strip().replace("T", " ")
    user_id = session.get("user_id")

    if not customer_name or not contact or not device or not problem:
        return jsonify({"error": "Lūdzu aizpildi visus obligātos laukus"}), 400

    conn = get_db()
    while True:
        code = f"DB-{random.randint(1004, 9999)}"
        if not conn.execute("SELECT 1 FROM repairs WHERE code = ?", (code,)).fetchone():
            break

    conn.execute(
        "INSERT INTO repairs (user_id, code, customer_name, contact, device, service_type, problem, status, price, tech_note, preferred_time, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, 'Gaida', 0, 'Pieteikums reģistrēts sistēmā.', ?, ?)",
        (user_id, code, customer_name, contact, device, service_type, problem, preferred_time, datetime.now().strftime("%Y-%m-%d %H:%M"))
    )
    conn.commit()
    conn.close()
    return jsonify({"ok": True, "code": code})


@app.route("/api/repairs/track/<code>", methods=["GET"])
def track_repair(code):
    clean_code = code.strip().upper()
    conn = get_db()
    row = conn.execute(
        "SELECT code, device, service_type, status, price, tech_note, preferred_time, created_at FROM repairs WHERE code = ?",
        (clean_code,)
    ).fetchone()
    conn.close()
    if not row:
        return jsonify({"error": f"Remonta kods '{clean_code}' netika atrasts"}), 404
    return jsonify(dict(row))


@app.route("/api/reviews", methods=["GET"])
def list_reviews():
    conn = get_db()
    rows = [dict(r) for r in conn.execute("SELECT * FROM reviews ORDER BY id DESC LIMIT 12").fetchall()]
    conn.close()
    return jsonify(rows)


@app.route("/api/reviews", methods=["POST"])
def create_review():
    data = request.get_json(force=True)
    author = data.get("author", "").strip()
    service_used = data.get("service_used", "").strip()
    rating = max(1, min(5, int(data.get("rating", 5))))
    comment = data.get("comment", "").strip()

    if not author or not service_used or not comment:
        return jsonify({"error": "Aizpildi vārdu, pakalpojumu un atsauksmi"}), 400

    conn = get_db()
    conn.execute(
        "INSERT INTO reviews (author, service_used, rating, comment, created_at) VALUES (?, ?, ?, ?, ?)",
        (author, service_used, rating, comment, datetime.now().strftime("%Y-%m-%d"))
    )
    conn.commit()
    conn.close()
    return jsonify({"ok": True})


# -------------------- SLEPENĀ ADMINISTRATORA API (/bunkurs-admin) --------------------

@app.route("/api/admin/status", methods=["GET"])
def admin_status():
    return jsonify({"unlocked": bool(session.get("admin_unlocked") or session.get("vault_unlocked"))})


@app.route("/api/admin/login", methods=["POST"])
def admin_login():
    data = request.get_json(force=True)
    username = str(data.get("username", "admin")).strip().lower()
    password = str(data.get("password", "")).strip()

    conn = get_db()
    admin_row = conn.execute("SELECT * FROM users WHERE role = 'admin' LIMIT 1").fetchone()
    conn.close()

    valid_user = username in ("admin", "admin@datorubunkurs.lv")
    valid_pass = bool(admin_row and check_password_hash(admin_row["password_hash"], password))
    if valid_user and valid_pass:
        session["admin_unlocked"] = True
        session["vault_unlocked"] = True
        return jsonify({"ok": True})
    return jsonify({"error": "Nepareizs administratora lietotājvārds vai parole!"}), 403


@app.route("/api/admin/change-password", methods=["POST"])
@admin_required
def admin_change_password():
    data = request.get_json(force=True)
    new_pass = str(data.get("new_password", "")).strip()
    if len(new_pass) < 4:
        return jsonify({"error": "Jaunajai parolei jābūt vismaz 4 simbolus garai."}), 400
    conn = get_db()
    conn.execute("UPDATE users SET password_hash = ? WHERE role = 'admin'", (generate_password_hash(new_pass),))
    conn.commit()
    conn.close()
    return jsonify({"ok": True})


@app.route("/api/admin/logout", methods=["POST"])
def admin_logout():
    session.pop("admin_unlocked", None)
    session.pop("vault_unlocked", None)
    return jsonify({"ok": True})


@app.route("/api/admin/overview", methods=["GET"])
@admin_required
def admin_overview():
    conn = get_db()
    orders = [dict(r) for r in conn.execute("""
        SELECT o.*,
               u.email AS user_email,
               COALESCE(NULLIF(o.custom_title, ''), p.name, 'Pasūtījums') AS pc_name,
               COALESCE(p.item_type, 'Pasūtījums') AS item_type,
               COALESCE(p.is_new, 1) AS is_new,
               CASE WHEN o.final_price > 0 THEN o.final_price ELSE COALESCE(p.price, 0) END AS pc_price
        FROM orders o
        LEFT JOIN pcs p ON o.pc_id = p.id
        LEFT JOIN users u ON o.user_id = u.id
        ORDER BY o.id DESC
    """).fetchall()]

    vault_reqs = [dict(r) for r in conn.execute("""
        SELECT vr.*, u.name AS customer_name, u.email AS customer_email, u.phone AS customer_phone
        FROM vault_requests vr
        LEFT JOIN users u ON vr.user_id = u.id
        ORDER BY vr.id DESC
    """).fetchall()]

    trade_ins = [dict(r) for r in conn.execute("SELECT * FROM trade_ins ORDER BY id DESC").fetchall()]
    repairs = [dict(r) for r in conn.execute("SELECT * FROM repairs ORDER BY id DESC").fetchall()]
    pcs = [_enrich_pc_dict(r) for r in conn.execute("SELECT * FROM pcs ORDER BY id DESC").fetchall()]
    users = [dict(r) for r in conn.execute("SELECT id, name, email, phone, role, created_at FROM users ORDER BY id DESC").fetchall()]

    sold_rev = conn.execute("SELECT COALESCE(SUM(final_price), 0) FROM orders WHERE status = 'Apstiprināts'").fetchone()[0]
    rep_rev = conn.execute("SELECT COALESCE(SUM(price), 0) FROM repairs WHERE status = 'Gatavs'").fetchone()[0]
    vault_rev = conn.execute("SELECT COALESCE(SUM(price), 0) FROM vault_requests WHERE status = 'Gatavs'").fetchone()[0]
    conn.close()

    return jsonify({
        "kpis": {
            "total_revenue": round(float(sold_rev + rep_rev + vault_rev), 2),
            "customers_count": sum(1 for u in users if u["role"] == "customer"),
            "new_orders": sum(1 for o in orders if o["status"] == "Jauns"),
            "vault_tickets": len(vault_reqs),
            "trade_ins_count": len(trade_ins)
        },
        "orders": orders,
        "vault_requests": vault_reqs,
        "trade_ins": trade_ins,
        "repairs": repairs,
        "pcs": pcs,
        "users": users
    })


@app.route("/api/admin/trade-ins/<int:tid>", methods=["POST"])
@admin_required
def admin_update_trade_in(tid):
    data = request.get_json(force=True)
    status = data.get("status", "Jauns")
    admin_offer = data.get("admin_offer", "").strip()
    conn = get_db()
    conn.execute("UPDATE trade_ins SET status = ?, admin_offer = ? WHERE id = ?", (status, admin_offer, tid))
    conn.commit()
    conn.close()
    return jsonify({"ok": True})


@app.route("/api/admin/vault-requests/<int:req_id>", methods=["POST"])
@admin_required
def admin_update_vault_request(req_id):
    conn = get_db()
    existing = conn.execute("SELECT * FROM vault_requests WHERE id = ?", (req_id,)).fetchone()
    if not existing:
        conn.close()
        return jsonify({"error": "Pieprasījums nav atrasts"}), 404

    if request.content_type and "multipart/form-data" in request.content_type:
        status = request.form.get("status", existing["status"])
        admin_reply = request.form.get("admin_reply", existing["admin_reply"]).strip()
        rep_file = request.files.get("reply_file")
        reply_orig = existing["reply_original_filename"]
        reply_stored = existing["reply_stored_filename"]
        if rep_file and rep_file.filename:
            safe = secure_filename(rep_file.filename)
            stored = f"reply_{uuid.uuid4().hex[:10]}_{safe}"
            rep_file.save(os.path.join(UPLOAD_DIR, stored))
            reply_orig = safe
            reply_stored = stored
    else:
        data = request.get_json(force=True)
        status = data.get("status", existing["status"])
        admin_reply = data.get("admin_reply", existing["admin_reply"]).strip()
        reply_orig = existing["reply_original_filename"]
        reply_stored = existing["reply_stored_filename"]

    conn.execute(
        "UPDATE vault_requests SET status = ?, admin_reply = ?, reply_original_filename = ?, reply_stored_filename = ? WHERE id = ?",
        (status, admin_reply, reply_orig, reply_stored, req_id)
    )
    conn.commit()
    conn.close()
    return jsonify({"ok": True})


@app.route("/api/admin/vault-requests/<int:req_id>/purge", methods=["POST"])
@admin_required
def admin_purge_vault_files(req_id):
    conn = get_db()
    row = conn.execute("SELECT stored_filename, reply_stored_filename FROM vault_requests WHERE id = ?", (req_id,)).fetchone()
    if row:
        for fn in (row["stored_filename"], row["reply_stored_filename"]):
            if fn:
                p = os.path.join(UPLOAD_DIR, fn)
                if os.path.exists(p):
                    os.remove(p)
        conn.execute(
            "UPDATE vault_requests SET stored_filename = '', reply_stored_filename = '', archive_info = 'Faili droši dzēsti no servera' WHERE id = ?",
            (req_id,)
        )
        conn.commit()
    conn.close()
    return jsonify({"ok": True})


@app.route("/api/admin/uploads/<int:req_id>", methods=["GET"])
@admin_required
def admin_download_upload(req_id):
    conn = get_db()
    row = conn.execute("SELECT original_filename, stored_filename FROM vault_requests WHERE id = ?", (req_id,)).fetchone()
    conn.close()
    if not row or not row["stored_filename"]:
        return "<h2>Fails netika atrasts.</h2>", 404
    return send_from_directory(UPLOAD_DIR, row["stored_filename"], as_attachment=True, download_name=row["original_filename"])


@app.route("/api/pcs", methods=["POST"])
@admin_required
def add_pc():
    if request.content_type and "multipart/form-data" in request.content_type:
        name = request.form.get("name", "").strip()
        category = request.form.get("category", "Spēlēm").strip()
        item_type = request.form.get("item_type", "Dators").strip()
        is_new = 1 if str(request.form.get("is_new", "1")) in ("1", "true", "True", "Jauns") else 0
        grade = request.form.get("grade", "Jauns" if is_new else "A+ (Kā jauns)").strip()
        stock_qty = max(1, int(request.form.get("stock_qty", 1) or 1))
        specs = request.form.get("specs", "").strip()
        condition = request.form.get("condition", "").strip()
        warranty = request.form.get("warranty", "12 mēnešu garantija").strip() or "12 mēnešu garantija"
        price = float(request.form.get("price", 0) or 0)

        files = request.files.getlist("images") or ([] if not request.files.get("image") else [request.files.get("image")])
        gallery = _save_product_gallery(files)
        if gallery is None:
            return jsonify({"error": "Neatbalstīts attēla formāts (atļauti JPG, PNG, WEBP)"}), 400
        image_filename = gallery[0] if gallery else ""
        gallery_json = json.dumps(gallery)
    else:
        data = request.get_json(force=True)
        name = data.get("name", "").strip()
        category = data.get("category", "Spēlēm").strip()
        item_type = data.get("item_type", "Dators").strip()
        is_new = 1 if str(data.get("is_new", "1")) in ("1", "true", "True", "Jauns") else 0
        grade = data.get("grade", "Jauns" if is_new else "A+ (Kā jauns)").strip()
        stock_qty = max(1, int(data.get("stock_qty", 1) or 1))
        specs = data.get("specs", "").strip()
        condition = data.get("condition", "").strip()
        warranty = data.get("warranty", "12 mēnešu garantija").strip() or "12 mēnešu garantija"
        price = float(data.get("price", 0) or 0)
        image_filename = ""
        gallery_json = "[]"

    if not name or not specs or price <= 0:
        return jsonify({"error": "Norādi nosaukumu, specifikāciju un cenu"}), 400

    conn = get_db()
    conn.execute(
        """INSERT INTO pcs (name, category, item_type, is_new, grade, stock_qty, image_filename, gallery_json, specs, condition, price, status, warranty)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'available', ?)""",
        (name, category, item_type, is_new, grade, stock_qty, image_filename, gallery_json, specs, condition or ("Jauna prece iepakojumā" if is_new else "Pārbaudīts darbnīcā"), price, warranty)
    )
    conn.commit()
    conn.close()
    return jsonify({"ok": True})


@app.route("/api/pcs/<int:pc_id>/edit", methods=["POST"])
@admin_required
def edit_pc(pc_id):
    conn = get_db()
    existing = conn.execute("SELECT * FROM pcs WHERE id = ?", (pc_id,)).fetchone()
    if not existing:
        conn.close()
        return jsonify({"error": "Prece nav atrasta"}), 404

    old_gallery = json.loads(existing["gallery_json"] or "[]")
    if existing["image_filename"] and existing["image_filename"] not in old_gallery:
        old_gallery.insert(0, existing["image_filename"])

    if request.content_type and "multipart/form-data" in request.content_type:
        name = request.form.get("name", existing["name"]).strip()
        price = float(request.form.get("price", existing["price"]) or existing["price"])
        stock_qty = max(0, int(request.form.get("stock_qty", existing["stock_qty"])))
        grade = request.form.get("grade", existing["grade"]).strip()
        specs = request.form.get("specs", existing["specs"]).strip()
        condition = request.form.get("condition", existing["condition"]).strip()
        warranty = request.form.get("warranty", existing["warranty"]).strip()

        files = request.files.getlist("images") or ([] if not request.files.get("image") else [request.files.get("image")])
        new_gal = _save_product_gallery(files)
        if new_gal is None:
            conn.close()
            return jsonify({"error": "Atļautie attēlu formāti: JPG, PNG, WEBP"}), 400
        gallery = new_gal if new_gal else old_gallery
        image_filename = gallery[0] if gallery else ""
    else:
        data = request.get_json(force=True)
        name = data.get("name", existing["name"]).strip()
        price = float(data.get("price", existing["price"]))
        stock_qty = max(0, int(data.get("stock_qty", existing["stock_qty"])))
        grade = data.get("grade", existing["grade"]).strip()
        specs = data.get("specs", existing["specs"]).strip()
        condition = data.get("condition", existing["condition"]).strip()
        warranty = data.get("warranty", existing["warranty"]).strip()
        gallery = old_gallery
        image_filename = existing["image_filename"]

    status = "available" if stock_qty > 0 else "sold"
    conn.execute(
        """UPDATE pcs SET name = ?, price = ?, stock_qty = ?, grade = ?, specs = ?, condition = ?, warranty = ?, image_filename = ?, gallery_json = ?, status = ?
           WHERE id = ?""",
        (name, price, stock_qty, grade, specs, condition, warranty, image_filename, json.dumps(gallery), status, pc_id)
    )
    conn.commit()
    conn.close()
    return jsonify({"ok": True})


@app.route("/api/pcs/<int:pc_id>/sold", methods=["POST"])
@admin_required
def mark_pc_sold(pc_id):
    conn = get_db()
    row = conn.execute("SELECT status, stock_qty FROM pcs WHERE id = ?", (pc_id,)).fetchone()
    if not row:
        conn.close()
        return jsonify({"error": "Prece nav atrasta"}), 404
    new_status = "available" if row["status"] == "sold" else "sold"
    new_qty = max(1, int(row["stock_qty"])) if new_status == "available" else 0
    conn.execute("UPDATE pcs SET status = ?, stock_qty = ? WHERE id = ?", (new_status, new_qty, pc_id))
    conn.commit()
    conn.close()
    return jsonify({"ok": True, "status": new_status})


@app.route("/api/pcs/<int:pc_id>", methods=["DELETE"])
@admin_required
def delete_pc(pc_id):
    conn = get_db()
    conn.execute("DELETE FROM pcs WHERE id = ?", (pc_id,))
    conn.commit()
    conn.close()
    return jsonify({"ok": True})


@app.route("/api/orders/<int:order_id>/status", methods=["POST"])
@admin_required
def update_order_status(order_id):
    data = request.get_json(force=True)
    status = data.get("status", "Jauns")
    conn = get_db()
    order = conn.execute("SELECT pc_id FROM orders WHERE id = ?", (order_id,)).fetchone()
    if not order:
        conn.close()
        return jsonify({"error": "Pasūtījums nav atrasts"}), 404

    conn.execute("UPDATE orders SET status = ? WHERE id = ?", (status, order_id))
    conn.commit()
    conn.close()
    return jsonify({"ok": True})


@app.route("/api/repairs/<int:repair_id>", methods=["POST"])
@admin_required
def update_repair(repair_id):
    data = request.get_json(force=True)
    status = data.get("status", "Gaida")
    price = float(data.get("price", 0))
    tech_note = data.get("tech_note", "").strip()
    conn = get_db()
    conn.execute(
        "UPDATE repairs SET status = ?, price = ?, tech_note = ? WHERE id = ?",
        (status, price, tech_note, repair_id)
    )
    conn.commit()
    conn.close()
    return jsonify({"ok": True})


@app.route("/api/export/repairs.csv", methods=["GET"])
@admin_required
def export_repairs_csv():
    conn = get_db()
    rows = [dict(r) for r in conn.execute("SELECT * FROM repairs ORDER BY id DESC").fetchall()]
    conn.close()
    csv_bytes = generate_repairs_csv(rows)
    return Response(
        csv_bytes,
        mimetype="text/csv; charset=utf-8",
        headers={"Content-Disposition": "attachment; filename=datoru_bunkurs_remonti.csv"}
    )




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




@app.route("/manifest.json")
def pwa_manifest():
    return app.send_static_file("manifest.json")


@app.route("/sw.js")
def pwa_service_worker():
    resp = app.send_static_file("sw.js")
    resp.headers["Content-Type"] = "application/javascript"
    resp.headers["Service-Worker-Allowed"] = "/"
    return resp




@app.route("/favicon.ico")
def favicon():
    return app.send_static_file("favicon.svg")


if __name__ == "__main__":
    init_db()
    app.run(debug=True, port=5000)