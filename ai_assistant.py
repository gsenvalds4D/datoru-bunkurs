# Autors: Guntis Šenvalds
import re
from datetime import datetime
from database import get_db


def _log_interaction(user_msg: str, intent: str, reply: str):
    try:
        conn = get_db()
        conn.execute(
            "INSERT INTO ai_logs (user_message, intent, ai_reply, created_at) VALUES (?, ?, ?, ?)",
            (user_msg[:400], intent, reply[:1000], datetime.now().strftime("%Y-%m-%d %H:%M"))
        )
        conn.commit()
        conn.close()
    except Exception:
        pass


def ask_bunkurs_ai(message: str, vault_unlocked: bool = False):
    text = (message or "").strip()
    lower = text.lower()
    if not text:
        return {"reply": "Uzraksti jautājumu par datoru izvēli, komplektāciju vai remonta kodu!", "intent": "empty", "cards": [], "actions": []}

    conn = get_db()

    # 1. Remonta koda pārbaude (piem. DB-1001)
    code_match = re.search(r"\bDB-\d{4}\b", text.upper())
    if code_match:
        code = code_match.group(0)
        row = conn.execute("SELECT * FROM repairs WHERE code = ?", (code,)).fetchone()
        conn.close()
        if row:
            reply = (
                f"Remonta pieteikums **{row['code']}** ({row['device']} — {row['service_type']}):\n"
                f" Statuss: **{row['status']}**\n"
                f" Aprēķinātā cena: **{row['price']} €**\n"
                f" Meistara piezīme: {row['tech_note'] or 'Gaida diagnostiku.'}"
            )
            actions = [{"label": f"Atvērt pieņemšanas aktu ({code})", "type": "url", "url": f"/receipt/{code}"}]
            _log_interaction(text, "track_repair", reply)
            return {"reply": reply, "intent": "track_repair", "cards": [], "actions": actions}
        reply = f"Kods **{code}** sistēmā netika atrasts. Pārbaudi ciparus vai piesaki jaunu remontu sadaļā 'Remonts & Attālināti'."
        _log_interaction(text, "track_repair_not_found", reply)
        return {"reply": reply, "intent": "track_repair_not_found", "cards": [], "actions": [{"label": "Pieteikt remontu", "type": "tab", "tab": "repair"}]}

    # 2. Meistara Copilot pārskats, ja seifs ir atslēgts
    if vault_unlocked and any(k in lower for k in ("pārskats", "ieņēmumi", "seifs", "darbi", "statistika", "atskaite")):
        orders_cnt = conn.execute("SELECT COUNT(*) FROM orders WHERE status = 'Jauns'").fetchone()[0]
        repairs_cnt = conn.execute("SELECT COUNT(*) FROM repairs WHERE status != 'Gatavs'").fetchone()[0]
        sold_sum = conn.execute("SELECT COALESCE(SUM(price), 0) FROM pcs WHERE status = 'sold'").fetchone()[0]
        conn.close()
        reply = (
            f"Meistara Seifa kopsavilkums:\n"
            f" Jaunie pircēju pasūtījumi: **{orders_cnt}**\n"
            f" Aktīvie remonta darbi (Gaida/Procesā): **{repairs_cnt}**\n"
            f" Pārdoto datoru apgrozījums: **{sold_sum:.0f} €**"
        )
        _log_interaction(text, "vault_copilot", reply)
        return {"reply": reply, "intent": "vault_copilot", "cards": [], "actions": [{"label": "Atvērt Meistara Seifu", "type": "tab", "tab": "vault"}]}

    # 3. Atlaižu kodi
    if any(k in lower for k in ("atlaide", "atlaižu", "kods", "promo", "kupons")):
        conn.close()
        reply = (
            "Aktīvie Datoru Bunkurs atlaižu kodi gan veikala datoriem, gan PC Konfiguratoram:\n"
            " **BUNKURS10** — 10% atlaide jebkuram datoram\n"
            " **SKOLA15** — 15% atlaide skolēniem un studentiem"
        )
        _log_interaction(text, "promo_info", reply)
        return {"reply": reply, "intent": "promo_info", "cards": [], "actions": [{"label": "Kopēt BUNKURS10", "type": "copy", "text": "BUNKURS10"}]}

    # 4. Individuālās komplektācijas un FPS jautājumi
    if any(k in lower for k in ("konfigur", "salikt", "komplekt", "fps", "bottleneck")):
        conn.close()
        reply = (
            "PC Konfiguratorā vari izvēlēties CPU, GPU, RAM un SSD — sistēma automātiski aprēķinās:\n"
            " Prognozēto **FPS** 1080p un 1440p izšķirtspējā (*CS2*, *Fortnite*, *GTA V*, *Cyberpunk 2077*)\n"
            " CPU/GPU līdzsvaru (*Bottleneck* %) un barošanas bloka rezervi."
        )
        _log_interaction(text, "configurator_help", reply)
        return {"reply": reply, "intent": "configurator_help", "cards": [], "actions": [{"label": "Atvērt PC Konfiguratoru", "type": "tab", "tab": "builder"}]}

    # 5. Datoru piemeklēšana pēc budžeta un pielietojuma
    if any(k in lower for k in ("dator", "iesaki", "spēl", "darb", "budžet", "eur", "€", "rtx", "ryzen", "intel")):
        nums = [int(n) for n in re.findall(r"\b(\d{3,4})\b", lower)]
        max_budget = max(nums) if nums else 1500
        cat_filter = None
        if "spēl" in lower or "gaming" in lower or "rtx" in lower:
            cat_filter = "Spēlēm"
        elif "darb" in lower or "biroj" in lower or "skol" in lower:
            cat_filter = "Darbam"
        elif "montāž" in lower or "darbstacij" in lower or "3d" in lower:
            cat_filter = "Darbstacija"

        sql = "SELECT id, name, category, specs, price FROM pcs WHERE status = 'available' AND price <= ?"
        params = [max_budget]
        if cat_filter:
            sql += " AND category = ?"
            params.append(cat_filter)
        sql += " ORDER BY price DESC LIMIT 3"
        rows = [dict(r) for r in conn.execute(sql, params).fetchall()]
        if not rows:
            rows = [dict(r) for r in conn.execute("SELECT id, name, category, specs, price FROM pcs WHERE status = 'available' ORDER BY price ASC LIMIT 2").fetchall()]
        conn.close()

        reply = f"Atlasīju pieejamos datorus (budžets līdz **{max_budget} €**). Katram vari apskatīt arī stresa testa sertifikātu:"
        _log_interaction(text, "pc_recommendation", reply)
        return {"reply": reply, "intent": "pc_recommendation", "cards": rows, "actions": []}

    # 6. Aparatūras / Windows diagnostika
    if any(k in lower for k in ("karst", "pārkarst", "rūc", "ventilator", "lēn", "vīrus", "zils", "bsod", "ieslē", "remont")):
        conn.close()
        if "karst" in lower or "rūc" in lower:
            reply = (
                "Pārkaršana visbiežāk rodas izžuvušas termopastas un putekļu dēļ radiatorā.\n"
                " Ieteicamais darbs: **Putekļu tīrīšana un termopastas maiņa (30 €, ~60 min)**.\n"
                " Pēc apkopes temperatūra parasti nokrītas par 15–20 °C."
            )
            problem_prefill = "Dators pārkarst un skaļi darbojas ventilatori — nepieciešama tīrīšana un termopastas maiņa."
            srv_type = "Klātienē"
        elif "vīrus" in lower or "lēn" in lower:
            reply = (
                "Lēnu darbību un reklāmprogrammas varam novērst attālināti 30–40 minūtēs.\n"
                " Ieteicamais darbs: **Attālinātā sistēmas paātrināšana (20 €)**."
            )
            problem_prefill = "Dators darbojas lēni — nepieciešama attālinātā sistēmas tīrīšana un optimizācija."
            srv_type = "Attālināti"
        else:
            reply = (
                "Pilna aparatūras un sistēmas diagnostika aizņem ~30 minūtes (**15 €**, un, ja veicam remontu, diagnostika ir bez maksas)."
            )
            problem_prefill = text
            srv_type = "Klātienē"

        actions = [{
            "label": "Pieteikt šo remontu 1 klikšķī",
            "type": "prefill_repair",
            "service_type": srv_type,
            "problem": problem_prefill
        }]
        _log_interaction(text, "diagnostics", reply)
        return {"reply": reply, "intent": "diagnostics", "cards": [], "actions": actions}

    conn.close()
    reply = (
        "Varu tev palīdzēt ar:\n"
        " Datora piemeklēšanu (piem., *'Iesaki datoru spēlēm līdz 700 €'*)\n"
        " Remonta statusa pārbaudi (piem., *'DB-1001'*)\n"
        " Datora kļūmju diagnostiku un atlaižu kodiem."
    )
    _log_interaction(text, "general", reply)
    return {"reply": reply, "intent": "general", "cards": [], "actions": []}