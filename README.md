# Datoru Bunkurs

Tīmekļa lietotne datoru tirdzniecības un servisa darbnīcas pārvaldībai ar iebūvētu **Bunkurs AI** asistentu, datoru konfiguratoru un PIN aizsargātu meistara darba zonu.

## Galvenās funkcijas
* **Datoru veikals:** katalogs ar meklēšanu, cenu kārtošanu, datoru salīdzināšanu un rezervāciju ar atlaižu kodiem (`BUNKURS10`, `SKOLA15`).
* **PC Konfigurators:** individuālas komplektācijas izvēle ar automātisku jaudas patēriņa (W), saderības un cenas aprēķinu.
* **Remonts & Attālināti:** pieteikumi, pakalpojumu cenrādis, izmaksu kalkulators un 3 posmu statusa izsekošana (`DB-XXXX`).
* **Bunkurs AI Asistents:** palīgs datoru piemeklēšanai pēc budžeta, problēmu diagnostikai un statusu pārbaudei.
* **Meistara Seifs:** PIN (`2026`) aizsargāts vadības centrs pasūtījumu apstrādei, CSV atskaitēm un diagnostikas komandām.

## Palaišana lokāli
1. `pip install -r requirements.txt`
2. `python app.py`
3. Atver pārlūkprogrammā `http://127.0.0.1:5000`
