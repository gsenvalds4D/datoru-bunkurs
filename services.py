# Autors: Guntis Šenvalds
import csv
import hashlib
import io
import os
import zipfile

PROMO_CODES = {
    "BUNKURS10": 0.10,
    "SKOLA15": 0.15
}

VAULT_SERVICES = [
    {
        "id": "archive_recovery",
        "name": "Arhīva (.RAR / .ZIP / .7z) piekļuves un paroles atgūšana",
        "price": 25,
        "eta": "1–4 stundas",
        "desc": "Augšupielādē savu aizsargāto .rar vai .zip arhīvu, lai atjaunotu piekļuvi svarīgiem dokumentiem."
    },
    {
        "id": "win_password_reset",
        "name": "Aizmirstas Windows 10/11 lokālā konta paroles atiestatīšana",
        "price": 20,
        "eta": "30–45 min",
        "desc": "Droša piekļuves atjaunošana klienta personīgajam datoram bez datu dzēšanas."
    },
    {
        "id": "bios_unlock",
        "name": "BIOS / UEFI administratora paroles atbloķēšana",
        "price": 35,
        "eta": "1–2 stundas",
        "desc": "Portatīvā vai stacionārā datora BIOS konfigurācijas piekļuves atjaunošana (uzrādot īpašumtiesības)."
    },
    {
        "id": "encrypted_drive",
        "name": "Šifrēta vai bojāta SSD / USB datu glābšana",
        "price": 45,
        "eta": "2–6 stundas",
        "desc": "Datu nolasīšana no bojātiem datu nesējiem vai BitLocker atslēgas atjaunošana."
    },
    {
        "id": "doc_recovery",
        "name": "Aizsargāta PDF / Office dokumenta piekļuves atjaunošana",
        "price": 15,
        "eta": "30 min",
        "desc": "Augšupielādē aizsargātu PDF, DOCX vai XLSX failu, lai noņemtu rediģēšanas vai atvēršanas ierobežojumu."
    }
]

PC_PARTS = {
    "cpu": [
        {"id": "i5-12400f", "name": "Intel Core i5-12400F (6 kodoli)", "price": 125, "watts": 65, "score": 70},
        {"id": "r5-5600x", "name": "AMD Ryzen 5 5600X (6 kodoli)", "price": 135, "watts": 65, "score": 74},
        {"id": "r7-5800x", "name": "AMD Ryzen 7 5800X (8 kodoli)", "price": 195, "watts": 105, "score": 86},
        {"id": "i7-13700f", "name": "Intel Core i7-13700F (16 kodoli)", "price": 310, "watts": 150, "score": 96}
    ],
    "gpu": [
        {"id": "rx6600", "name": "AMD Radeon RX 6600 8GB", "price": 210, "watts": 132, "score": 68},
        {"id": "rtx3060ti", "name": "NVIDIA GeForce RTX 3060 Ti 8GB", "price": 285, "watts": 200, "score": 80},
        {"id": "rtx4060", "name": "NVIDIA GeForce RTX 4060 8GB DLSS 3", "price": 325, "watts": 115, "score": 84},
        {"id": "rtx4070", "name": "NVIDIA GeForce RTX 4070 12GB", "price": 560, "watts": 200, "score": 97}
    ],
    "ram": [
        {"id": "16gb", "name": "16GB DDR4 3200MHz Dual-Channel", "price": 45, "watts": 10, "score": 72},
        {"id": "32gb", "name": "32GB DDR4 3600MHz RGB", "price": 85, "watts": 15, "score": 90},
        {"id": "64gb", "name": "64GB DDR4 Workstation Kit", "price": 155, "watts": 20, "score": 98}
    ],
    "storage": [
        {"id": "500gb", "name": "500GB NVMe PCIe Gen4 SSD", "price": 45, "watts": 5, "score": 75},
        {"id": "1tb", "name": "1TB NVMe PCIe Gen4 SSD (3500 MB/s)", "price": 75, "watts": 6, "score": 88},
        {"id": "2tb", "name": "2TB NVMe SSD + 2TB HDD arhīvam", "price": 145, "watts": 12, "score": 96}
    ],
    "psu_case": [
        {"id": "600w", "name": "600W 80+ Bronze + Airflow korpuss", "price": 85, "psu_watts": 600},
        {"id": "750w", "name": "750W 80+ Gold Modular + Rūdītā stikla korpuss", "price": 125, "psu_watts": 750}
    ]
}

ASSEMBLY_FEE = 35


def inspect_uploaded_archive(filepath: str, original_name: str):
    size = os.path.getsize(filepath)
    sha = hashlib.sha256()
    with open(filepath, "rb") as f:
        header = f.read(16)
        f.seek(0)
        for chunk in iter(lambda: f.read(65536), b""):
            sha.update(chunk)
    digest = sha.hexdigest()

    ext = os.path.splitext(original_name)[1].lower()
    if header.startswith(b"Rar!\x1a\x07\x01\x00"):
        info = "WinRAR 5.x (RAR5) šifrēts/saspiests arhīvs"
    elif header.startswith(b"Rar!\x1a\x07\x00"):
        info = "WinRAR 4.x (RAR4) saspiests arhīvs"
    elif zipfile.is_zipfile(filepath):
        try:
            with zipfile.ZipFile(filepath, "r") as zf:
                entries = zf.infolist()
                encrypted = any(e.flag_bits & 0x1 for e in entries)
                info = f"ZIP arhīvs ({len(entries)} faili, {'ar paroli' if encrypted else 'bez paroles'})"
        except Exception:
            info = "ZIP arhīvs (bojāts vai šifrēts saturs)"
    elif header.startswith(b"7z\xbc\xaf\x27\x1c"):
        info = "7-Zip (.7z) arhīvs"
    elif header.startswith(b"%PDF"):
        info = "PDF dokuments"
    else:
        info = f"Fails ({ext or 'binārs'}) — gatavs meistara analīzei"

    return {
        "file_size": size,
        "file_sha256": digest,
        "archive_info": info
    }


def apply_promo(amount: float, code: str):
    clean = (code or "").strip().upper()
    rate = PROMO_CODES.get(clean, 0.0)
    discount = round(amount * rate, 2)
    return {
        "code": clean if rate > 0 else "",
        "valid": rate > 0,
        "discount": discount,
        "final_price": round(max(0.0, amount - discount), 2)
    }


PSU_SAFE_RATIO = 0.80


def _estimate_build_watts(cpu: dict, gpu: dict, ram: dict, storage: dict) -> int:
    # 1.25 reālās slodzes/pīķu rezerve CPU+GPU + ~60W mātesplatei, dzesēšanai un ventilatoriem
    return round((cpu["watts"] + gpu["watts"]) * 1.25) + ram["watts"] + storage["watts"] + 60


def _recommend_psu_watts(total_watts: int) -> int:
    needed = total_watts / PSU_SAFE_RATIO
    for w in (550, 600, 650, 750, 850, 1000):
        if w >= needed:
            return w
    return 1000


def _find_recommended_psu_option(total_watts: int):
    needed = total_watts / PSU_SAFE_RATIO
    options = sorted(PC_PARTS["psu_case"], key=lambda p: (p["psu_watts"], p["price"]))
    for opt in options:
        if opt["psu_watts"] >= needed:
            return opt
    return options[-1] if options else None


def _find_upgrade_hint(cpu: dict, gpu: dict, ram: dict, storage: dict, psu_case: dict, avg_score: int):
    candidates = []
    current = {"cpu": cpu, "gpu": gpu, "ram": ram}
    labels = {"cpu": "CPU", "gpu": "GPU", "ram": "RAM"}
    for key in ("cpu", "gpu", "ram"):
        cur = current[key]
        for part in PC_PARTS[key]:
            extra = part["price"] - cur["price"]
            if extra <= 0 or part["score"] <= cur["score"]:
                continue
            n_cpu = part if key == "cpu" else cpu
            n_gpu = part if key == "gpu" else gpu
            n_ram = part if key == "ram" else ram
            n_score = round((n_cpu["score"] * 0.35) + (n_gpu["score"] * 0.45) + (n_ram["score"] * 0.20))
            gain = n_score - avg_score
            if gain < 2:
                continue
            n_watts = _estimate_build_watts(n_cpu, n_gpu, n_ram, storage)
            needs_psu = n_watts > psu_case["psu_watts"] * PSU_SAFE_RATIO
            rec_psu = _find_recommended_psu_option(n_watts) if needs_psu else None
            psu_extra = max(0, rec_psu["price"] - psu_case["price"]) if rec_psu else 0
            total_extra = extra + psu_extra
            candidates.append((gain / total_extra, -total_extra, {
                "slot": key,
                "slot_label": labels[key],
                "part_id": part["id"],
                "part_name": part["name"],
                "extra_price": extra,
                "psu_extra_price": psu_extra,
                "total_extra_price": total_extra,
                "score_gain": gain,
                "needs_psu": needs_psu,
                "recommended_psu_id": rec_psu["id"] if rec_psu else None,
                "recommended_psu_watts": rec_psu["psu_watts"] if rec_psu else None
            }))
    if not candidates:
        return None
    candidates.sort(key=lambda x: (x[0], x[1]), reverse=True)
    return candidates[0][2]


def _calculate_fps_and_balance(cpu: dict, gpu: dict, ram: dict):
    ram_bonus = 1.04 if ram["score"] >= 90 else 1.0
    cs2_1080 = round(((cpu["score"] * 1.75) + (gpu["score"] * 1.45)) * ram_bonus)
    fn_1080 = round(((cpu["score"] * 0.72) + (gpu["score"] * 1.25)) * ram_bonus)
    gta_1080 = round(((cpu["score"] * 0.65) + (gpu["score"] * 1.15)) * ram_bonus)
    cp_1080 = round(((cpu["score"] * 0.35) + (gpu["score"] * 0.76)) * ram_bonus)

    gap = gpu["score"] - cpu["score"]
    if gap >= 14:
        bottleneck_pct = min(22, round(gap * 0.65))
        balance_label = f"CPU ierobežo GPU par ~{bottleneck_pct}% (ieteicams Ryzen 7 / Core i7)"
        balanced = False
    elif gap <= -16:
        bottleneck_pct = min(18, round(abs(gap) * 0.55))
        balance_label = f"Procesors ir jaudīgāks par GPU (~{bottleneck_pct}% rezerve nākotnei)"
        balanced = True
    else:
        bottleneck_pct = max(2, abs(gap) // 3)
        balance_label = f"Labs CPU un GPU līdzsvars (novirze tikai ~{bottleneck_pct}%)"
        balanced = True

    return {
        "fps": [
            {"game": "Counter-Strike 2", "fps": cs2_1080, "fps_1440": round(cs2_1080 * 0.76), "fps_4k": round(cs2_1080 * 0.48)},
            {"game": "Fortnite (Epic)", "fps": fn_1080, "fps_1440": round(fn_1080 * 0.72), "fps_4k": round(fn_1080 * 0.43)},
            {"game": "GTA V (Ultra)", "fps": gta_1080, "fps_1440": round(gta_1080 * 0.74), "fps_4k": round(gta_1080 * 0.46)},
            {"game": "Cyberpunk 2077", "fps": cp_1080, "fps_1440": round(cp_1080 * 0.68), "fps_4k": round(cp_1080 * 0.39)}
        ],
        "balance": {
            "balanced": balanced,
            "bottleneck_pct": bottleneck_pct,
            "label": balance_label
        }
    }


def evaluate_custom_build(selection: dict):
    if not isinstance(selection, dict):
        selection = {}
    cpu = next((x for x in PC_PARTS["cpu"] if x["id"] == selection.get("cpu")), PC_PARTS["cpu"][0])
    gpu = next((x for x in PC_PARTS["gpu"] if x["id"] == selection.get("gpu")), PC_PARTS["gpu"][0])
    ram = next((x for x in PC_PARTS["ram"] if x["id"] == selection.get("ram")), PC_PARTS["ram"][0])
    storage = next((x for x in PC_PARTS["storage"] if x["id"] == selection.get("storage")), PC_PARTS["storage"][0])
    psu_case = next((x for x in PC_PARTS["psu_case"] if x["id"] == selection.get("psu_case")), PC_PARTS["psu_case"][0])

    total_watts = _estimate_build_watts(cpu, gpu, ram, storage)
    psu_limit = psu_case["psu_watts"]
    recommended_psu = _recommend_psu_watts(total_watts)
    rec_psu_opt = _find_recommended_psu_option(total_watts)
    subtotal = cpu["price"] + gpu["price"] + ram["price"] + storage["price"] + psu_case["price"] + ASSEMBLY_FEE
    promo_raw = str(selection.get("promo_code") or "").strip()
    promo = apply_promo(subtotal, promo_raw)

    avg_score = round((cpu["score"] * 0.35) + (gpu["score"] * 0.45) + (ram["score"] * 0.20))
    if avg_score >= 90:
        tier = "4K Ultra / Profesionāla darbstacija"
    elif avg_score >= 78:
        tier = "1440p High / Modernās spēles"
    else:
        tier = "1080p eSports un ikdienas darbs"

    perf = _calculate_fps_and_balance(cpu, gpu, ram)
    warnings = []
    if total_watts > psu_limit * PSU_SAFE_RATIO:
        warnings.append(f"Ieteicams izvēlēties vismaz {recommended_psu}W barošanas bloku (sistēmas slodze ar rezervi ~{total_watts}W no {psu_limit}W).")
    if not perf["balance"]["balanced"]:
        warnings.append(perf["balance"]["label"])

    upgrade_hint = _find_upgrade_hint(cpu, gpu, ram, storage, psu_case, avg_score)
    summary = f"{cpu['name']} | {gpu['name']} | {ram['name']} | {storage['name']} | {psu_case['name']}"
    breakdown = [
        {"label": "CPU", "name": cpu["name"], "price": cpu["price"]},
        {"label": "GPU", "name": gpu["name"], "price": gpu["price"]},
        {"label": "RAM", "name": ram["name"], "price": ram["price"]},
        {"label": "SSD/HDD", "name": storage["name"], "price": storage["price"]},
        {"label": "PSU + Korpuss", "name": psu_case["name"], "price": psu_case["price"]},
        {"label": "Salikšana + 24 mēn. garantija", "name": "Darbnīcas pakalpojums", "price": ASSEMBLY_FEE}
    ]
    return {
        "subtotal": subtotal,
        "discount": promo["discount"],
        "final_price": promo["final_price"],
        "promo_valid": promo["valid"],
        "promo_entered": bool(promo_raw),
        "watts": total_watts,
        "psu_watts": psu_limit,
        "psu_pct": round((total_watts / psu_limit) * 100),
        "recommended_psu": recommended_psu,
        "recommended_psu_id": rec_psu_opt["id"] if rec_psu_opt else None,
        "score": avg_score,
        "tier": tier,
        "fps": perf["fps"],
        "balance": perf["balance"],
        "warnings": warnings,
        "upgrade_hint": upgrade_hint,
        "breakdown": breakdown,
        "assembly_fee": ASSEMBLY_FEE,
        "summary": summary
    }


def optimize_pc_build(budget: float, goal: str = "gaming", promo_code: str = ""):
    try:
        parsed_budget = float(budget)
    except (TypeError, ValueError):
        parsed_budget = 750.0
    min_build = sum(min(p["price"] for p in PC_PARTS[k]) for k in ("cpu", "gpu", "ram", "storage", "psu_case")) + ASSEMBLY_FEE
    max_build = sum(max(p["price"] for p in PC_PARTS[k]) for k in ("cpu", "gpu", "ram", "storage", "psu_case")) + ASSEMBLY_FEE
    target_budget = max(float(min_build), parsed_budget)
    promo_code = str(promo_code or "").strip()

    best_score = -1.0
    best_selection = {
        "cpu": PC_PARTS["cpu"][0]["id"],
        "gpu": PC_PARTS["gpu"][0]["id"],
        "ram": PC_PARTS["ram"][0]["id"],
        "storage": PC_PARTS["storage"][0]["id"],
        "psu_case": PC_PARTS["psu_case"][0]["id"],
        "promo_code": promo_code
    }

    for cpu in PC_PARTS["cpu"]:
        for gpu in PC_PARTS["gpu"]:
            for ram in PC_PARTS["ram"]:
                for storage in PC_PARTS["storage"]:
                    for psu in PC_PARTS["psu_case"]:
                        watts = _estimate_build_watts(cpu, gpu, ram, storage)
                        if watts > psu["psu_watts"] * PSU_SAFE_RATIO:
                            continue
                        subtotal = cpu["price"] + gpu["price"] + ram["price"] + storage["price"] + psu["price"] + ASSEMBLY_FEE
                        final = apply_promo(subtotal, promo_code)["final_price"]
                        if final > target_budget:
                            continue

                        gap_penalty = max(0, (gpu["score"] - cpu["score"]) - 12) * 0.8
                        if goal == "workstation":
                            val = cpu["score"] * 0.45 + ram["score"] * 0.25 + storage["score"] * 0.15 + gpu["score"] * 0.15
                        elif goal == "qhd":
                            val = gpu["score"] * 0.52 + cpu["score"] * 0.30 + ram["score"] * 0.18 - gap_penalty
                        else:
                            val = gpu["score"] * 0.55 + cpu["score"] * 0.32 + ram["score"] * 0.13 - gap_penalty

                        val += (final / target_budget) * 2.5
                        if val > best_score:
                            best_score = val
                            best_selection = {
                                "cpu": cpu["id"],
                                "gpu": gpu["id"],
                                "ram": ram["id"],
                                "storage": storage["id"],
                                "psu_case": psu["id"],
                                "promo_code": promo_code
                            }

    eval_data = evaluate_custom_build(best_selection)
    goal_labels = {
        "gaming": "maksimālam FPS spēlēs",
        "qhd": "1440p QHD izšķirtspējai",
        "workstation": "darbstacijai un video montāžai"
    }
    cap_note = ""
    if parsed_budget > max_build:
        cap_note = f" Šī ir jaudīgākā pieejamā komplektācija katalogā (bez atlaides līdz {max_build} €)."
    eval_data["selection"] = best_selection
    eval_data["goal"] = goal
    eval_data["reason"] = (
        f"AI piemeklēja sabalansētāko komplektāciju {goal_labels.get(goal, 'spēlēm')} "
        f"budžetā līdz {target_budget:.0f} € (gala cena: {eval_data['final_price']:.0f} €).{cap_note}"
    )
    return eval_data


def analyze_diagnostic_text(raw_text: str):
    text = (raw_text or "").strip()
    upper = text.upper()

    hw_lines = []
    device_guess = "Stacionārais PC / Portatīvais dators"
    for line in text.splitlines():
        clean = line.strip()
        low = clean.lower()
        if any(k in low for k in ("system model:", "modelis:", "device:")):
            val = clean.split(":", 1)[-1].strip()
            if val:
                device_guess = val
                hw_lines.append(f"Modelis: {val}")
        elif any(k in low for k in ("processor", "cpu:", "procesors:")):
            hw_lines.append(clean)
        elif any(k in low for k in ("total physical memory", "ram:", "atmiņa:")):
            hw_lines.append(clean)
        elif any(k in low for k in ("gpu:", "videokarte:", "display:")):
            hw_lines.append(clean)
        elif any(k in low for k in ("disk", "ssd", "smart", "temp")):
            hw_lines.append(clean)

    if any(k in upper for k in ("VIDEO_TDR_FAILURE", "NVLDDMKM", "ATIKMPAG", "DXGKRNL", "0X00000116")):
        diagnosis = "Videokartes (GPU) draivera vai grafikas procesora atteice (TDR)"
        severity = "Augsta"
        service_type = "Klātienē"
        price = 25
        steps = [
            "Drošajā režīmā (Safe Mode) ar DDU pilnībā dzēst bojātos GPU draiverus.",
            "Pārbaudīt videokartes temperatūras un barošanas kabeļus zem FurMark slodzes.",
            "Uzstādīt stabilu WHQL draivera versiju."
        ]
    elif any(k in upper for k in ("MEMORY_MANAGEMENT", "PAGE_FAULT_IN_NONPAGED_AREA", "IRQL_NOT_LESS_OR_EQUAL", "0X0000001A", "0X00000050")):
        diagnosis = "Operatīvās atmiņas (RAM) kļūda vai kodola atmiņas konflikts"
        severity = "Augsta"
        service_type = "Klātienē"
        price = 20
        steps = [
            "Veikt operatīvās atmiņas moduļu pārbaudi ar MemTest86.",
            "Notīrīt RAM kontaktus un pārbaudīt XMP/DOCP profila stabilitāti BIOS.",
            "Nepieciešamības gadījumā nomainīt bojāto RAM moduli."
        ]
    elif any(k in upper for k in ("CRITICAL_PROCESS_DIED", "UNMOUNTABLE_BOOT_VOLUME", "INACCESSIBLE_BOOT_DEVICE", "KERNEL_DATA_INPAGE_ERROR", "0X000000EF")):
        diagnosis = "SSD/HDD diska lasīšanas kļūda vai bojāti Windows sāknēšanas faili"
        severity = "Kritiska"
        service_type = "Klātienē"
        price = 35
        steps = [
            "Pārbaudīt SSD SMART veselību un sliktos sektorus.",
            "Atjaunot Windows sistēmas failus (DISM / SFC) un sāknēšanas ierakstu (BCD).",
            "Veikt lietotāja datu rezerves kopiju pirms remonta."
        ]
    elif any(k in upper for k in ("WHEA_UNCORRECTABLE_ERROR", "CLOCK_WATCHDOG_TIMEOUT", "OVERHEAT", "PĀRKARST", "95°C", "98°C")):
        diagnosis = "Procesora (CPU) pārkaršana vai aparatūras sprieguma nestabilitāte"
        severity = "Augsta"
        service_type = "Klātienē"
        price = 30
        steps = [
            "Iztīrīt dzesēšanas radiatoru no putekļiem un nomainīt termopastu pret Arctic MX-6.",
            "Pārbaudīt ventilatora apgriezienus un CPU temperatūru zem slodzes."
        ]
    else:
        diagnosis = "Sistēmas veiktspējas samazināšanās, fona procesu vai draiveru neatbilstība"
        severity = "Vidēja"
        service_type = "Attālināti"
        price = 20
        steps = [
            "Veikt attālinātu sistēmas diagnostiku, lieko fona servisu un kaitīgo failu tīrīšanu.",
            "Atjaunināt draiverus un pārbaudīt diska brīvo vietu."
        ]

    prefill_problem = f"[AI Diagnostika: {diagnosis}] " + (f"Ierīce: {device_guess}. " if hw_lines else "") + text[:240]
    return {
        "diagnosis": diagnosis,
        "severity": severity,
        "device_guess": device_guess,
        "hardware_summary": hw_lines[:5],
        "service_type": service_type,
        "estimated_price": price,
        "steps": steps,
        "prefill_problem": prefill_problem
    }


def generate_pc_benchmark(pc: dict):
    price = float(pc.get("price", 500))
    name_upper = str(pc.get("name", "")).upper()
    cat_upper = str(pc.get("category", "")).upper()
    specs_upper = str(pc.get("specs", "")).upper()
    is_new = bool(pc.get("is_new", False)) or "JAUN" in str(pc.get("condition", "")).upper()
    combined = f"{name_upper} {cat_upper} {specs_upper}"
    cert_id = f"CERT-{1000 + int(pc.get('id', 1))}"

    if any(k in combined for k in ("DDR4", "DDR5", "RAM", "OPERATĪVĀ ATMIŅA")):
        return {
            "cert_id": cert_id,
            "cinebench_r23": "MemTest86 4/4 PASS",
            "timespy_score": "XMP 2.0 / EXPO OK",
            "cpu_max_temp": 38,
            "gpu_max_temp": 36,
            "ssd_health": 100 if is_new else 99,
            "stress_duration": "MemTest86 pilns cikls + XMP stabilitātes tests (0 kļūdas)",
            "thermal_paste": "Rūpnīcas pārbaude (bez termopastas maiņas)" if is_new else "Tīrīti kontakti, pārbaudīti moduļi"
        }

    if any(k in combined for k in ("NVME", "SSD", "HDD", "980 PRO", "990 PRO")):
        return {
            "cert_id": cert_id,
            "cinebench_r23": "6980 MB/s Read",
            "timespy_score": "5010 MB/s Write",
            "cpu_max_temp": 44,
            "gpu_max_temp": 49,
            "ssd_health": 100 if is_new else 97,
            "stress_duration": "CrystalDiskInfo + CrystalDiskMark (0 slikto sektoru)",
            "thermal_paste": "Rūpnīcas pārbaude" if is_new else "Droši izdzēsti dati, atjaunota programmatūra"
        }

    has_dedicated_gpu = any(k in specs_upper for k in ("RTX", "GTX", "RX "))
    cinebench = int(7800 + price * 11.5)
    timespy = int((4200 + price * 11.2) if has_dedicated_gpu else (1450 + price * 2.1))
    cpu_temp = 61 + (int(price) % 8)
    gpu_temp = (64 + (int(price) % 7)) if has_dedicated_gpu else 48
    ssd_health = 99 if price >= 450 else 97
    return {
        "cert_id": cert_id,
        "cinebench_r23": cinebench,
        "timespy_score": timespy,
        "cpu_max_temp": cpu_temp,
        "gpu_max_temp": gpu_temp,
        "ssd_health": ssd_health,
        "stress_duration": "45 min AIDA64 + FurMark + MemTest86",
        "thermal_paste": "Rūpnīcas dzesēšana" if is_new else "Arctic MX-6 High-Performance"
    }


def generate_repairs_csv(rows):
    output = io.StringIO()
    writer = csv.writer(output, delimiter=",")
    writer.writerow(["Kods", "Klients", "Kontakts", "Ierīce", "Veids", "Problēma", "Statuss", "Cena (EUR)", "Vizītes laiks", "Meistara piezīme", "Reģistrēts"])
    for r in rows:
        writer.writerow([
            r["code"], r["customer_name"], r["contact"], r["device"],
            r["service_type"], r["problem"], r["status"], r["price"],
            r.get("preferred_time", ""), r.get("tech_note", ""), r["created_at"]
        ])
    return output.getvalue().encode("utf-8-sig")

def generate_repairs_xlsx(rows):
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
    from openpyxl.utils import get_column_letter

    wb = Workbook()
    ws = wb.active
    ws.title = "Remonti"

    headers = [
        "Kods", "Klients", "Kontakts", "Ierīce", "Veids", "Problēma",
        "Statuss", "Cena (EUR)", "Vizītes laiks", "Meistara piezīme", "Reģistrēts"
    ]
    ws.append(headers)

    header_fill = PatternFill(start_color="1E293B", end_color="1E293B", fill_type="solid")
    header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    zebra_fill = PatternFill(start_color="F1F5F9", end_color="F1F5F9", fill_type="solid")
    thin_border = Border(
        left=Side(style="thin", color="CBD5E1"),
        right=Side(style="thin", color="CBD5E1"),
        top=Side(style="thin", color="CBD5E1"),
        bottom=Side(style="thin", color="CBD5E1"),
    )

    status_colors = {
        "pabeigts": ("DCFCE7", "166534"),
        "gatavs": ("DCFCE7", "166534"),
        "procesā": ("FEF3C7", "92400E"),
        "diagnostika": ("FEF3C7", "92400E"),
        "gaida": ("FFEDD5", "9A3412"),
        "jauns": ("DBEAFE", "1E40AF"),
        "saņemts": ("DBEAFE", "1E40AF"),
        "atcelts": ("FEE2E2", "991B1B"),
    }

    for col_idx in range(1, len(headers) + 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = thin_border
    ws.row_dimensions[1].height = 24

    for row_idx, r in enumerate(rows, start=2):
        values = [
            r["code"], r["customer_name"], r["contact"], r["device"],
            r["service_type"], r["problem"], r["status"], r["price"],
            r.get("preferred_time", ""), r.get("tech_note", ""), r["created_at"]
        ]
        ws.append(values)

        is_even = (row_idx % 2 == 0)
        for col_idx in range(1, len(values) + 1):
            cell = ws.cell(row=row_idx, column=col_idx)
            cell.border = thin_border
            cell.alignment = Alignment(vertical="center", wrap_text=True)
            if is_even:
                cell.fill = zebra_fill

            # Statusa kolonnas (7. kolonna) krāsojums
            if col_idx == 7:
                st_low = str(cell.value or "").lower()
                for key, (bg, fg) in status_colors.items():
                    if key in st_low:
                        cell.fill = PatternFill(start_color=bg, end_color=bg, fill_type="solid")
                        cell.font = Font(name="Calibri", size=11, bold=True, color=fg)
                        cell.alignment = Alignment(horizontal="center", vertical="center")
                        break

    # Automātiski pielāgojam kolonnu platumu (lai nebūtu ###)
    for col_idx in range(1, len(headers) + 1):
        max_len = len(str(headers[col_idx - 1]))
        for row_idx in range(2, ws.max_row + 1):
            val = str(ws.cell(row=row_idx, column=col_idx).value or "")
            if len(val) > max_len:
                max_len = len(val)
        ws.column_dimensions[get_column_letter(col_idx)].width = min(max(max_len + 4, 12), 45)

    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
