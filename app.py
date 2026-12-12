import json
import os
from functools import wraps
from flask import Flask, jsonify, render_template, request, session
import database

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "datoru_bunkurs_lokala_atslega_2026")
ADMIN_PIN = os.getenv("ADMIN_PIN", "2026").strip()

database.init_db()


def admin_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("is_admin"):
            return jsonify({"error": "Nepieciešama meistara autorizācija!"}), 403
        return fn(*args, **kwargs)
    return wrapper


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/services", methods=["GET"])
def api_services():
    services_path = os.path.join(os.path.dirname(__file__), "data", "services.json")
    if not os.path.exists(services_path):
        return jsonify([])
    with open(services_path, "r", encoding="utf-8") as f:
        return jsonify(json.load(f))


@app.route("/api/pcs", methods=["GET"])
def api_get_pcs():
    category = request.args.get("category", "").strip()
    query = request.args.get("q", "").strip()
    return jsonify(database.list_pcs(category=category, query=query))


@app.route("/api/pcs", methods=["POST"])
@admin_required
def api_add_pc():
    data = request.get_json(silent=True) or {}
    title = data.get("title", "").strip()
    category = data.get("category", "Spēlēm").strip()
    specs = data.get("specs", "").strip()
    condition = data.get("condition", "Lietots, pārbaudīts").strip()
    try:
        price = float(data.get("price", 0))
    except (TypeError, ValueError):
        price = 0
    if not title or not specs or price <= 0:
        return jsonify({"error": "Aizpildi nosaukumu, parametrus un cenu!"}), 400
    pc_id = database.add_pc(title, category, specs, condition, price)
    return jsonify({"id": pc_id})


@app.route("/api/pcs/<int:pc_id>/toggle", methods=["PATCH"])
@admin_required
def api_toggle_pc(pc_id: int):
    if not database.toggle_pc_status(pc_id):
        return jsonify({"error": "Dators nav atrasts."}), 404
    return jsonify({"status": "updated"})


@app.route("/api/pcs/<int:pc_id>", methods=["DELETE"])
@admin_required
def api_delete_pc(pc_id: int):
    if not database.delete_pc(pc_id):
        return jsonify({"error": "Dators nav atrasts."}), 404
    return jsonify({"status": "deleted"})


@app.route("/api/orders", methods=["POST"])
def api_create_order():
    data = request.get_json(silent=True) or {}
    pc_id = int(data.get("pc_id", 0))
    buyer_name = data.get("buyer_name", "").strip()
    buyer_contact = data.get("buyer_contact", "").strip()
    note = data.get("note", "").strip()
    if not pc_id or not buyer_name or not buyer_contact:
        return jsonify({"error": "Norādi savu vārdu un kontaktu!"}), 400
    database.create_order(pc_id, buyer_name, buyer_contact, note)
    return jsonify({"status": "ok"})


@app.route("/api/orders", methods=["GET"])
@admin_required
def api_get_orders():
    return jsonify(database.list_orders())


@app.route("/api/repairs", methods=["POST"])
def api_create_repair():
    data = request.get_json(silent=True) or {}
    client_name = data.get("client_name", "").strip()
    contact = data.get("contact", "").strip()
    device = data.get("device", "").strip()
    service_type = data.get("service_type", "Klātienē").strip()
    problem = data.get("problem", "").strip()
    if not client_name or not contact or not device or not problem:
        return jsonify({"error": "Lūdzu, aizpildi visus obligātos laukus!"}), 400
    ticket_code = database.create_repair(client_name, contact, device, service_type, problem)
    return jsonify({"ticket_code": ticket_code})


@app.route("/api/repairs/track/<ticket_code>", methods=["GET"])
def api_track_repair(ticket_code: str):
    repair = database.find_repair_by_code(ticket_code)
    if not repair:
        return jsonify({"error": "Pasūtījums ar šādu kodu nav atrasts."}), 404
    return jsonify(repair)


@app.route("/api/repairs", methods=["GET"])
@admin_required
def api_list_repairs():
    return jsonify(database.list_repairs())


@app.route("/api/repairs/<int:repair_id>", methods=["PATCH"])
@admin_required
def api_update_repair(repair_id: int):
    data = request.get_json(silent=True) or {}
    status = data.get("status", "Procesā").strip()
    price = float(data.get("estimated_price", 0))
    if not database.update_repair(repair_id, status, price):
        return jsonify({"error": "Remonts nav atrasts."}), 404
    return jsonify({"status": "updated"})


@app.route("/api/vault/status", methods=["GET"])
def api_vault_status():
    return jsonify({"is_admin": bool(session.get("is_admin"))})


@app.route("/api/vault/login", methods=["POST"])
def api_vault_login():
    data = request.get_json(silent=True) or {}
    pin = str(data.get("pin", "")).strip()
    if pin != ADMIN_PIN:
        return jsonify({"error": "Nepareizs meistara PIN kods!"}), 401
    session["is_admin"] = True
    return jsonify({"is_admin": True})


@app.route("/api/vault/logout", methods=["POST"])
def api_vault_logout():
    session.pop("is_admin", None)
    return jsonify({"is_admin": False})


@app.route("/api/vault/notes", methods=["GET"])
@admin_required
def api_get_vault_notes():
    q = request.args.get("q", "").strip()
    return jsonify(database.list_vault_notes(query=q))


@app.route("/api/vault/notes", methods=["POST"])
@admin_required
def api_add_vault_note():
    data = request.get_json(silent=True) or {}
    title = data.get("title", "").strip()
    category = data.get("category", "Diagnostika").strip()
    difficulty = data.get("difficulty", "Vidēja").strip()
    solution = data.get("solution", "").strip()
    commands = data.get("commands", "").strip()
    if not title or not solution:
        return jsonify({"error": "Ievadi nosaukumu un risinājuma aprakstu!"}), 400
    note_id = database.add_vault_note(title, category, difficulty, solution, commands)
    return jsonify({"id": note_id})


@app.route("/api/vault/notes/<int:note_id>", methods=["DELETE"])
@admin_required
def api_delete_vault_note(note_id: int):
    if not database.delete_vault_note(note_id):
        return jsonify({"error": "Ieraksts nav atrasts."}), 404
    return jsonify({"status": "deleted"})


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)