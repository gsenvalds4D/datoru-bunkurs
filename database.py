# Autors: Guntis Šenvalds
import json
import os
import re
import secrets
import sqlite3
from datetime import datetime
from werkzeug.security import generate_password_hash

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.environ.get("DATA_DIR", "").strip()
DB_PATH = os.environ.get("DB_PATH", "").strip() or os.path.join(DATA_DIR or BASE_DIR, "bunkurs.db")

_SERIAL_TABLES = {
    "users", "pcs", "orders", "trade_ins", "repairs",
    "vault_requests", "reviews", "vault_notes", "ai_logs",
}


def get_database_url() -> str:
    url = os.environ.get("DATABASE_URL", "").strip()
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://"):]
    return url


def is_postgres() -> bool:
    return bool(get_database_url())


def _should_seed_demo_data() -> bool:
    return os.environ.get("SEED_DEMO_DATA", "0").strip().lower() in ("1", "true", "yes")


class _HybridRow(dict):
    def __init__(self, names, values):
        super().__init__(zip(names, values))
        self._values = tuple(values)

    def __getitem__(self, key):
        if isinstance(key, (int, slice)):
            return self._values[key]
        return super().__getitem__(key)


def _pg_row_factory(cursor):
    cols = [d.name for d in cursor.description] if cursor.description else []
    return lambda values: _HybridRow(cols, values)


def _translate_sql_for_pg(sql: str, has_params: bool) -> str:
    out, i, n = [], 0, len(sql)
    in_s = in_d = False
    while i < n:
        ch = sql[i]
        if in_s:
            if ch == "'":
                if i + 1 < n and sql[i + 1] == "'":
                    out.append("''"); i += 2; continue
                in_s = False
            elif ch == "%" and has_params:
                out.append("%%"); i += 1; continue
            out.append(ch)
        elif in_d:
            if ch == '"':
                if i + 1 < n and sql[i + 1] == '"':
                    out.append('""'); i += 2; continue
                in_d = False
            out.append(ch)
        else:
            if ch == "'":
                in_s = True; out.append(ch)
            elif ch == '"':
                in_d = True; out.append(ch)
            elif ch == "?":
                out.append("%s")
            elif ch == "%" and has_params:
                out.append("%%")
            else:
                out.append(ch)
        i += 1
    return "".join(out)


def _ddl(sql: str) -> str:
    if not is_postgres():
        return sql
    sql = re.sub(r"INTEGER\s+PRIMARY\s+KEY\s+AUTOINCREMENT", "SERIAL PRIMARY KEY", sql, flags=re.I)
    sql = re.sub(r"\bREAL\b", "DOUBLE PRECISION", sql)
    sql = re.sub(r"\bBLOB\b", "BYTEA", sql)
    return sql


class _PgCursor:
    def __init__(self, raw_cur):
        self._cur = raw_cur
        self.lastrowid = None

    def execute(self, sql, params=None):
        sql_s = sql.strip()
        wants_id = False
        if (
            re.match(r"^INSERT\s+INTO\s+", sql_s, re.I)
            and not re.search(r"\bRETURNING\b", sql_s, re.I)
            and not re.search(r"\bON\s+CONFLICT\b", sql_s, re.I)
        ):
            m = re.match(r'^INSERT\s+INTO\s+"?([a-zA-Z_][a-zA-Z0-9_]*)"?', sql_s, re.I)
            if m and m.group(1).lower() in _SERIAL_TABLES:
                sql_s = sql_s.rstrip().rstrip(";") + " RETURNING id"
                wants_id = True
        pg_sql = _translate_sql_for_pg(sql_s, params is not None)
        self._cur.execute(pg_sql) if params is None else self._cur.execute(pg_sql, params)
        if wants_id:
            row = self._cur.fetchone()
            self.lastrowid = row[0] if row is not None else None
        else:
            self.lastrowid = None
        return self

    def executemany(self, sql, seq):
        self._cur.executemany(_translate_sql_for_pg(sql, True), seq)
        self.lastrowid = None
        return self

    def fetchone(self): return self._cur.fetchone()
    def fetchall(self): return self._cur.fetchall()
    def fetchmany(self, size=None): return self._cur.fetchmany(size) if size is not None else self._cur.fetchmany()
    @property
    def rowcount(self): return self._cur.rowcount
    @property
    def description(self): return self._cur.description
    def close(self): return self._cur.close()


class _PgConnection:
    def __init__(self, raw_conn): self._conn = raw_conn
    def cursor(self): return _PgCursor(self._conn.cursor())
    def execute(self, sql, params=None): return self.cursor().execute(sql, params)
    def executemany(self, sql, seq): return self.cursor().executemany(sql, seq)
    def commit(self): return self._conn.commit()
    def rollback(self): return self._conn.rollback()
    def close(self): return self._conn.close()
    def __enter__(self): return self
    def __exit__(self, et, ev, tb):
        self.commit() if et is None else self.rollback()
        self.close()
        return False


def get_db():
    url = get_database_url()
    if url:
        import psycopg
        return _PgConnection(psycopg.connect(url, row_factory=_pg_row_factory))
    os.makedirs(os.path.dirname(os.path.abspath(DB_PATH)), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def _ensure_column(cur, table: str, column: str, definition: str):
    if is_postgres():
        exists = cur.execute(
            "SELECT 1 FROM information_schema.columns WHERE table_schema='public' AND table_name=? AND column_name=?",
            (table, column),
        ).fetchone()
        if not exists:
            cur.execute(f'ALTER TABLE "{table}" ADD COLUMN IF NOT EXISTS "{column}" {_ddl(definition)}')
    else:
        cols = [r[1] for r in cur.execute(f'PRAGMA table_info("{table}")').fetchall()]
        if column not in cols:
            cur.execute(f'ALTER TABLE "{table}" ADD COLUMN "{column}" {definition}')


def get_table_columns(conn, table: str) -> list:
    if not re.match(r"^[a-zA-Z_][a-zA-Z0-9_]*$", table):
        raise ValueError(f"Nederīgs tabulas nosaukums: {table}")
    if is_postgres():
        rows = conn.execute(
            "SELECT column_name FROM information_schema.columns WHERE table_schema='public' AND table_name=? ORDER BY ordinal_position",
            (table,),
        ).fetchall()
        return [r[0] for r in rows]
    return [r[1] for r in conn.execute(f'PRAGMA table_info("{table}")').fetchall()]


def upsert_row(conn, table: str, cols: list, vals: list, pk_col: str = "id"):
    if not re.match(r"^[a-zA-Z_][a-zA-Z0-9_]*$", table):
        raise ValueError(f"Nederīgs tabulas nosaukums: {table}")
    col_sql = ", ".join(f'"{c}"' for c in cols)
    ph_sql = ", ".join(["?"] * len(cols))
    if is_postgres():
        upd = [c for c in cols if c != pk_col]
        if pk_col in cols and upd:
            set_sql = ", ".join(f'"{c}" = EXCLUDED."{c}"' for c in upd)
            sql = f'INSERT INTO "{table}" ({col_sql}) VALUES ({ph_sql}) ON CONFLICT ("{pk_col}") DO UPDATE SET {set_sql}'
        elif pk_col in cols:
            sql = f'INSERT INTO "{table}" ({col_sql}) VALUES ({ph_sql}) ON CONFLICT ("{pk_col}") DO NOTHING'
        else:
            sql = f'INSERT INTO "{table}" ({col_sql}) VALUES ({ph_sql})'
    else:
        sql = f'INSERT OR REPLACE INTO "{table}" ({col_sql}) VALUES ({ph_sql})'
    conn.execute(sql, vals)


def sync_pg_sequence(conn, table: str, pk_col: str = "id"):
    if not is_postgres() or table not in _SERIAL_TABLES:
        return
    conn.execute(
        f'SELECT setval(pg_get_serial_sequence(?, ?), COALESCE((SELECT MAX("{pk_col}") FROM "{table}"), 1), (SELECT COUNT(*) > 0 FROM "{table}"))',
        (table, pk_col),
    )


def save_stored_file(bucket: str, stored_name: str, data: bytes, content_type: str = "application/octet-stream"):
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    conn = get_db()
    try:
        if is_postgres():
            conn.execute(
                """INSERT INTO stored_files (bucket, stored_name, content_type, data, created_at)
                   VALUES (?, ?, ?, ?, ?)
                   ON CONFLICT (bucket, stored_name)
                   DO UPDATE SET content_type=EXCLUDED.content_type, data=EXCLUDED.data, created_at=EXCLUDED.created_at""",
                (bucket, stored_name, content_type, bytes(data), now),
            )
        else:
            conn.execute(
                "INSERT OR REPLACE INTO stored_files (bucket, stored_name, content_type, data, created_at) VALUES (?, ?, ?, ?, ?)",
                (bucket, stored_name, content_type, bytes(data), now),
            )
        conn.commit()
    finally:
        conn.close()


def get_stored_file(bucket: str, stored_name: str):
    conn = get_db()
    try:
        row = conn.execute(
            "SELECT data, content_type FROM stored_files WHERE bucket=? AND stored_name=?",
            (bucket, stored_name),
        ).fetchone()
        return (bytes(row["data"]), row["content_type"] or "application/octet-stream") if row else None
    finally:
        conn.close()


def delete_stored_file(bucket: str, stored_name: str):
    conn = get_db()
    try:
        conn.execute("DELETE FROM stored_files WHERE bucket=? AND stored_name=?", (bucket, stored_name))
        conn.commit()
    finally:
        conn.close()


def _backfill_default_product_images(conn):
    """Piesaista GitHub repozitorijā esošās SVG ilustrācijas precēm bez attēla."""
    import json as _json
    import os as _os

    img_dir = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "static", "product_images")
    default_map = {
        "Bunkurs Apex RTX 4070 Ultra": "gaming_pc.svg",
        "Bunkurs Gaming Pro RTX": "gaming_pc.svg",
        "Bunkurs Office Silent G4": "workstation_pc.svg",
        "Bunkurs Workstation X": "workstation_pc.svg",
        "NVIDIA GeForce RTX 4060 8GB OC": "gpu_card.svg",
        "AMD Ryzen 5 5600X + B550 komplekts": "gpu_card.svg",
        "Kingston Fury 32GB (2x16GB) DDR4": "ssd_ram.svg",
        "Samsung 980 PRO 1TB NVMe SSD": "ssd_ram.svg",
    }
    category_fallback = {
        "Spēlēm": "gaming_pc.svg",
        "Darbam": "workstation_pc.svg",
        "Darbstacija": "workstation_pc.svg",
        "Komponentes": "gpu_card.svg",
    }

    rows = conn.execute(
        "SELECT id, name, category, image_filename, gallery_json FROM pcs"
    ).fetchall()
    updated = 0
    for r in rows:
        pid = r[0]
        name = r[1] or ""
        cat = r[2] or ""
        img = (r[3] or "").strip()
        gal_raw = (r[4] or "").strip()
        if img or (gal_raw and gal_raw != "[]"):
            continue
        fname = default_map.get(name)
        if not fname:
            lname = name.lower()
            if any(k in lname for k in ("laptop", "portat", "macbook", "thinkpad", "zenbook")):
                fname = "laptop_pro.svg"
            elif any(k in lname for k in ("ram", "ddr", "ssd", "nvme")):
                fname = "ssd_ram.svg"
            elif any(k in lname for k in ("rtx", "gtx", "radeon", "gpu")):
                fname = "gpu_card.svg"
            else:
                fname = category_fallback.get(cat, "gaming_pc.svg")
        if fname and _os.path.isfile(_os.path.join(img_dir, fname)):
            conn.execute(
                "UPDATE pcs SET image_filename = ?, gallery_json = ? WHERE id = ?",
                (fname, _json.dumps([fname]), pid),
            )
            updated += 1
    if updated:
        conn.commit()


def init_db():
    conn = get_db()
    cur = conn.cursor()

    cur.execute(_ddl("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            phone TEXT NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'customer',
            created_at TEXT NOT NULL
        )
    """))

    cur.execute(_ddl("""
        CREATE TABLE IF NOT EXISTS pcs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            category TEXT NOT NULL,
            item_type TEXT NOT NULL DEFAULT 'Dators',
            is_new INTEGER NOT NULL DEFAULT 0,
            grade TEXT NOT NULL DEFAULT 'A+',
            stock_qty INTEGER NOT NULL DEFAULT 1,
            image_filename TEXT DEFAULT '',
            gallery_json TEXT DEFAULT '[]',
            specs TEXT NOT NULL,
            condition TEXT NOT NULL,
            price REAL NOT NULL,
            status TEXT NOT NULL DEFAULT 'available',
            warranty TEXT NOT NULL DEFAULT '12 mēnešu garantija'
        )
    """))

    cur.execute(_ddl("""
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            pc_id INTEGER,
            custom_title TEXT DEFAULT '',
            items_json TEXT DEFAULT '',
            delivery_method TEXT DEFAULT 'Saņemšana klātienē',
            payment_method TEXT DEFAULT 'Apmaksa saņemot uz vietas',
            promo_code TEXT DEFAULT '',
            final_price REAL DEFAULT 0,
            customer_name TEXT NOT NULL,
            contact TEXT NOT NULL,
            note TEXT,
            status TEXT NOT NULL DEFAULT 'Jauns',
            created_at TEXT NOT NULL
        )
    """))

    cur.execute(_ddl("""
        CREATE TABLE IF NOT EXISTS trade_ins (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            customer_name TEXT NOT NULL,
            contact TEXT NOT NULL,
            item_title TEXT NOT NULL,
            specs TEXT NOT NULL,
            condition_note TEXT DEFAULT '',
            desired_price REAL DEFAULT 0,
            photo_filename TEXT DEFAULT '',
            status TEXT NOT NULL DEFAULT 'Jauns',
            admin_offer TEXT DEFAULT '',
            created_at TEXT NOT NULL
        )
    """))

    cur.execute(_ddl("""
        CREATE TABLE IF NOT EXISTS repairs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            code TEXT UNIQUE NOT NULL,
            customer_name TEXT NOT NULL,
            contact TEXT NOT NULL,
            device TEXT NOT NULL,
            service_type TEXT NOT NULL,
            problem TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'Gaida',
            price REAL DEFAULT 0,
            tech_note TEXT DEFAULT '',
            preferred_time TEXT DEFAULT '',
            created_at TEXT NOT NULL
        )
    """))

    cur.execute(_ddl("""
        CREATE TABLE IF NOT EXISTS vault_requests (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ticket_code TEXT UNIQUE NOT NULL,
            user_id INTEGER NOT NULL,
            service_name TEXT NOT NULL,
            original_filename TEXT DEFAULT '',
            stored_filename TEXT DEFAULT '',
            reply_original_filename TEXT DEFAULT '',
            reply_stored_filename TEXT DEFAULT '',
            ownership_confirmed INTEGER NOT NULL DEFAULT 1,
            file_size INTEGER DEFAULT 0,
            file_sha256 TEXT DEFAULT '',
            archive_info TEXT DEFAULT '',
            notes TEXT DEFAULT '',
            price REAL DEFAULT 0,
            status TEXT NOT NULL DEFAULT 'Saņemts',
            admin_reply TEXT DEFAULT '',
            created_at TEXT NOT NULL
        )
    """))

    cur.execute(_ddl("""
        CREATE TABLE IF NOT EXISTS reviews (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            author TEXT NOT NULL,
            service_used TEXT NOT NULL,
            rating INTEGER NOT NULL DEFAULT 5,
            comment TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
    """))

    cur.execute(_ddl("""
        CREATE TABLE IF NOT EXISTS vault_notes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            category TEXT NOT NULL,
            symptoms TEXT NOT NULL,
            solution TEXT NOT NULL,
            command TEXT
        )
    """))

    cur.execute(_ddl("""
        CREATE TABLE IF NOT EXISTS ai_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_message TEXT NOT NULL,
            intent TEXT NOT NULL,
            ai_reply TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
    """))

    cur.execute(_ddl("""
        CREATE TABLE IF NOT EXISTS stored_files (
            bucket TEXT NOT NULL,
            stored_name TEXT NOT NULL,
            content_type TEXT NOT NULL DEFAULT 'application/octet-stream',
            data BLOB NOT NULL,
            created_at TEXT NOT NULL,
            PRIMARY KEY (bucket, stored_name)
        )
    """))

    _ensure_column(cur, "pcs", "item_type", "TEXT NOT NULL DEFAULT 'Dators'")
    _ensure_column(cur, "pcs", "is_new", "INTEGER NOT NULL DEFAULT 0")
    _ensure_column(cur, "pcs", "grade", "TEXT NOT NULL DEFAULT 'A+'")
    _ensure_column(cur, "pcs", "stock_qty", "INTEGER NOT NULL DEFAULT 1")
    _ensure_column(cur, "pcs", "image_filename", "TEXT DEFAULT ''")
    _ensure_column(cur, "pcs", "gallery_json", "TEXT DEFAULT '[]'")
    _ensure_column(cur, "pcs", "warranty", "TEXT NOT NULL DEFAULT '12 mēnešu garantija'")
    _ensure_column(cur, "orders", "user_id", "INTEGER")
    _ensure_column(cur, "orders", "custom_title", "TEXT DEFAULT ''")
    _ensure_column(cur, "orders", "items_json", "TEXT DEFAULT ''")
    _ensure_column(cur, "orders", "delivery_method", "TEXT DEFAULT 'Saņemšana klātienē'")
    _ensure_column(cur, "orders", "payment_method", "TEXT DEFAULT 'Apmaksa saņemot uz vietas'")
    _ensure_column(cur, "orders", "promo_code", "TEXT DEFAULT ''")
    _ensure_column(cur, "orders", "final_price", "REAL DEFAULT 0")
    _ensure_column(cur, "orders", "status", "TEXT NOT NULL DEFAULT 'Jauns'")
    _ensure_column(cur, "repairs", "user_id", "INTEGER")
    _ensure_column(cur, "repairs", "tech_note", "TEXT DEFAULT ''")
    _ensure_column(cur, "repairs", "preferred_time", "TEXT DEFAULT ''")
    _ensure_column(cur, "vault_requests", "reply_original_filename", "TEXT DEFAULT ''")
    _ensure_column(cur, "vault_requests", "reply_stored_filename", "TEXT DEFAULT ''")
    _ensure_column(cur, "vault_requests", "ownership_confirmed", "INTEGER NOT NULL DEFAULT 1")

    env_admin_pass = os.environ.get("ADMIN_PASSWORD", "").strip()
    seed_demo = _should_seed_demo_data()
    now = datetime.now().strftime("%Y-%m-%d %H:%M")

    if cur.execute("SELECT COUNT(*) FROM users WHERE role = 'admin'").fetchone()[0] == 0:
        initial_admin_pass = env_admin_pass or (secrets.token_urlsafe(24) if os.environ.get("RENDER") else "2026")
        cur.execute(
            "INSERT INTO users (name, email, phone, password_hash, role, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            ("Galvenais Administrators", "admin@datorubunkurs.lv", "20002026", generate_password_hash(initial_admin_pass), "admin", now),
        )
    elif env_admin_pass:
        cur.execute(
            "UPDATE users SET password_hash = ? WHERE role = 'admin'",
            (generate_password_hash(env_admin_pass),),
        )

    env_demo_pass = os.environ.get("DEMO_USER_PASSWORD", "").strip()
    if cur.execute("SELECT COUNT(*) FROM users WHERE email = ?", ("janis@piemers.lv",)).fetchone()[0] == 0:
        cur.execute(
            "INSERT INTO users (name, email, phone, password_hash, role, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            ("Jānis Bērziņš", "janis@piemers.lv", "26123456", generate_password_hash(env_demo_pass or "parole123"), "customer", now),
        )
    elif env_demo_pass:
        cur.execute(
            "UPDATE users SET password_hash = ? WHERE email = ?",
            (generate_password_hash(env_demo_pass), "janis@piemers.lv"),
        )

    if seed_demo and cur.execute("SELECT COUNT(*) FROM pcs").fetchone()[0] == 0:
        cur.executemany(
            "INSERT INTO pcs (name, category, item_type, is_new, grade, stock_qty, image_filename, gallery_json, specs, condition, price, status, warranty) VALUES (?, ?, ?, ?, ?, ?, '', '[]', ?, ?, ?, 'available', ?)",
            [
                ("Bunkurs Apex RTX 4070 Ultra", "Spēlēm", "Dators", 1, "Jauns", 2, "Intel Core i7-13700F | RTX 4070 12GB | 32GB DDR5 | 1TB NVMe", "Pilnīgi jauns, rūpnīcas komplektācija + Windows 11 Pro", 1340, "24 mēnešu garantija"),
                ("Bunkurs Gaming Pro RTX", "Spēlēm", "Dators", 0, "A+ (Kā jauns)", 1, "Ryzen 5 5600X | RTX 3060 Ti 8GB | 16GB DDR4 | 1TB NVMe SSD", "FurMark max 65°C, svaiga Arctic MX-6 termopasta, Windows 11", 680, "12 mēnešu garantija"),
                ("Bunkurs Office Silent G4", "Darbam", "Dators", 0, "A (Ļoti labs)", 1, "Intel Core i5-12400 | 16GB DDR4 | 512GB NVMe SSD | Wi-Fi 6", "Kluss biroja dators, teicams vizuālais stāvoklis", 390, "12 mēnešu garantija"),
                ("Bunkurs Workstation X", "Darbstacija", "Dators", 1, "Jauns", 1, "Ryzen 7 5800X | RTX 4060 8GB | 32GB RAM | 2TB NVMe + 2TB HDD", "Jauna darbstacija video montāžai un 3D modelēšanai", 980, "24 mēnešu garantija"),
                ("NVIDIA GeForce RTX 4060 8GB OC", "Komponentes", "Komponente", 1, "Jauns", 3, "8GB GDDR6 | DLSS 3 | Dual-Fan dzesēšana | PCIe 4.0", "Jauna videokarte oriģinālajā iepakojumā", 315, "24 mēnešu garantija"),
                ("AMD Ryzen 5 5600X + B550 komplekts", "Komponentes", "Komponente", 0, "A+ (Kā jauns)", 1, "6 kodoli / 12 plūsmas | MSI B550M Pro | Wraith dzesējs", "Pārbaudīts Cinebench R23 stresa testā bez kļūdām", 185, "6 mēnešu garantija"),
                ("Kingston Fury 32GB (2x16GB) DDR4", "Komponentes", "Komponente", 1, "Jauns", 4, "3600MHz CL16 | XMP 2.0 | Zema profila radiatori", "Jauns operatīvās atmiņas komplekts", 82, "24 mēnešu garantija"),
                ("Samsung 980 PRO 1TB NVMe SSD", "Komponentes", "Komponente", 0, "A (Ļoti labs)", 1, "PCIe Gen4 x4 | Līdz 7000 MB/s | SMART veselība 98%", "CrystalDiskInfo 98%, droši notīrīts", 65, "6 mēnešu garantija")
            ]
        )

    if seed_demo and cur.execute("SELECT COUNT(*) FROM repairs").fetchone()[0] == 0:
        now = datetime.now().strftime("%Y-%m-%d %H:%M")
        cur.executemany(
            "INSERT INTO repairs (user_id, code, customer_name, contact, device, service_type, problem, status, price, tech_note, preferred_time, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [
                (2, "DB-1001", "Jānis Bērziņš", "26123456", "ASUS TUF Gaming F15", "Klātienē", "Dators pārkarst spēlēs un skaļi rūc ventilatori", "Procesā", 30, "Iztīrīta dzesēšanas sistēma, nomainīta termopasta.", "2026-12-15 14:00", now),
                (None, "DB-1002", "Laura Ozola", "laura@epasts.lv", "Dell Latitude 5420", "Attālināti", "Lēna Windows darbība un reklāmprogrammas", "Gatavs", 20, "Veikta attālinātā tīrīšana caur AnyDesk, sistēma optimizēta.", "2026-12-14 11:30", now)
            ]
        )

    if cur.execute("SELECT COUNT(*) FROM reviews").fetchone()[0] == 0:
        cur.executemany(
            "INSERT INTO reviews (author, service_used, rating, comment, created_at) VALUES (?, ?, ?, ?, ?)",
            [
                ("Edgars M.", "Bunkurs Gaming Pro RTX", 5, "Pasūtīju caur savu kontu, saņēmu ar stresa testa sertifikātu. CS2 lido uz 280+ FPS!", "2026-12-10"),
                ("Sintija V.", "Seifs & Datu atgūšana (.RAR)", 5, "Augšupielādēju svarīgu arhīvu ar aizmirstu paroli, meistars ātri atjaunoja piekļuvi datiem.", "2026-12-12"),
                ("Rihards K.", "RTX 4060 + SSD pasūtījums", 5, "Lieliski, ka vienā veikalā var nopirkt gan jaunas detaļas, gan pārbaudītus lietotus datorus.", "2026-12-13")
            ]
        )

    if cur.execute("SELECT COUNT(*) FROM vault_notes").fetchone()[0] == 0:
        cur.executemany(
            "INSERT INTO vault_notes (title, category, symptoms, solution, command) VALUES (?, ?, ?, ?, ?)",
            [
                ("Bojātu Windows sistēmas failu atjaunošana", "Windows", "Zilie ekrāni (BSOD), nestrādā Start izvēlne vai Windows Update", "Palaist DISM attēla labošanu un SFC skenēšanu administratora režīmā.", "DISM /Online /Cleanup-Image /RestoreHealth && sfc /scannow"),
                ("Tīkla savienojuma un DNS pilna atiestatīšana", "Tīkls", "Nav interneta pēc VPN vai DNS kļūda pārlūkā", "Notīrīt DNS kešatmiņu un atiestatīt Winsock katalogu.", "ipconfig /flushdns && netsh winsock reset && netsh int ip reset"),
                ("SSD veselības un SMART statusa pārbaude", "Aparatūra", "Dators bremzē diska operācijās, aizdomas par SSD nolietojumu", "Pārbaudīt fizisko disku veselības statusu ar PowerShell.", "Get-PhysicalDisk | Select FriendlyName, MediaType, HealthStatus, OperationalStatus")
            ]
        )

    conn.commit()
    _backfill_default_product_images(conn)
    conn.close()


def get_stats():
    conn = get_db()
    available_pcs = conn.execute("SELECT COALESCE(SUM(stock_qty), 0) FROM pcs WHERE status = 'available'").fetchone()[0]
    completed_repairs = conn.execute("SELECT COUNT(*) FROM repairs WHERE status = 'Gatavs'").fetchone()[0]
    avg_rating = conn.execute("SELECT COALESCE(AVG(rating), 5.0) FROM reviews").fetchone()[0]
    conn.close()
    return {
        "available_pcs": int(available_pcs),
        "completed_repairs": completed_repairs + 140,
        "avg_rating": round(float(avg_rating), 1)
    }