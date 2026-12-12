import json
import os
import re
import urllib.request
from datetime import datetime
from database import get_db


def _optional_gemini_reply(prompt: str, context_text: str):
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        return None
    try:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={api_key}"
        payload = {
            "contents": [{
                "parts": [{
                    "text": (
                        "Tu esi 'Bunkurs AI' — datoru veikala un servisa 'Datoru Bunkurs' asistents latviešu valodā. "
                        "Atbildi īsi, draudzīgi un profesionāli, balstoties uz šiem aktuālajiem darbnīcas datiem:\n"
                        f"{context_text}\n\nLietotāja jautājums: {prompt}"
                    )
                }]
            }]
        }
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST"
        )
        with urllib.request.urlopen(req, timeout=6) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return data["candidates"][0]["content"]["parts"][0]["text"].strip()
    except Exception:
        return None


def _save_log(user_message: str, intent: str, ai_reply: str):
    try:
        conn = get_db()
        conn.execute(
            "INSERT INTO ai_logs (user_message, intent, ai_reply, created_at) VALUES (?, ?, ?, ?)",
            (user_message[:300], intent, ai_reply[:1000], datetime.now().strftime("%Y-%m-%d %H:%M"))
        )
        conn.commit()
        conn.close()
    except Exception:
        pass


def ask_bunkurs_ai(message: str, vault_unlocked: bool = False):
    raw = (message or "").strip()
    if not raw:
        return {
            "reply": "Sveiks! Es esmu Bunkurs AI. Pajautā man par datoru izvēli, budžetu, datora problēmām vai remonta kodu (piem., DB-1001).",
            "intent": "greeting",
            "cards": [],
            "actions": []
        }

    text = raw.lower()
    conn = get_db()
    cards = []
    actions = []
    intent = "general"

    # 1. Remonta koda pārbaude (piem., DB-1001)
    code_match = re.search(r"\bdb-\d{4}\b", text)
    if code_match:
        code = code_match.group(0).upper()
        repair = conn.execute(
            "SELECT code, device, service_type, status, price, tech_note FROM repairs WHERE code = ?",
            (code,)
        ).fetchone()
        conn.close()
        intent = "track_repair"
        if repair:
            reply = (
                f"Atradu remonta pieteikumu {repair['code']} ({repair['device']}, {repair['service_type']}).\n"
                f"Pašreizējais statuss: {repair['status']} | Aprēķinātā cena: {repair['price']} €.\n"
                f"Meistara atzīme: {repair['tech_note'] or 'Darbs ir rindā pie meistara.'}"
            )
            actions.append({"type": "tab", "tab": "repair", "label": "Atvērt remonta sadaļu"})
        else:
            reply = f"Remonta kods {code} sistēmā nav atrasts. Pārbaudi, vai cipari ir pareizi, vai piesaki jaunu remontu."
            actions.append({"type": "tab", "tab": "repair", "label": "Pieteikt remontu"})
        _save_log(raw, intent, reply)
        return {"reply": reply, "intent": intent, "cards": cards, "actions": actions}

    # 2. Meistara Seifa Copilot režīms (ja seifs ir atslēgts un jautājums ir tehnisks)
    if vault_unlocked and any(k in text for k in ["komand", "bsod", "ddu", "dns", "tīkl", "tikl", "glāb", "glab", "seif", "risināj", "risinaj"]):
        notes = conn.execute("SELECT title, category, solution, command FROM vault_notes").fetchall()
        conn.close()
        intent = "vault_copilot"
        matched = [
            n for n in notes
            if any(word in (n["title"] + " " + n["category"] + " " + n["solution"]).lower() for word in text.split() if len(word) > 2)
        ] or notes[:2]
        lines = ["Meistara Copilot atrada šādus tehniskos risinājumus zināšanu bāzē:"]
        for n in matched[:2]:
            lines.append(f" {n['title']}: {n['solution']}")
            if n["command"]:
                actions.append({"type": "copy", "text": n["command"], "label": f"Kopēt: {n['command'][:28]}..."})
        reply = "\n".join(lines)
        _save_log(raw, intent, reply)
        return {"reply": reply, "intent": intent, "cards": cards, "actions": actions}

    # 3. Datoru piemeklēšana pēc budžeta vai pielietojuma
    pc_keywords = ["dator", "pc", "spēl", "spel", "gaming", "darb", "portatīv", "portativ", "montāž", "montaz", "iesaki", "pirkt", "budžet", "budzet", "rtx", "ryzen"]
    if any(k in text for k in pc_keywords) and not any(k in text for k in ["karst", "lēn", "len", "vīrus", "virus", "remont", "salūz"]):
        intent = "pc_recommendation"
        clean_for_budget = re.sub(r"\bdb-\d+\b", "", text)
        budget_match = re.search(r"\b(\d{3,4})\b", clean_for_budget)
        max_budget = int(budget_match.group(1)) if budget_match else None

        category = None
        if any(k in text for k in ["spēl", "spel", "gaming", "cs2", "fortnite", "rtx"]):
            category = "Spēlēm"
        elif any(k in text for k in ["darb", "skol", "biroj", "portatīv", "portativ", "thinkpad", "dell"]):
            category = "Darbam"
        elif any(k in text for k in ["4k", "montāž", "montaz", "3d", "darbstacij"]):
            category = "Darbstacija"

        sql = "SELECT id, name, category, specs, price, warranty FROM pcs WHERE status = 'available'"
        params = []
        if category:
            sql += " AND category = ?"
            params.append(category)
        if max_budget:
            sql += " AND price <= ?"
            params.append(max_budget)
        sql += " ORDER BY price DESC LIMIT 3"

        pcs = [dict(r) for r in conn.execute(sql, params).fetchall()]
        if not pcs:
            pcs = [dict(r) for r in conn.execute(
                "SELECT id, name, category, specs, price, warranty FROM pcs WHERE status = 'available' ORDER BY price ASC LIMIT 2"
            ).fetchall()]
            prefix = f"Precīzi pēc visiem kritērijiem neatradu, bet lūk tuvākie pieejamie datori mūsu noliktavā:"
        else:
            budget_txt = f" līdz {max_budget} €" if max_budget else ""
            cat_txt = f" kategorijā '{category}'" if category else ""
            prefix = f"Pēc tavām vēlmēm{cat_txt}{budget_txt} iesaku šos pārbaudītos datorus:"

        conn.close()
        for p in pcs:
            cards.append({
                "id": p["id"],
                "name": p["name"],
                "price": p["price"],
                "specs": p["specs"],
                "warranty": p["warranty"]
            })
        actions.append({"type": "tab", "tab": "builder", "label": "Atvērt PC Konfiguratoru"})
        reply = f"{prefix}\nVisiem datoriem ir iekļauta garantija un stresa testi. Ar kodu BUNKURS10 saņemsi papildu 10% atlaidi!"

        llm_reply = _optional_gemini_reply(raw, reply + "\n" + json.dumps(cards, ensure_ascii=False))
        final_reply = llm_reply or reply
        _save_log(raw, intent, final_reply)
        return {"reply": final_reply, "intent": intent, "cards": cards, "actions": actions}

    # 4. Simptomu un bojājumu diagnostika
    if any(k in text for k in ["karst", "pārkarst", "parkarst", "ventilator", "troksn", "putekļ", "termopast", "izslēdzas", "izsledzas"]):
        conn.close()
        intent = "diag_overheat"
        reply = (
            "Diagnoze: visdrīzāk ir aizsērējusi dzesēšanas sistēma vai izžuvusi termopasta (termālā droselēšana).\n"
            "Ieteicamais darbs: Putekļu tīrīšana un termopastas maiņa (30 €, ~60 min darbnīcā)."
        )
        actions.append({
            "type": "prefill_repair",
            "service_type": "Klātienē",
            "problem": "Dators pārkarst un skaļi darbojas ventilatori — nepieciešama tīrīšana un termopastas maiņa.",
            "label": "Pieteikt tīrīšanu (30 €)"
        })
        _save_log(raw, intent, reply)
        return {"reply": reply, "intent": intent, "cards": cards, "actions": actions}

    if any(k in text for k in ["lēn", "len", "bremz", "vīrus", "virus", "reklām", "windows", "ssd", "attālināt", "attalinat"]):
        conn.close()
        intent = "diag_performance"
        reply = (
            "Diagnoze: sistēmu bremzē fona procesi, vīrusi vai novecojis disks.\n"
            " Attālinātā sistēmas paātrināšana un tīrīšana: 20 € (~40 min caur AnyDesk).\n"
            " Windows 10/11 tīra uzstādīšana un draiveri: 35 €."
        )
        actions.append({
            "type": "prefill_repair",
            "service_type": "Attālināti",
            "problem": "Dators darbojas lēni — nepieciešama sistēmas optimizācija un pārbaude.",
            "label": "Pieteikt attālināto palīdzību (20 €)"
        })
        actions.append({"type": "tab", "tab": "calc", "label": "Atvērt cenu kalkulatoru"})
        _save_log(raw, intent, reply)
        return {"reply": reply, "intent": intent, "cards": cards, "actions": actions}

    if any(k in text for k in ["zil", "bsod", "ekrān", "ekran", "neieslēdz", "neiesledz", "melns", "kļūd", "klud", "salūz"]):
        conn.close()
        intent = "diag_hardware"
        reply = (
            "Diagnoze: iespējams operatīvās atmiņas (RAM), SSD diska vai sistēmas failu bojājums.\n"
            "Iesaku sākt ar pilnu aparatūras diagnostiku un defektāciju (15 €, ~30 min)."
        )
        actions.append({
            "type": "prefill_repair",
            "service_type": "Klātienē",
            "problem": "Dators neieslēdzas korekti / parādās kļūdas ekrānā — nepieciešama diagnostika.",
            "label": "Pieteikt diagnostiku (15 €)"
        })
        _save_log(raw, intent, reply)
        return {"reply": reply, "intent": intent, "cards": cards, "actions": actions}

    # 5. Atlaižu kodi un vispārīga palīdzība
    if any(k in text for k in ["atlaid", "promo", "kods", "lētāk", "letāk", "cena", "cenrād"]):
        conn.close()
        intent = "promo_info"
        reply = (
            "Aktīvie atlaižu kodi Datoru Bunkurā:\n"
            " BUNKURS10 — 10% atlaide gatavajiem un konfigurētajiem datoriem\n"
            " SKOLA15 — 15% atlaide skolēniem un studentiem\n"
            "Remonta diagnostika sākas no 15 €, bet attālinātā palīdzība — no 20 €."
        )
        actions.append({"type": "copy", "text": "BUNKURS10", "label": "Kopēt BUNKURS10"})
        actions.append({"type": "tab", "tab": "calc", "label": "Skatīt izmaksu kalkulatoru"})
        _save_log(raw, intent, reply)
        return {"reply": reply, "intent": intent, "cards": cards, "actions": actions}

    conn.close()
    reply = (
        "Es varu palīdzēt ar 4 lietām:\n"
        "1. Ieteikt datoru (uzraksti, piemēram: 'Iesaki datoru spēlēm līdz 700 €')\n"
        "2. Noteikt datora kļūmi (piemēram: 'Dators pārkarst' vai 'Lēns Windows')\n"
        "3. Pārbaudīt remonta statusu (ieraksti kodu, piemēram: 'DB-1001')\n"
        "4. Iedot atlaižu kodu pasūtījumam."
    )
    llm_reply = _optional_gemini_reply(raw, reply)
    final_reply = llm_reply or reply
    _save_log(raw, "fallback", final_reply)
    return {"reply": final_reply, "intent": "fallback", "cards": cards, "actions": actions}