import os
import random
import sqlite3
from typing import Dict, List, Optional

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "datoru_bunkurs.db")


def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db() -> None:
    with get_conn() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS pcs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                category TEXT NOT NULL,
                specs TEXT NOT NULL,
                condition TEXT NOT NULL,
                price REAL NOT NULL,
                status TEXT NOT NULL DEFAULT 'available',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                pc_id INTEGER NOT NULL,
                buyer_name TEXT NOT NULL,
                buyer_contact TEXT NOT NULL,
                note TEXT DEFAULT '',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (pc_id) REFERENCES pcs(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS repairs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ticket_code TEXT UNIQUE NOT NULL,
                client_name TEXT NOT NULL,
                contact TEXT NOT NULL,
                device TEXT NOT NULL,
                service_type TEXT NOT NULL,
                problem TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'Pieņemts',
                estimated_price REAL DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS vault_notes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                category TEXT NOT NULL,
                difficulty TEXT NOT NULL,
                solution TEXT NOT NULL,
                commands TEXT DEFAULT '',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)

        existing = conn.execute("SELECT COUNT(*) AS cnt FROM pcs").fetchone()["cnt"]
        if existing == 0:
            conn.executemany(
                "INSERT INTO pcs (title, category, specs, condition, price, status) VALUES (?, ?, ?, ?, ?, ?)",
                [
                    (
                        "Bunkurs Gaming Pro RTX",
                        "Spēlēm",
                        "Ryzen 5 5600X | RTX 3060 Ti 8GB | 16GB DDR4 3200MHz | 1TB NVMe SSD",
                        "Atjaunots, jauna termopasta, pilns stresa tests",
                        680.0,
                        "available",
                    ),
                    (
                        "Lenovo ThinkPad T14 Gen 2",
                        "Darbam",
                        "Intel Core i5-1135G7 | 16GB RAM | 512GB NVMe | 14\" FHD IPS",
                        "Lietots, baterija 89%, oriģinālais USB-C lādētājs",
                        390.0,
                        "available",
                    ),
                    (
                        "Starter eSports PC",
                        "Spēlēm",
                        "Intel Core i5-10400F | GTX 1660 Super 6GB | 16GB RAM | 500GB SSD",
                        "Lietots, iztīrīts no putekļiem, Windows 11 Pro",
                        430.0,
                        "available",
                    ),
                ],
            )
            conn.executemany(
                """
                INSERT INTO repairs (ticket_code, client_name, contact, device, service_type, problem, status, estimated_price)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    ("DB-1001", "Jānis B.", "29111222", "ASUS ROG Strix", "Klātienē", "Pārkarst spēlēs, jāmaina termopasta un jātīra", "Gatavs", 35.0),
                    ("DB-1002", "Laura K.", "laura@example.lv", "HP Pavilion", "Attālināti", "Lēna darbība un draiveru kļūdas pēc atjauninājuma", "Procesā", 20.0),
                ],
            )
            conn.executemany(
                "INSERT INTO vault_notes (title, category, difficulty, solution, commands) VALUES (?, ?, ?, ?, ?)",
                [
                    (
                        "Windows BSOD CRITICAL_PROCESS_DIED glābšana",
                        "Sistēmas atjaunošana",
                        "Augsta",
                        "Palaist no Live USB, pārbaudīt diska veselību un atjaunot sistēmas failus bez lietotāja datu dzēšanas.",
                        "chkdsk C: /f /r && sfc /scannow /offbootdir=C:\\ /offwindir=C:\\Windows",
                    ),
                    (
                        "Attālinātā tīkla un DNS diagnostika klientam",
                        "Tīkli",
                        "Vidēja",
                        "Notīrīt DNS kešatmiņu, atiestatīt Winsock soketus un pārbaudīt maršrutēšanu.",
                        "ipconfig /flushdns && netsh winsock reset && tracert 1.1.1.1",
                    ),
                ],
            )


def list_pcs(category: str = "", query: str = "") -> List[Dict]:
    sql = "SELECT * FROM pcs WHERE 1=1"
    params: List[str] = []
    if category:
        sql += " AND category = ?"
        params.append(category)
    if query:
        sql += " AND (title LIKE ? OR specs LIKE ? OR condition LIKE ?)"
        like = f"%{query}%"
        params.extend([like, like, like])
    sql += " ORDER BY CASE status WHEN 'available' THEN 0 ELSE 1 END, id DESC"
    with get_conn() as conn:
        return [dict(r) for r in conn.execute(sql, params).fetchall()]


def add_pc(title: str, category: str, specs: str, condition: str, price: float) -> int:
    with get_conn() as conn:
        cur = conn.execute(
            "INSERT INTO pcs (title, category, specs, condition, price) VALUES (?, ?, ?, ?, ?)",
            (title, category, specs, condition, price),
        )
        return int(cur.lastrowid)


def toggle_pc_status(pc_id: int) -> bool:
    with get_conn() as conn:
        row = conn.execute("SELECT status FROM pcs WHERE id = ?", (pc_id,)).fetchone()
        if not row:
            return False
        new_status = "sold" if row["status"] == "available" else "available"
        conn.execute("UPDATE pcs SET status = ? WHERE id = ?", (new_status, pc_id))
        return True


def delete_pc(pc_id: int) -> bool:
    with get_conn() as conn:
        cur = conn.execute("DELETE FROM pcs WHERE id = ?", (pc_id,))
        return cur.rowcount > 0


def create_order(pc_id: int, buyer_name: str, buyer_contact: str, note: str) -> None:
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO orders (pc_id, buyer_name, buyer_contact, note) VALUES (?, ?, ?, ?)",
            (pc_id, buyer_name, buyer_contact, note),
        )


def list_orders() -> List[Dict]:
    with get_conn() as conn:
        rows = conn.execute("""
            SELECT o.id, o.buyer_name, o.buyer_contact, o.note, o.created_at, p.title AS pc_title, p.price
            FROM orders o
            JOIN pcs p ON o.pc_id = p.id
            ORDER BY o.id DESC
        """).fetchall()
        return [dict(r) for r in rows]


def create_repair(client_name: str, contact: str, device: str, service_type: str, problem: str) -> str:
    with get_conn() as conn:
        while True:
            code = f"DB-{random.randint(1003, 9999)}"
            exists = conn.execute("SELECT 1 FROM repairs WHERE ticket_code = ?", (code,)).fetchone()
            if not exists:
                break
        conn.execute(
            """
            INSERT INTO repairs (ticket_code, client_name, contact, device, service_type, problem)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (code, client_name, contact, device, service_type, problem),
        )
        return code


def find_repair_by_code(ticket_code: str) -> Optional[Dict]:
    with get_conn() as conn:
        row = conn.execute(
            "SELECT ticket_code, device, service_type, status, estimated_price, created_at FROM repairs WHERE UPPER(ticket_code) = UPPER(?)",
            (ticket_code.strip(),),
        ).fetchone()
        return dict(row) if row else None


def list_repairs() -> List[Dict]:
    with get_conn() as conn:
        return [dict(r) for r in conn.execute("SELECT * FROM repairs ORDER BY id DESC").fetchall()]


def update_repair(repair_id: int, status: str, estimated_price: float) -> bool:
    with get_conn() as conn:
        cur = conn.execute(
            "UPDATE repairs SET status = ?, estimated_price = ? WHERE id = ?",
            (status, estimated_price, repair_id),
        )
        return cur.rowcount > 0


def list_vault_notes(query: str = "") -> List[Dict]:
    sql = "SELECT * FROM vault_notes WHERE 1=1"
    params: List[str] = []
    if query:
        sql += " AND (title LIKE ? OR category LIKE ? OR solution LIKE ? OR commands LIKE ?)"
        like = f"%{query}%"
        params.extend([like, like, like, like])
    sql += " ORDER BY id DESC"
    with get_conn() as conn:
        return [dict(r) for r in conn.execute(sql, params).fetchall()]


def add_vault_note(title: str, category: str, difficulty: str, solution: str, commands: str) -> int:
    with get_conn() as conn:
        cur = conn.execute(
            "INSERT INTO vault_notes (title, category, difficulty, solution, commands) VALUES (?, ?, ?, ?, ?)",
            (title, category, difficulty, solution, commands),
        )
        return int(cur.lastrowid)


def delete_vault_note(note_id: int) -> bool:
    with get_conn() as conn:
        cur = conn.execute("DELETE FROM vault_notes WHERE id = ?", (note_id,))
        return cur.rowcount > 0