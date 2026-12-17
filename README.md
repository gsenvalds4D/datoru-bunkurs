# Datoru Bunkurs — 3D Datoru Veikals, Konfigurators un Servisa Sistēma

**Autors:** Guntis Šenvalds  
**Gads:** 2026

Pilna cikla tīmekļa lietotne datoru un komponenšu tirdzniecībai, servisa diagnostikai, 3D aparatūras vizualizācijai (Three.js / WebGL) un drošai failu apmaiņai (*Datu Seifs*).

## Par projektu

**Datoru Bunkurs** ir vienota tīmekļa platforma, kas apvieno datoru un komponenšu veikalu, datora konfiguratoru ar 3D aparatūras vizualizāciju, servisa diagnostikas sistēmu un drošu failu apmaiņu. Lapa veidota tā, lai vienuviet varētu apskatīt un komplektēt tehniku, sekot līdzi servisa statusam, nodot failus un sazināties ar komandu.

**Tiešsaistes vietne:** https://datoru-bunkurs.onrender.com

## Galvenās sadaļas

- **Veikals** — jaunu un lietotu datoru, kā arī detaļu apskate un izvēle ar iepirkumu grozu.
- **PC Konfigurators** — rīks datora komplektēšanai ar AI budžeta optimizētāju (550–1500 €), FPS prognozi (1080p / 1440p / 4K Ultra), CPU/GPU līdzsvara (*bottleneck*) analīzi, PSU slodzes rezerves aprēķinu un brīdinājumiem (>80% slodzes), izdevīgākā uzlabojuma ieteikumu ar viena klikšķa piemērošanu, pārsvītroto cenu atlaidēm, tāmju sadalījumu, koplietojamu saiti un 3D aparatūras vizualizāciju pārlūkprogrammā (Three.js / WebGL).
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

## Galvenā autora paveiktais

Projektā (71+ komiti `main` zarā) galvenais autors **Guntis Šenvalds** ir izstrādājis pilnu platformas arhitektūru, servera loģiku, lietotāja saskarni un izvietošanas konfigurāciju:

### 1. Servera puse un API (**54 Flask maršrutu definīcijas** failā `app.py`)
- **Lapas un dokumenti:** sākumlapa (`/`), kontaktu lapa (`/kontakti`), pasūtījumu un servisa izsekošana (`/track`, `/track/<code>`), čeks (`/receipt/<code>`), pasūtījuma skats (`/order/<id>`), sertifikāts (`/certificate/<id>`) un administrēšanas panelis (`/bunkurs-admin`).
- **Autorizācija un lietotāja konts:** reģistrācija, pieteikšanās, izrakstīšanās un profila pārbaude (`/api/auth/register`, `/login`, `/logout`, `/me`).
- **Veikals, atsauksmes un tiešraides dati:** datoru katalogs (`/api/pcs`), pasūtījumi (`/api/orders`), atsauksmes (`/api/reviews`), tehnikas maiņa (`/api/trade-ins`), statistika (`/api/stats`) un darbnīcas tiešsaistes statuss (`/api/workshop/live`).
- **PC konfigurators un optimizācija:** detaļu katalogs, komplektācijas novērtēšana un budžeta optimizācija (`/api/configurator/parts`, `/evaluate`, `/optimize`) ar drošu JSON un budžeta ievades pārbaudi (HTTP `400` nederīga pieprasījuma gadījumā).
- **Serviss, diagnostika un *Datu Seifs*:** pakalpojumi (`/api/services`), remontu pieteikšana un izsekošana (`/api/repairs`, `/api/repairs/track/<code>`, `/api/track/<code>`), diagnostikas teksta analīze (`/api/diagnostics/analyze`), lejupielādējams PowerShell diagnostikas skripts (`/api/diagnostics/script.ps1`), *Datu Seifs* failu apmaiņa (`/api/vault/services`, `/requests`, `/download/<id>`) un remontu CSV eksports (`/api/export/repairs.csv`).
- **AI asistents un QR kodi:** sarunu API (`/api/ai/chat`) un dinamiska QR SVG ģenerēšana (`/api/qr`).
- **Administrēšanas sistēma (`/api/admin/*`):** paroles pārvaldība, pārskats, datoru pievienošana/rediģēšana/dzēšana un pārdošanas atzīme, pasūtījumu, remontu, maiņas un *Datu Seifs* pieprasījumu apstrāde (t.sk. neatgriezeniska dzēšana `/purge` un augšupielādes lejupielāde), kā arī datubāzes eksports un imports (`/api/admin/export`, `/api/admin/import`).
- **PWA atbalsts:** instalējama tīmekļa lietotne Android un iOS ierīcēm (`/manifest.json`, `/sw.js`, `/favicon.ico`).

### 2. Izstrādātie Python moduļi
- **`database.py`** — datubāzes savienojums, tabulu inicializācija, kolonnu migrācijas (`_ensure_column`) un statistikas apkopošana (`get_db`, `init_db`, `get_stats`).
- **`services.py`** — augšupielādēto arhīvu pārbaude (`inspect_uploaded_archive`), atlaižu kodu piemērošana (`apply_promo`), PSU jaudas rezerves un ieteicamā barošanas bloka aprēķins (`PSU_SAFE_RATIO = 0.80`, `_estimate_build_watts`, `_recommend_psu_watts`, `_find_recommended_psu_option`), izdevīgākā uzlabojuma ieteikums (`_find_upgrade_hint`), 1080p/1440p/4K FPS un komponentu līdzsvara aprēķins (`_calculate_fps_and_balance`), komplektācijas novērtēšana un optimizācija (`evaluate_custom_build`, `optimize_pc_build` ar budžeta griestu piezīmi), diagnostikas teksta analīze (`analyze_diagnostic_text`), veiktspējas aprēķins (`generate_pc_benchmark`) un CSV eksports (`generate_repairs_csv`).
- **`ai_assistant.py`** — AI asistenta atbilžu apstrāde un mijiedarbību reģistrēšana (`ask_bunkurs_ai`, `_log_interaction`).
- **`qr_svg.py`** — paša izstrādāts QR kodu SVG ģenerators ar UTF-8 garuma kontroli (`safe_utf8_truncate`), Galuā lauka aritmētiku (`_gf_mul`), Reed-Solomon kļūdu korekciju (`_rs_ec`) un matricas izveidi (`_encode_data`, `_build_matrix`, `generate_qr_svg`).

### 3. Papildu risinājumi, testi un komandas darbs
- **Lietotāja pieredze:** CSS Grid augšējā izvēlne bez pārklāšanās pie 100% mēroga (konteineri līdz `1600px`), 3D aparatūras vizualizācija, gaišais un tumšais režīms, Demo režīms, A4 tāmes skats, privātuma aizsardzība, PWA keša versiju pārvaldība (`static/sw.js`  `datoru-bunkurs-v5`), kā arī uzlabots konfigurators (bez dubultiem API pieprasījumiem, pārsvītrotā sākotnējā cena pie atlaidēm, `<label for>`/`aria-label` pieejamība un kļūdu apstrāde) un automātiskās publicēšanas skripts.
- **Testēšana un izvietošana:** **9 automātiskie `unittest` testi** (visi veiksmīgi izieti — `OK`) failos `tests/test_app.py` (4 pamata testi) un `tests/test_configurator_extra.py` (5 testi: PSU slodzes brīdinājums un `fps_4k`, *bottleneck* un *upgrade* ieteikums, atlaides saskaņa ar `apply_promo`, budžeta griesti un `400` atbilde pie bojāta JSON). Konfigurācija izvietošanai uz Render (`render.yaml`, `requirements.txt`).
- **Jaunākie izpildītie uzlabojumi:** CSS Grid navigācijas labojums (`b3651da`), PC konfiguratora funkcionalitātes paplašināšana (`761d5f8`: 4K, līdzsvars, brīdinājumi, *upgrade* ieteikums, tāme, koplietošana) un konfiguratora tehniskā sakopšana (`47dd7ed`: PSU rezerve, bez dubulta `/evaluate` pieprasījuma, pārsvītrotā cena, 9 testi).
- **GitHub sadarbības vadība:** pārbaudīts, ar komentāru apstiprināts (*Code Review* / *Approve*) un galvenajā `main` zarā apvienots līdzautores (`poskutesarmite`) iesniegtais *Pull Request #1* (`68735ab`, `Sarmite.kontakti.html`), un pēc tam integrēts maršruts `/kontakti` ar pogu navigācijā (`1c5f5d0`).
