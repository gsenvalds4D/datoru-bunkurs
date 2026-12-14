import os
import sqlite3
from datetime import datetime

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "datoru_bunkurs.db")


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db()
    cur = conn.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS pcs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            category TEXT NOT NULL,
            specs TEXT NOT NULL,
            condition TEXT NOT NULL,
            price REAL NOT NULL,
            status TEXT NOT NULL DEFAULT 'available',
            warranty TEXT NOT NULL DEFAULT '12 mēnešu garantija'
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            pc_id INTEGER,
            custom_title TEXT DEFAULT '',
            promo_code TEXT DEFAULT '',
            final_price REAL DEFAULT 0,
            customer_name TEXT NOT NULL,
            contact TEXT NOT NULL,
            note TEXT,
            status TEXT NOT NULL DEFAULT 'Jauns',
            created_at TEXT NOT NULL,
            FOREIGN KEY (pc_id) REFERENCES pcs (id)
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS repairs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            code TEXT UNIQUE NOT NULL,
            customer_name TEXT NOT NULL,
            contact TEXT NOT NULL,
            device TEXT NOT NULL,
            service_type TEXT NOT NULL,
            problem TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'Gaida',
            price REAL NOT NULL DEFAULT 0,
            tech_note TEXT DEFAULT '',
            preferred_time TEXT DEFAULT '',
            created_at TEXT NOT NULL
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS vault_notes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            category TEXT NOT NULL,
            symptoms TEXT NOT NULL,
            solution TEXT NOT NULL,
            command TEXT
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS reviews (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            author TEXT NOT NULL,
            service_used TEXT NOT NULL,
            rating INTEGER NOT NULL,
            comment TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS ai_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_message TEXT NOT NULL,
            intent TEXT NOT NULL,
            ai_reply TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
    """)

    migrations = [
        "ALTER TABLE pcs ADD COLUMN warranty TEXT NOT NULL DEFAULT '12 mēnešu garantija'",
        "ALTER TABLE orders ADD COLUMN status TEXT NOT NULL DEFAULT 'Jauns'",
        "ALTER TABLE orders ADD COLUMN custom_title TEXT DEFAULT ''",
        "ALTER TABLE orders ADD COLUMN promo_code TEXT DEFAULT ''",
        "ALTER TABLE orders ADD COLUMN final_price REAL DEFAULT 0",
        "ALTER TABLE repairs ADD COLUMN tech_note TEXT DEFAULT ''",
        "ALTER TABLE repairs ADD COLUMN preferred_time TEXT DEFAULT ''"
    ]
    for sql in migrations:
        try:
            cur.execute(sql)
        except sqlite3.OperationalError:
            pass

    cur.execute("SELECT COUNT(*) FROM pcs")
    if cur.fetchone()[0] == 0:
        sample_pcs = [
            ("Starter eSports PC", "Spēlēm", "Intel Core i5-10400F | GTX 1660 Super 6GB | 16GB RAM | 500GB SSD", "Lietots, iztīrīts no putekļiem, Windows 11 Pro", 430, "available", "12 mēnešu garantija"),
            ("Lenovo ThinkPad T14 Gen 2", "Darbam", "Intel Core i5-1135G7 | 16GB RAM | 512GB NVMe | 14\" FHD IPS", "Lietots, baterija 89%, oriģinālais USB-C lādētājs", 350, "available", "12 mēnešu garantija"),
            ("Bunkurs Gaming Pro RTX", "Spēlēm", "Ryzen 5 5600X | RTX 3060 Ti 8GB | 16GB DDR4 3200MHz | 1TB NVMe SSD", "Atjaunots, jauna termopasta, pilns stresa tests", 680, "available", "24 mēnešu garantija"),
            ("Dell Latitude 5520 Business", "Darbam", "Intel Core i7-1185G7 | 16GB RAM | 512GB NVMe | 15.6\" FHD", "Biznesa klase, izgaismota klaviatūra, Windows 11 Pro", 410, "available", "12 mēnešu garantija"),
            ("Bunkurs Ultra 4K Creator", "Darbstacija", "Ryzen 7 5800X | RTX 4060 8GB | 32GB DDR4 | 1TB NVMe + 2TB HDD", "Paredzēts 3D modelēšanai, video montāžai un spēlēm", 890, "available", "24 mēnešu garantija"),
            ("Apex Budget Ryzen PC", "Spēlēm", "Ryzen 5 3600 | RX 6600 8GB | 16GB RAM | 512GB NVMe SSD", "Klusa dzesēšana, jauns korpuss ar rūdīto stiklu", 475, "available", "12 mēnešu garantija")
        ]
        cur.executemany(
            "INSERT INTO pcs (name, category, specs, condition, price, status, warranty) VALUES (?, ?, ?, ?, ?, ?, ?)",
            sample_pcs
        )

    cur.execute("SELECT COUNT(*) FROM repairs")
    if cur.fetchone()[0] == 0:
        now = datetime.now().strftime("%Y-%m-%d %H:%M")
        sample_repairs = [
            ("DB-1001", "Jānis B.", "29111222", "ASUS ROG Strix", "Klātienē", "Pārkarst spēlēs, jāmaina termopasta un jātīra", "Gatavs", 35, "Nomainīta MX-6 termopasta, iztīrīti radiatori. Temperatūra nokrita par 18°C.", "2026-12-12 14:00", now),
            ("DB-1002", "Laura K.", "laura@example.lv", "HP Pavilion 15", "Attālināti", "Lēna darbība un draiveru kļūdas pēc atjauninājuma", "Procesā", 20, "Notiek sistēmas failu pārbaude un lieko fona procesu atslēgšana.", "2026-12-14 10:30", now),
            ("DB-1003", "Mārtiņš V.", "26445566", "Lenovo Legion 5", "Klātienē", "Nepieciešama papildu 1TB NVMe SSD uzstādīšana un Windows migrācija", "Gaida", 25, "Gaida meistara apskati darbnīcā.", "2026-12-15 16:00", now)
        ]
        cur.executemany(
            "INSERT INTO repairs (code, customer_name, contact, device, service_type, problem, status, price, tech_note, preferred_time, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            sample_repairs
        )

    cur.execute("SELECT COUNT(*) FROM vault_notes")
    if cur.fetchone()[0] == 0:
        sample_notes = [
            ("Windows BSOD CRITICAL_PROCESS_DIED glābšana", "Windows", "Dators neielādējas, izmet zilo ekrānu pēc atjauninājuma.", "Palaist no Live USB, pārbaudīt diska veselību un atjaunot sistēmas failus bez lietotāja datu dzēšanas.", "chkdsk C: /f /r && sfc /scannow /offbootdir=C:\\ /offwindir=C:\\Windows"),
            ("Attālināta tīkla un DNS diagnostika klientam", "Tīkls", "Pēc VPN vai rūtera maiņas nestrādā pārlūks, bet ping uz 8.8.8.8 iet.", "Notīrīt DNS kešatmiņu, atiestatīt Winsock soketus un pārbaudīt maršrutēšanu.", "ipconfig /flushdns && netsh winsock reset && tracert 1.1.1.1"),
            ("Videokartes draiveru tīra pārinstalēšana (DDU)", "Aparatūra", "Spēlēs mirgo tekstūras vai draiveris pārstāj atbildēt (TDR kļūda).", "Ieiet Safe Mode, ar DDU pilnībā iztīrīt vecos GPU draiverus un uzlikt WHQL versiju.", "shutdown /r /o /f /t 0")
        ]
        cur.executemany(
            "INSERT INTO vault_notes (title, category, symptoms, solution, command) VALUES (?, ?, ?, ?, ?)",
            sample_notes
        )

    cur.execute("SELECT COUNT(*) FROM reviews")
    if cur.fetchone()[0] == 0:
        sample_reviews = [
            ("Edgars L.", "Bunkurs Gaming Pro RTX", 5, "Dators sagatavots ideāli — kabeļi sakārtoti, stresa testi izieti un CS2 iet bez jebkādas aiztures. Iesaku!", "2026-12-08"),
            ("Kristīne M.", "Attālinātā palīdzība", 5, "15 minūšu laikā pieslēdzās caur AnyDesk, iztīrīja vīrusus un paātrināja portatīvo datoru darbam.", "2026-12-10"),
            ("Rihards P.", "Termopastas maiņa un apkope", 5, "Pēc tīrīšanas portatīvais vairs nekarst un ventilatori strādā gandrīz nedzirdami. Ļoti caurspīdīgas cenas.", "2026-12-11")
        ]
        cur.executemany(
            "INSERT INTO reviews (author, service_used, rating, comment, created_at) VALUES (?, ?, ?, ?, ?)",
            sample_reviews
        )

    conn.commit()
    conn.close()


def get_stats():
    conn = get_db()
    available_pcs = conn.execute("SELECT COUNT(*) FROM pcs WHERE status = 'available'").fetchone()[0]
    completed_repairs = conn.execute("SELECT COUNT(*) FROM repairs WHERE status = 'Gatavs'").fetchone()[0]
    active_repairs = conn.execute("SELECT COUNT(*) FROM repairs WHERE status != 'Gatavs'").fetchone()[0]
    ai_queries = conn.execute("SELECT COUNT(*) FROM ai_logs").fetchone()[0]
    rev_row = conn.execute("SELECT ROUND(AVG(rating), 1) AS avg_r, COUNT(*) AS cnt FROM reviews").fetchone()
    conn.close()
    return {
        "available_pcs": available_pcs,
        "completed_repairs": completed_repairs + 142,
        "active_repairs": active_repairs,
        "ai_queries": ai_queries,
        "avg_rating": rev_row["avg_r"] or 5.0,
        "review_count": rev_row["cnt"]
    }