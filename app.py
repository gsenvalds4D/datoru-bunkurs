import json
import os
import random
from datetime import datetime
from functools import wraps
from flask import Flask, Response, jsonify, render_template, request, session
from ai_assistant import ask_bunkurs_ai
from database import get_db, get_stats, init_db
from qr_svg import generate_qr_svg
from services import (
    PC_PARTS,
    analyze_diagnostic_text,
    apply_promo,
    evaluate_custom_build,
    generate_pc_benchmark,
    generate_repairs_csv,
    optimize_pc_build,
)

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "datoru-bunkurs-vault-2026")
MASTER_PIN = "2026"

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


def vault_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("vault_unlocked"):
            return jsonify({"error": "Nepieciešama meistara autorizācija"}), 401
        return fn(*args, **kwargs)
    return wrapper


@app.route("/")
def index():
    return render_template("index.html")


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
    result = ask_bunkurs_ai(message, vault_unlocked=bool(session.get("vault_unlocked")))
    return jsonify(result)


@app.route("/api/services", methods=["GET"])
def api_services():
    services_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "services.json")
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

    if sort == "price_asc":
        sql += " ORDER BY CASE WHEN status = 'available' THEN 0 ELSE 1 END, price ASC"
    elif sort == "price_desc":
        sql += " ORDER BY CASE WHEN status = 'available' THEN 0 ELSE 1 END, price DESC"
    else:
        sql += " ORDER BY CASE WHEN status = 'available' THEN 0 ELSE 1 END, id DESC"

    conn = get_db()
    rows = [dict(r) for r in conn.execute(sql, params).fetchall()]
    conn.close()
    return jsonify(rows)


@app.route("/api/pcs", methods=["POST"])
@vault_required
def add_pc():
    data = request.get_json(force=True)
    name = data.get("name", "").strip()
    category = data.get("category", "Spēlēm").strip()
    specs = data.get("specs", "").strip()
    condition = data.get("condition", "").strip()
    warranty = data.get("warranty", "12 mēnešu garantija").strip() or "12 mēnešu garantija"
    price = float(data.get("price", 0))

    if not name or not specs or price <= 0:
        return jsonify({"error": "Norādi nosaukumu, specifikāciju un cenu"}), 400

    conn = get_db()
    conn.execute(
        "INSERT INTO pcs (name, category, specs, condition, price, status, warranty) VALUES (?, ?, ?, ?, ?, 'available', ?)",
        (name, category, specs, condition or "Pārbaudīts darbnīcā", price, warranty)
    )
    conn.commit()
    conn.close()
    return jsonify({"ok": True})


@app.route("/api/pcs/<int:pc_id>/sold", methods=["POST"])
@vault_required
def mark_pc_sold(pc_id):
    conn = get_db()
    row = conn.execute("SELECT status FROM pcs WHERE id = ?", (pc_id,)).fetchone()
    if not row:
        conn.close()
        return jsonify({"error": "Dators nav atrasts"}), 404
    new_status = "available" if row["status"] == "sold" else "sold"
    conn.execute("UPDATE pcs SET status = ? WHERE id = ?", (new_status, pc_id))
    conn.commit()
    conn.close()
    return jsonify({"ok": True, "status": new_status})


@app.route("/api/pcs/<int:pc_id>", methods=["DELETE"])
@vault_required
def delete_pc(pc_id):
    conn = get_db()
    conn.execute("DELETE FROM pcs WHERE id = ?", (pc_id,))
    conn.commit()
    conn.close()
    return jsonify({"ok": True})


@app.route("/api/orders", methods=["POST"])
def create_order():
    data = request.get_json(force=True)
    pc_id = data.get("pc_id")
    custom_title = data.get("custom_title", "").strip()
    customer_name = data.get("customer_name", "").strip()
    contact = data.get("contact", "").strip()
    note = data.get("note", "").strip()
    promo_code = data.get("promo_code", "").strip()

    if not customer_name or not contact or (not pc_id and not custom_title):
        return jsonify({"error": "Aizpildi vārdu un kontaktinformāciju"}), 400

    conn = get_db()
    base_price = float(data.get("base_price", 0))
    if pc_id:
        pc_row = conn.execute("SELECT price FROM pcs WHERE id = ?", (pc_id,)).fetchone()
        if pc_row:
            base_price = float(pc_row["price"])

    promo = apply_promo(base_price, promo_code)
    conn.execute(
        "INSERT INTO orders (pc_id, custom_title, promo_code, final_price, customer_name, contact, note, status, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, 'Jauns', ?)",
        (pc_id or None, custom_title, promo["code"], promo["final_price"], customer_name, contact, note, datetime.now().strftime("%Y-%m-%d %H:%M"))
    )
    conn.commit()
    conn.close()
    return jsonify({"ok": True, "final_price": promo["final_price"], "discount_applied": promo["valid"]})


@app.route("/api/orders", methods=["GET"])
@vault_required
def list_orders():
    conn = get_db()
    rows = conn.execute("""
        SELECT o.*,
               COALESCE(p.name, o.custom_title, 'Individuāla komplektācija') AS pc_name,
               CASE WHEN o.final_price > 0 THEN o.final_price ELSE COALESCE(p.price, 0) END AS pc_price
        FROM orders o
        LEFT JOIN pcs p ON o.pc_id = p.id
        ORDER BY o.id DESC
    """).fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])


@app.route("/api/orders/<int:order_id>/status", methods=["POST"])
@vault_required
def update_order_status(order_id):
    data = request.get_json(force=True)
    status = data.get("status", "Jauns")
    conn = get_db()
    order = conn.execute("SELECT pc_id FROM orders WHERE id = ?", (order_id,)).fetchone()
    if not order:
        conn.close()
        return jsonify({"error": "Pasūtījums nav atrasts"}), 404

    conn.execute("UPDATE orders SET status = ? WHERE id = ?", (status, order_id))
    if status == "Apstiprināts" and order["pc_id"]:
        conn.execute("UPDATE pcs SET status = 'sold' WHERE id = ?", (order["pc_id"],))
    conn.commit()
    conn.close()
    return jsonify({"ok": True})


@app.route("/api/repairs", methods=["POST"])
def create_repair():
    data = request.get_json(force=True)
    customer_name = data.get("customer_name", "").strip()
    contact = data.get("contact", "").strip()
    device = data.get("device", "").strip()
    service_type = data.get("service_type", "Klātienē").strip()
    problem = data.get("problem", "").strip()
    preferred_time = data.get("preferred_time", "").strip().replace("T", " ")

    if not customer_name or not contact or not device or not problem:
        return jsonify({"error": "Lūdzu aizpildi visus obligātos laukus"}), 400

    conn = get_db()
    while True:
        code = f"DB-{random.randint(1004, 9999)}"
        if not conn.execute("SELECT 1 FROM repairs WHERE code = ?", (code,)).fetchone():
            break

    conn.execute(
        "INSERT INTO repairs (code, customer_name, contact, device, service_type, problem, status, price, tech_note, preferred_time, created_at) VALUES (?, ?, ?, ?, ?, ?, 'Gaida', 0, 'Pieteikums reģistrēts sistēmā.', ?, ?)",
        (code, customer_name, contact, device, service_type, problem, preferred_time, datetime.now().strftime("%Y-%m-%d %H:%M"))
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


@app.route("/api/repairs", methods=["GET"])
@vault_required
def list_repairs():
    conn = get_db()
    rows = [dict(r) for r in conn.execute("SELECT * FROM repairs ORDER BY id DESC").fetchall()]
    conn.close()
    return jsonify(rows)


@app.route("/api/repairs/<int:repair_id>", methods=["POST"])
@vault_required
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
@vault_required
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


@app.route("/api/vault/analytics", methods=["GET"])
@vault_required
def vault_analytics():
    conn = get_db()
    sold_pcs = conn.execute("SELECT COALESCE(SUM(price), 0) FROM pcs WHERE status = 'sold'").fetchone()[0]
    repair_rev = conn.execute("SELECT COALESCE(SUM(price), 0) FROM repairs WHERE status = 'Gatavs'").fetchone()[0]
    gaida = conn.execute("SELECT COUNT(*) FROM repairs WHERE status = 'Gaida'").fetchone()[0]
    procesa = conn.execute("SELECT COUNT(*) FROM repairs WHERE status = 'Procesā'").fetchone()[0]
    gatavs = conn.execute("SELECT COUNT(*) FROM repairs WHERE status = 'Gatavs'").fetchone()[0]
    ai_count = conn.execute("SELECT COUNT(*) FROM ai_logs").fetchone()[0]
    conn.close()
    return jsonify({
        "store_revenue": round(float(sold_pcs), 2),
        "repair_revenue": round(float(repair_rev), 2),
        "repairs_by_status": {"Gaida": gaida, "Procesā": procesa, "Gatavs": gatavs},
        "ai_queries": ai_count
    })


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


@app.route("/api/vault/status", methods=["GET"])
def vault_status():
    return jsonify({"unlocked": bool(session.get("vault_unlocked"))})


@app.route("/api/vault/login", methods=["POST"])
def vault_login():
    data = request.get_json(force=True)
    if str(data.get("pin", "")).strip() == MASTER_PIN:
        session["vault_unlocked"] = True
        return jsonify({"ok": True})
    return jsonify({"error": "Nepareizs PIN kods"}), 403


@app.route("/api/vault/logout", methods=["POST"])
def vault_logout():
    session.pop("vault_unlocked", None)
    return jsonify({"ok": True})


@app.route("/api/vault/notes", methods=["GET"])
@vault_required
def list_notes():
    q = request.args.get("q", "").strip()
    conn = get_db()
    if q:
        like = f"%{q}%"
        rows = conn.execute(
            "SELECT * FROM vault_notes WHERE title LIKE ? OR symptoms LIKE ? OR solution LIKE ? OR command LIKE ? ORDER BY id DESC",
            (like, like, like, like)
        ).fetchall()
    else:
        rows = conn.execute("SELECT * FROM vault_notes ORDER BY id DESC").fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])


@app.route("/api/vault/notes", methods=["POST"])
@vault_required
def add_note():
    data = request.get_json(force=True)
    title = data.get("title", "").strip()
    category = data.get("category", "Windows").strip()
    symptoms = data.get("symptoms", "").strip()
    solution = data.get("solution", "").strip()
    command = data.get("command", "").strip()

    if not title or not solution:
        return jsonify({"error": "Norādi nosaukumu un risinājumu"}), 400

    conn = get_db()
    conn.execute(
        "INSERT INTO vault_notes (title, category, symptoms, solution, command) VALUES (?, ?, ?, ?, ?)",
        (title, category, symptoms, solution, command)
    )
    conn.commit()
    conn.close()
    return jsonify({"ok": True})


@app.route("/api/vault/notes/<int:note_id>", methods=["DELETE"])
@vault_required
def delete_note(note_id):
    conn = get_db()
    conn.execute("DELETE FROM vault_notes WHERE id = ?", (note_id,))
    conn.commit()
    conn.close()
    return jsonify({"ok": True})


if __name__ == "__main__":
    init_db()
    app.run(debug=True, port=5000)