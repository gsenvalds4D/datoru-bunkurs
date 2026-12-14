# Autors: Guntis Šenvalds
import io
import os
import tempfile
import unittest
import zipfile
import database
from app import app


class DatoruBunkursTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp_db = tempfile.NamedTemporaryFile(delete=False, suffix=".db")
        cls.tmp_db.close()
        database.DB_PATH = cls.tmp_db.name
        database.init_db()
        app.config["TESTING"] = True
        cls.client = app.test_client()

    @classmethod
    def tearDownClass(cls):
        if os.path.exists(cls.tmp_db.name):
            os.remove(cls.tmp_db.name)

    def test_01_customer_register_and_login(self):
        reg = self.client.post("/api/auth/register", json={
            "name": "Andris Kalniņš",
            "email": "andris@tests.lv",
            "phone": "29998877",
            "password": "manaParole1"
        })
        self.assertEqual(reg.status_code, 200)
        self.assertTrue(reg.get_json()["ok"])

        me = self.client.get("/api/auth/me").get_json()
        self.assertTrue(me["authenticated"])
        self.assertEqual(me["user"]["email"], "andris@tests.lv")

    def test_02_store_filter_new_and_used_parts(self):
        new_pcs = self.client.get("/api/pcs?condition=new").get_json()
        self.assertTrue(all(p["is_new"] == 1 for p in new_pcs))

        used_parts = self.client.get("/api/pcs?condition=used&item_type=Komponente").get_json()
        self.assertGreaterEqual(len(used_parts), 1)
        self.assertTrue(all(p["is_new"] == 0 and p["item_type"] == "Komponente" for p in used_parts))

    def test_03_vault_archive_upload_and_secret_admin(self):
        # Ielogojas kā klients un augšupielādē .zip / .rar arhīvu Seifā
        self.client.post("/api/auth/login", json={"email": "andris@tests.lv", "password": "manaParole1"})

        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as zf:
            zf.writestr("svarigi_dati.txt", "Testa saturs")
        buf.seek(0)

        up_res = self.client.post(
            "/api/vault/requests",
            data={
                "service_id": "archive_recovery",
                "notes": "Lūdzu pārbaudīt arhīvu",
                "archive_file": (buf, "dokumenti.zip")
            },
            content_type="multipart/form-data"
        )
        up_data = up_res.get_json()
        self.assertEqual(up_res.status_code, 200)
        self.assertTrue(up_data["ok"])
        self.assertTrue(up_data["ticket_code"].startswith("VF-"))

        # Klients pasūta preci
        self.client.post("/api/orders", json={"pc_id": 1, "note": "Ar piegādi"})

        # Slepenā administratora lapa un API
        admin_page = self.client.get("/bunkurs-admin")
        self.assertEqual(admin_page.status_code, 200)

        adm_login = self.client.post("/api/admin/login", json={"username": "admin", "password": "2026"})
        self.assertEqual(adm_login.status_code, 200)

        overview = self.client.get("/api/admin/overview").get_json()
        self.assertGreaterEqual(len(overview["orders"]), 1)
        self.assertGreaterEqual(len(overview["vault_requests"]), 1)
        self.assertEqual(overview["vault_requests"][0]["original_filename"], "dokumenti.zip")

    def test_04_configurator_and_diagnostics(self):
        opt = self.client.post("/api/configurator/optimize", json={"budget": 850, "goal": "gaming"}).get_json()
        self.assertLessEqual(opt["final_price"], 850)

        diag = self.client.post("/api/diagnostics/analyze", json={"text": "VIDEO_TDR_FAILURE"}).get_json()
        self.assertIn("GPU", diag["diagnosis"])


if __name__ == "__main__":
    unittest.main()