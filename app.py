# Autors: Guntis Šenvalds
import base64
import io
import json
import mimetypes
import os
import random
import re
import tempfile
import uuid
from datetime import datetime
import hmac
import secrets
from functools import wraps
from flask import Flask, Response, jsonify, render_template, request, send_file, send_from_directory, session
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename
from ai_assistant import ask_bunkurs_ai
from database import (
    delete_stored_file,
    get_db,
    get_stats,
    get_stored_file,
    get_table_columns,
    init_db,
    is_postgres,
    save_stored_file,
    sync_pg_sequence,
    upsert_row,
)
from qr_svg import generate_qr_svg
from services import (
    PC_PARTS,
    VAULT_SERVICES,
    analyze_diagnostic_text,
    apply_promo,
    evaluate_custom_build,
    generate_pc_benchmark,
    generate_repairs_xlsx,
    inspect_uploaded_archive,
    optimize_pc_build,
)

try:
    from PIL import Image
    HAS_PILLOW = True
except ImportError:
    HAS_PILLOW = False

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY") or secrets.token_hex(32)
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
            buf = io.BytesIO()
            img.save(buf, format="WEBP", quality=84)
            save_stored_file("product_images", stored, buf.getvalue(), "image/webp")
            return stored
        except Exception:
            file_storage.stream.seek(0)

    stored = f"{uuid.uuid4().hex[:12]}{ext}"
    raw_bytes = file_storage.read()
    ctype = file_storage.mimetype or mimetypes.guess_type(stored)[0] or "application/octet-stream"
    save_stored_file("product_images", stored, raw_bytes, ctype)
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


@app.route("/static/product_images/<path:filename>")
def serve_product_image(filename):
    safe_file = os.path.basename(filename)
    if not safe_file or safe_file != filename:
        return "Nav atrasts", 404
    disk_path = os.path.join(PRODUCT_IMG_DIR, safe_file)
    if os.path.isfile(disk_path):
        return send_from_directory(PRODUCT_IMG_DIR, safe_file)
    stored = get_stored_file("product_images", safe_file)
    if stored:
        data, ctype = stored
        return send_file(io.BytesIO(data), mimetype=ctype, max_age=86400)
    return "Nav atrasts", 404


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
    if not user:
        return jsonify({"error": "Nepareizs e-pasts vai parole."}), 401

    if user["role"] == "admin":
        env_admin_pass = os.environ.get("ADMIN_PASSWORD", "").strip()
        if env_admin_pass:
            valid_pass = hmac.compare_digest(password.encode("utf-8"), env_admin_pass.encode("utf-8"))
        elif os.environ.get("RENDER"):
            return jsonify({"error": "Administratora pieeja atspējota — serverī jāiestata ADMIN_PASSWORD."}), 403
        else:
            valid_pass = check_password_hash(user["password_hash"], password)
    else:
        valid_pass = check_password_hash(user["password_hash"], password)

    if not valid_pass:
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
    session.pop("admin_unlocked", None)
    session.pop("vault_unlocked", None)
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
        file_bytes = uploaded.read()
        tmp_path = None
        try:
            with tempfile.NamedTemporaryFile(delete=False, suffix=ext) as tf:
                tf.write(file_bytes)
                tmp_path = tf.name
            meta = inspect_uploaded_archive(tmp_path, safe_name)
        finally:
            if tmp_path and os.path.exists(tmp_path):
                os.remove(tmp_path)
        ctype = uploaded.mimetype or mimetypes.guess_type(safe_name)[0] or "application/octet-stream"
        save_stored_file("uploads", stored_filename, file_bytes, ctype)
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
    stored = get_stored_file("uploads", row["reply_stored_filename"])
    if stored:
        data, ctype = stored
        return send_file(io.BytesIO(data), mimetype=ctype, as_attachment=True, download_name=row["reply_original_filename"] or row["reply_stored_filename"])
    if os.path.isfile(os.path.join(UPLOAD_DIR, row["reply_stored_filename"])):
        return send_from_directory(UPLOAD_DIR, row["reply_stored_filename"], as_attachment=True, download_name=row["reply_original_filename"])
    return "<h2>Atbildes fails netika atrasts.</h2>", 404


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
    data = request.get_json(force=True, silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "Nederīgs pieprasījuma formāts"}), 400
    return jsonify(evaluate_custom_build(data))


@app.route("/api/configurator/optimize", methods=["POST"])
def api_configurator_optimize():
    data = request.get_json(force=True, silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "Nederīgs pieprasījuma formāts"}), 400
    try:
        budget = float(data.get("budget", 750))
    except (TypeError, ValueError):
        return jsonify({"error": "Budžetam jābūt skaitlim"}), 400
    goal = str(data.get("goal", "gaming") or "gaming")
    promo_code = str(data.get("promo_code", "") or "")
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
                actual_qty = min(qty, int(row["stock_qty"] or 0))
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

@app.route("/api/admin/reviews", methods=["GET"])
@admin_required
def admin_list_reviews():
    conn = get_db()
    rows = [dict(r) for r in conn.execute("SELECT * FROM reviews ORDER BY id DESC").fetchall()]
    conn.close()
    return jsonify(rows)


@app.route("/api/admin/reviews/<int:review_id>", methods=["PUT"])
@admin_required
def admin_update_review(review_id):
    data = request.get_json(force=True)
    author = str(data.get("author", "")).strip()
    service_used = str(data.get("service_used", "")).strip()
    try:
        rating = max(1, min(5, int(data.get("rating", 5))))
    except (TypeError, ValueError):
        rating = 5
    comment = str(data.get("comment", "")).strip()

    if not author or not service_used or not comment:
        return jsonify({"error": "Aizpildi vārdu, pakalpojumu un atsauksmi"}), 400

    conn = get_db()
    cur = conn.execute(
        "UPDATE reviews SET author = ?, service_used = ?, rating = ?, comment = ? WHERE id = ?",
        (author, service_used, rating, comment, review_id),
    )
    conn.commit()
    conn.close()
    if cur.rowcount == 0:
        return jsonify({"error": "Atsauksme nav atrasta"}), 404
    return jsonify({"ok": True})


@app.route("/api/admin/reviews/<int:review_id>", methods=["DELETE"])
@admin_required
def admin_delete_review(review_id):
    conn = get_db()
    cur = conn.execute("DELETE FROM reviews WHERE id = ?", (review_id,))
    conn.commit()
    conn.close()
    if cur.rowcount == 0:
        return jsonify({"error": "Atsauksme nav atrasta"}), 404
    return jsonify({"ok": True})


@app.route("/api/admin/status", methods=["GET"])
def admin_status():
    return jsonify({"unlocked": bool(session.get("admin_unlocked") or session.get("vault_unlocked"))})


@app.route("/api/admin/login", methods=["POST"])
def admin_login():
    data = request.get_json(force=True)
    username = str(data.get("username", "")).strip().lower()
    password = str(data.get("password", "")).strip()

    conn = get_db()
    admin_row = conn.execute("SELECT * FROM users WHERE role = 'admin' LIMIT 1").fetchone()
    conn.close()

    env_user = os.environ.get("ADMIN_USERNAME", "").strip().lower()
    env_pass = os.environ.get("ADMIN_PASSWORD", "").strip()
    if env_user:
        valid_user = hmac.compare_digest(username.encode("utf-8"), env_user.encode("utf-8"))
    else:
        valid_user = username in ("admin", "admin@datorubunkurs.lv")
    if env_pass:
        valid_pass = hmac.compare_digest(password.encode("utf-8"), env_pass.encode("utf-8"))
    elif os.environ.get("RENDER"):
        return jsonify({"error": "Administratora pieeja atspējota — serverī jāiestata ADMIN_PASSWORD."}), 403
    else:
        valid_pass = bool(admin_row and check_password_hash(admin_row["password_hash"], password))
    if valid_user and valid_pass:
        session["admin_unlocked"] = True
        session["vault_unlocked"] = True
        return jsonify({"ok": True})
    return jsonify({"error": "Nepareizs administratora lietotājvārds vai parole!"}), 403


@app.route("/api/admin/change-password", methods=["POST"])
@admin_required
def admin_change_password():
    if os.environ.get("ADMIN_PASSWORD", "").strip() or os.environ.get("RENDER"):
        return jsonify({
            "error": "Tiešsaistē parole tiek pārvaldīta caur vides mainīgo ADMIN_PASSWORD (Render  Environment). Maini to tur un saglabā izmaiņas."
        }), 400
    data = request.get_json(force=True)
    new_pass = str(data.get("new_password", "")).strip()
    if len(new_pass) < 10:
        return jsonify({"error": "Jaunajai parolei jābūt vismaz 10 simbolus garai."}), 400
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
    conn.close()
    if not existing:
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
            ctype = rep_file.mimetype or mimetypes.guess_type(safe)[0] or "application/octet-stream"
            save_stored_file("uploads", stored, rep_file.read(), ctype)
            reply_orig = safe
            reply_stored = stored
    else:
        data = request.get_json(force=True)
        status = data.get("status", existing["status"])
        admin_reply = data.get("admin_reply", existing["admin_reply"]).strip()
        reply_orig = existing["reply_original_filename"]
        reply_stored = existing["reply_stored_filename"]

    conn = get_db()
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
    files_to_delete = []
    if row:
        files_to_delete = [fn for fn in (row["stored_filename"], row["reply_stored_filename"]) if fn]
        conn.execute(
            "UPDATE vault_requests SET stored_filename = '', reply_stored_filename = '', archive_info = 'Faili droši dzēsti no servera' WHERE id = ?",
            (req_id,)
        )
        conn.commit()
    conn.close()
    for fn in files_to_delete:
        delete_stored_file("uploads", fn)
        p = os.path.join(UPLOAD_DIR, fn)
        if os.path.exists(p):
            os.remove(p)
    return jsonify({"ok": True})


@app.route("/api/admin/uploads/<int:req_id>", methods=["GET"])
@admin_required
def admin_download_upload(req_id):
    conn = get_db()
    row = conn.execute("SELECT original_filename, stored_filename FROM vault_requests WHERE id = ?", (req_id,)).fetchone()
    conn.close()
    if not row or not row["stored_filename"]:
        return "<h2>Fails netika atrasts.</h2>", 404
    stored = get_stored_file("uploads", row["stored_filename"])
    if stored:
        data, ctype = stored
        return send_file(io.BytesIO(data), mimetype=ctype, as_attachment=True, download_name=row["original_filename"] or row["stored_filename"])
    if os.path.isfile(os.path.join(UPLOAD_DIR, row["stored_filename"])):
        return send_from_directory(UPLOAD_DIR, row["stored_filename"], as_attachment=True, download_name=row["original_filename"])
    return "<h2>Fails netika atrasts.</h2>", 404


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
    new_qty = int(row["stock_qty"] or 0) if new_status == "available" else 0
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
    csv_bytes = generate_repairs_xlsx(rows)
    return Response(
        csv_bytes,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=datoru_bunkurs_remonti.xlsx"}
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



# === BUNKURS_UPGRADE_PACK ===
import time as _bunkurs_time
from flask import Response as _BunkursResponse, render_template_string as _bunkurs_tpl

_BUNKURS_LOGIN_FAILS = {}

def _bunkurs_client_ip():
    fwd = request.headers.get("X-Forwarded-For", "")
    return (fwd.split(",")[0].strip() if fwd else request.remote_addr) or "unknown"

def _bunkurs_is_admin():
    if session.get("admin_unlocked"):
        return True
    fn = globals().get("is_admin")
    if callable(fn):
        try:
            return bool(fn())
        except Exception:
            pass
    return any(bool(session.get(k)) for k in ("admin_unlocked", "admin", "is_admin", "logged_in", "admin_logged_in", "authenticated"))

def _bunkurs_db_conn():
    return get_db()


def _bunkurs_list_tables(conn):
    if is_postgres():
        rows = conn.execute("SELECT tablename FROM pg_tables WHERE schemaname = 'public' ORDER BY tablename").fetchall()
    else:
        rows = conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name").fetchall()
    return [r[0] for r in rows]

@app.before_request
def _bunkurs_login_rate_guard():
    if request.path == "/api/admin/login" and request.method == "POST":
        ip = _bunkurs_client_ip()
        now = _bunkurs_time.time()
        attempts = [t for t in _BUNKURS_LOGIN_FAILS.get(ip, []) if now - t < 300]
        _BUNKURS_LOGIN_FAILS[ip] = attempts
        if len(attempts) >= 5:
            return jsonify({"error": "Pārāk daudz neveiksmīgu mēģinājumu. Uzgaidi 5 minūtes."}), 429

@app.after_request
def _bunkurs_login_rate_record(response):
    if request.path == "/api/admin/login" and request.method == "POST":
        ip = _bunkurs_client_ip()
        now = _bunkurs_time.time()
        if response.status_code in (401, 403):
            lst = [t for t in _BUNKURS_LOGIN_FAILS.get(ip, []) if now - t < 300]
            lst.append(now)
            _BUNKURS_LOGIN_FAILS[ip] = lst
        elif response.status_code == 200:
            _BUNKURS_LOGIN_FAILS.pop(ip, None)
    return response

@app.route("/api/admin/export", methods=["GET"])
def _bunkurs_admin_export():
    if not _bunkurs_is_admin():
        return jsonify({"error": "Nav admin piekļuves"}), 401
    conn = _bunkurs_db_conn()
    try:
        tables = _bunkurs_list_tables(conn)
        dump = {"exported_at": _bunkurs_time.strftime("%Y-%m-%d %H:%M:%S"), "tables": {}, "skipped_tables": []}
        for t in tables:
            if t == "stored_files":
                dump["skipped_tables"].append(t)
                continue
            rows = conn.execute(f'SELECT * FROM "{t}"').fetchall()
            clean_rows = []
            for r in rows:
                d = {k: (base64.b64encode(bytes(v)).decode("ascii") if isinstance(v, (bytes, bytearray, memoryview)) else v) for k, v in dict(r).items()}
                clean_rows.append(d)
            dump["tables"][t] = clean_rows
        payload = json.dumps(dump, ensure_ascii=False, indent=2)
        return _BunkursResponse(
            payload,
            mimetype="application/json; charset=utf-8",
            headers={"Content-Disposition": "attachment; filename=datoru_bunkurs_backup.json"},
        )
    finally:
        conn.close()

@app.route("/api/admin/import", methods=["POST"])
def _bunkurs_admin_import():
    if not _bunkurs_is_admin():
        return jsonify({"error": "Nav admin piekļuves"}), 401
    data = request.get_json(silent=True) or {}
    tables_data = data.get("tables")
    if not isinstance(tables_data, dict):
        return jsonify({"error": "Nederīgs rezerves kopijas JSON formāts"}), 400
    conn = _bunkurs_db_conn()
    restored = {}
    try:
        valid_tables = set(_bunkurs_list_tables(conn))
        for table, rows in tables_data.items():
            if table == "stored_files" or table not in valid_tables or not isinstance(rows, list):
                continue
            valid_cols = get_table_columns(conn, table)
            count = 0
            for row in rows:
                if not isinstance(row, dict):
                    continue
                use_cols = [c for c in valid_cols if c in row]
                if not use_cols:
                    continue
                upsert_row(conn, table, use_cols, [row[c] for c in use_cols])
                count += 1
            if count:
                sync_pg_sequence(conn, table)
            restored[table] = count
        conn.commit()
        return jsonify({"ok": True, "restored": restored})
    except Exception as exc:
        conn.rollback()
        return jsonify({"error": f"Importa kļūda: {exc}"}), 500
    finally:
        conn.close()

def _bunkurs_lookup_tracking(code_raw):
    code = (code_raw or "").strip()
    if not code:
        return None
    num_match = re.sub(r"^(?:DB|ORD|REP)-?", "", code, flags=re.IGNORECASE)
    conn = _bunkurs_db_conn()
    try:
        existing = set(_bunkurs_list_tables(conn))
        for tbl, kind_label in [("orders", "Pasūtījums"), ("repairs", "Remonta pieteikums"), ("trade_ins", "Trade-In pieteikums")]:
            if tbl not in existing:
                continue
            cols = get_table_columns(conn, tbl)
            code_cols = [c for c in ("track_code", "tracking_code", "order_code", "code") if c in cols]
            row = None
            for cc in code_cols:
                row = conn.execute(f'SELECT * FROM "{tbl}" WHERE LOWER(CAST("{cc}" AS TEXT)) = LOWER(?)', (code,)).fetchone()
                if row:
                    break
            if not row and num_match.isdigit() and "id" in cols:
                row = conn.execute(f'SELECT * FROM "{tbl}" WHERE id = ?', (int(num_match),)).fetchone()
            if row:
                d = dict(row)
                d["_kind"] = kind_label
                d["_display_code"] = d.get("track_code") or d.get("tracking_code") or d.get("order_code") or d.get("code") or f"DB-{d.get('id')}"
                return d
        return None
    finally:
        conn.close()

@app.route("/api/track/<code>", methods=["GET"])
def _bunkurs_api_track(code):
    item = _bunkurs_lookup_tracking(code)
    if not item:
        return jsonify({"error": "Ieraksts ar šādu kodu netika atrasts"}), 404
    safe_item = {k: v for k, v in item.items() if k not in ("email", "password", "password_hash")}
    return jsonify(safe_item)

@app.route("/track", methods=["GET"])
@app.route("/track/<code>", methods=["GET"])
def _bunkurs_track_page(code=""):
    q = (code or request.args.get("code") or "").strip()
    item = _bunkurs_lookup_tracking(q) if q else None
    qr_svg = ""
    if q:
        try:
            from qr_svg import generate_qr_svg
            qr_svg = generate_qr_svg(request.url)
        except Exception:
            qr_svg = ""

    status_raw = str((item or {}).get("status") or "").lower()
    stage = 1
    if any(w in status_raw for w in ("diag", "apskat", "process", "darb", "in_progress")):
        stage = 2
    elif any(w in status_raw for w in ("test", "salik", "komplekt")):
        stage = 3
    elif any(w in status_raw for w in ("gatav", "done", "ready", "completed", "piegad", "izsnieg")):
        stage = 4

    tpl = """<!doctype html>
<html lang="lv">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Datoru Bunkurs — Statusa izsekošana</title>
  <style>
    body{margin:0;font-family:system-ui,-apple-system,sans-serif;background:#090d16;color:#e5e7eb;display:flex;justify-content:center;padding:32px 16px}
    .box{max-width:640px;width:100%;background:#111827;border:1px solid #1f2937;border-radius:16px;padding:28px;box-shadow:0 20px 50px rgba(0,0,0,.45)}
    h1{margin:0 0 8px;font-size:1.5rem;color:#38bdf8}
    p.sub{margin:0 0 20px;color:#9ca3af;font-size:.95rem}
    form{display:flex;gap:10px;margin-bottom:24px}
    input{flex:1;padding:12px 14px;border-radius:10px;border:1px solid #374151;background:#0b1120;color:#fff;font-size:1rem}
    button{padding:12px 18px;border-radius:10px;border:none;background:#0284c7;color:#fff;font-weight:600;cursor:pointer}
    button:hover{background:#0369a1}
    .steps{display:grid;grid-template-columns:repeat(4,1fr);gap:8px;margin:20px 0}
    .step{padding:10px 8px;border-radius:10px;background:#0b1120;border:1px solid #1f2937;text-align:center;font-size:.82rem;color:#6b7280}
    .step.active{border-color:#38bdf8;color:#e0f2fe;background:rgba(56,189,248,.12);font-weight:600}
    .card{background:#0b1120;border:1px solid #1f2937;border-radius:12px;padding:16px;display:flex;justify-content:space-between;align-items:center;gap:16px;flex-wrap:wrap}
    .qr svg{width:110px;height:110px;background:#fff;padding:6px;border-radius:8px}
    .err{padding:12px 14px;border-radius:10px;background:rgba(239,68,68,.15);border:1px solid rgba(239,68,68,.4);color:#fca5a5}
    a.back{display:inline-block;margin-top:20px;color:#38bdf8;text-decoration:none;font-size:.9rem}
  </style>
</head>
<body>
  <div class="box">
    <h1>Datoru Bunkurs — Izsekošana</h1>
    <p class="sub">Ievadi pasūtījuma vai remonta kodu (piemēram, <strong>DB-1</strong>), lai redzētu aktuālo statusu.</p>
    <form method="get" action="/track">
      <input type="text" name="code" value="{{ q }}" placeholder="Ievadi izsekošanas kodu..." required>
      <button type="submit">Pārbaudīt</button>
    </form>
    {% if q and not item %}
      <div class="err">Ieraksts ar kodu <strong>{{ q }}</strong> netika atrasts. Pārbaudi kodu un mēģini vēlreiz.</div>
    {% elif item %}
      <div class="steps">
        <div class="step {{ 'active' if stage >= 1 else '' }}">1. Pieņemts</div>
        <div class="step {{ 'active' if stage >= 2 else '' }}">2. Diagnostika</div>
        <div class="step {{ 'active' if stage >= 3 else '' }}">3. Testēšana</div>
        <div class="step {{ 'active' if stage >= 4 else '' }}">4. Gatavs</div>
      </div>
      <div class="card">
        <div>
          <div style="color:#38bdf8;font-weight:700;margin-bottom:4px">{{ item['_kind'] }} · {{ item['_display_code'] }}</div>
          <div>Statuss: <strong>{{ item.get('status') or 'Pieņemts' }}</strong></div>
          {% if item.get('device') or item.get('pc_name') %}
            <div style="color:#9ca3af;margin-top:4px">Ierīce: {{ item.get('device') or item.get('pc_name') }}</div>
          {% endif %}
          {% if item.get('issue') or item.get('problem') or item.get('notes') %}
            <div style="color:#9ca3af;margin-top:4px">Apraksts: {{ item.get('issue') or item.get('problem') or item.get('notes') }}</div>
          {% endif %}
        </div>
        {% if qr_svg %}
          <div class="qr">{{ qr_svg | safe }}</div>
        {% endif %}
      </div>
    {% endif %}
    <a class="back" href="/">← Atgriezties uz Datoru Bunkurs sākumlapu</a>
  </div>
</body>
</html>"""
    return _bunkurs_tpl(tpl, q=q, item=item, stage=stage, qr_svg=qr_svg)
# === END BUNKURS_UPGRADE_PACK ===


# === DATORU BUNKURS KONTAKTI ROUTE ===
@app.route("/kontakti")
def kontakti_page():
    import os
    file_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "Sarmite.kontakti.html")
    if not os.path.exists(file_path):
        return "Kontaktu lapa nav atrasta.", 404
    with open(file_path, "r", encoding="utf-8") as cf:
        html = cf.read()
    back_btn = (
        '<div style="text-align:center;margin:8px 0 28px;">'
        '<a href="/" style="display:inline-block;padding:10px 20px;border-radius:10px;'
        'background:#0284c7;color:#ffffff;text-decoration:none;font-weight:700;font-size:14px;">'
        '← Atgriezties uz Datoru Bunkurs sākumlapu</a></div>'
    )
    if "<footer>" in html and 'href="/"' not in html:
        html = html.replace("<footer>", back_btn + "\n<footer>", 1)
    return html
# === END DATORU BUNKURS KONTAKTI ROUTE ===


if __name__ == "__main__":
    init_db()
    app.run(debug=True, port=5000)
