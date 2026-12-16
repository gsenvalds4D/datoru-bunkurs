# Datoru Bunkurs — 3D Datoru Veikals, Konfigurators un Servisa Sistēma

**Autors:** Guntis Šenvalds  
**Gads:** 2026

Pilna cikla tīmekļa lietotne datoru un komponenšu tirdzniecībai, servisa diagnostikai, 3D aparatūras vizualizācijai (Three.js / WebGL) un drošai failu apmaiņai (*Datu Seifs*).

## Par projektu

**Datoru Bunkurs** ir vienota tīmekļa platforma, kas apvieno datoru un komponenšu veikalu, datora konfiguratoru ar 3D aparatūras vizualizāciju, servisa diagnostikas sistēmu un drošu failu apmaiņu. Lapa veidota tā, lai vienuviet varētu apskatīt un komplektēt tehniku, sekot līdzi servisa statusam, nodot failus un sazināties ar komandu.

**Tiešsaistes vietne:** https://datoru-bunkurs.onrender.com

## Galvenās sadaļas

- **Veikals** — jaunu un lietotu datoru, kā arī detaļu apskate un izvēle ar iepirkumu grozu.
- **PC Konfigurators** — rīks datora komplektēšanai ar 3D aparatūras vizualizāciju pārlūkprogrammā (Three.js / WebGL).
- **Serviss & Diagnostika** — darbnīcas pakalpojumu sadaļa ar tiešsaistes rindas statusa attēlošanu un QR kodu ģenerēšanu.
- **Datu Seifs** — sadaļa drošai failu apmaiņai.
- **Pārdod / Maini** — sadaļa tehnikas pārdošanai un maiņai.
- **Kontakti (`/kontakti`)** — komandas un kontaktinformācijas lapa (`Sarmite.kontakti.html`), kas pieslēgta galvenajai izvēlnei un satur pogu atgriešanai uz sākumlapu. Lapu izveidoja līdzautore Sarmīte Poškute (`poskutesarmite`).

## Papildu iespējas lietotājiem

- Iepirkumu grozs un lietotāja profils (**Ielogoties / Profils**)
- Ātrā meklēšana (**Ctrl + K**)
- Gaišā un tumšā režīma pārslēgs
- Mobilajām ierīcēm pielāgota izvēlne

## Tehnoloģijas un struktūra

- **Servera puse (Backend):** Python, Flask (`app.py`), datubāze (`database.py`, `datoru_bunkurs.db`), papildmoduļi `services.py`, `ai_assistant.py` un `qr_svg.py`.
- **Lietotāja saskarne (Frontend):** HTML (`templates/`, `Sarmite.kontakti.html`), CSS, JavaScript (`static/`), Three.js / WebGL 3D grafikā.
- **Citi faili un mapes:** `uploads/`, `tests/`, `requirements.txt`, `render.yaml` (izvietošanai uz Render).
