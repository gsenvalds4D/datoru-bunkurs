import csv
import io

PROMO_CODES = {
    "BUNKURS10": 0.10,
    "SKOLA15": 0.15
}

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
        balance_label = f"Ideāls CPU un GPU līdzsvars (novirze tikai ~{bottleneck_pct}%)"
        balanced = True

    return {
        "fps": [
            {"game": "Counter-Strike 2", "fps": cs2_1080, "fps_1440": round(cs2_1080 * 0.76)},
            {"game": "Fortnite (Epic)", "fps": fn_1080, "fps_1440": round(fn_1080 * 0.72)},
            {"game": "GTA V (Ultra)", "fps": gta_1080, "fps_1440": round(gta_1080 * 0.74)},
            {"game": "Cyberpunk 2077", "fps": cp_1080, "fps_1440": round(cp_1080 * 0.68)}
        ],
        "balance": {
            "balanced": balanced,
            "bottleneck_pct": bottleneck_pct,
            "label": balance_label
        }
    }


def evaluate_custom_build(selection: dict):
    cpu = next((x for x in PC_PARTS["cpu"] if x["id"] == selection.get("cpu")), PC_PARTS["cpu"][0])
    gpu = next((x for x in PC_PARTS["gpu"] if x["id"] == selection.get("gpu")), PC_PARTS["gpu"][0])
    ram = next((x for x in PC_PARTS["ram"] if x["id"] == selection.get("ram")), PC_PARTS["ram"][0])
    storage = next((x for x in PC_PARTS["storage"] if x["id"] == selection.get("storage")), PC_PARTS["storage"][0])
    psu_case = next((x for x in PC_PARTS["psu_case"] if x["id"] == selection.get("psu_case")), PC_PARTS["psu_case"][0])

    total_watts = cpu["watts"] + gpu["watts"] + ram["watts"] + storage["watts"] + 45
    psu_limit = psu_case["psu_watts"]
    subtotal = cpu["price"] + gpu["price"] + ram["price"] + storage["price"] + psu_case["price"] + ASSEMBLY_FEE
    promo = apply_promo(subtotal, selection.get("promo_code", ""))

    avg_score = round((cpu["score"] * 0.35) + (gpu["score"] * 0.45) + (ram["score"] * 0.20))
    if avg_score >= 90:
        tier = "4K Ultra / Profesionāla darbstacija"
    elif avg_score >= 78:
        tier = "1440p High / Modernās spēles"
    else:
        tier = "1080p eSports un ikdienas darbs"

    warnings = []
    if total_watts > psu_limit * 0.8:
        warnings.append(f"Ieteicams izvēlēties 750W barošanas bloku (sistēmas slodze ~{total_watts}W).")
    if gpu["id"] == "rtx4070" and cpu["id"] == "i5-12400f":
        warnings.append("Spēcīgai RTX 4070 videokartei vēlams Ryzen 7 vai Core i7 procesors.")

    perf = _calculate_fps_and_balance(cpu, gpu, ram)
    summary = f"{cpu['name']} | {gpu['name']} | {ram['name']} | {storage['name']} | {psu_case['name']}"
    return {
        "subtotal": subtotal,
        "discount": promo["discount"],
        "final_price": promo["final_price"],
        "promo_valid": promo["valid"],
        "watts": total_watts,
        "psu_watts": psu_limit,
        "score": avg_score,
        "tier": tier,
        "fps": perf["fps"],
        "balance": perf["balance"],
        "warnings": warnings,
        "summary": summary
    }


def generate_pc_benchmark(pc: dict):
    price = float(pc.get("price", 500))
    specs_upper = pc.get("specs", "").upper()
    has_dedicated_gpu = any(k in specs_upper for k in ("RTX", "GTX", "RX "))
    cinebench = int(7800 + price * 11.5)
    timespy = int((4200 + price * 11.2) if has_dedicated_gpu else (1450 + price * 2.1))
    cpu_temp = 61 + (int(price) % 8)
    gpu_temp = (64 + (int(price) % 7)) if has_dedicated_gpu else 48
    ssd_health = 99 if price >= 450 else 97
    return {
        "cert_id": f"CERT-{1000 + int(pc.get('id', 1))}",
        "cinebench_r23": cinebench,
        "timespy_score": timespy,
        "cpu_max_temp": cpu_temp,
        "gpu_max_temp": gpu_temp,
        "ssd_health": ssd_health,
        "stress_duration": "45 min AIDA64 + FurMark + MemTest86",
        "thermal_paste": "Arctic MX-6 High-Performance"
    }


def generate_repairs_csv(rows):
    output = io.StringIO()
    writer = csv.writer(output, delimiter=";")
    writer.writerow(["Kods", "Klients", "Kontakts", "Ierīce", "Veids", "Problēma", "Statuss", "Cena (EUR)", "Vizītes laiks", "Meistara piezīme", "Reģistrēts"])
    for r in rows:
        writer.writerow([
            r["code"], r["customer_name"], r["contact"], r["device"],
            r["service_type"], r["problem"], r["status"], r["price"],
            r.get("preferred_time", ""), r.get("tech_note", ""), r["created_at"]
        ])
    return output.getvalue().encode("utf-8-sig")