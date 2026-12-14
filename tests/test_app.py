import os
import tempfile
import unittest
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

    def test_01_homepage_and_certificate_render(self):
        res = self.client.get("/")
        self.assertEqual(res.status_code, 200)
        self.assertIn("Bunkurs AI", res.get_data(as_text=True))

        cert_res = self.client.get("/certificate/1")
        self.assertEqual(cert_res.status_code, 200)
        self.assertIn("Cinebench R23", cert_res.get_data(as_text=True))

    def test_02_pcs_filter_and_sort(self):
        res = self.client.get("/api/pcs?q=RTX&sort=price_asc")
        data = res.get_json()
        self.assertEqual(res.status_code, 200)
        self.assertGreaterEqual(len(data), 1)
        self.assertTrue(all("RTX" in pc["specs"] for pc in data))

    def test_03_configurator_1080p_and_1440p_fps(self):
        res = self.client.post("/api/configurator/evaluate", json={
            "cpu": "r7-5800x",
            "gpu": "rtx4070",
            "ram": "32gb",
            "storage": "1tb",
            "psu_case": "750w",
            "promo_code": "BUNKURS10"
        })
        data = res.get_json()
        self.assertEqual(res.status_code, 200)
        self.assertTrue(data["promo_valid"])
        self.assertLess(data["final_price"], data["subtotal"])
        self.assertEqual(len(data["fps"]), 4)
        self.assertIn("fps_1440", data["fps"][0])
        self.assertTrue(data["balance"]["balanced"])

    def test_04_repair_ticket_and_printable_receipt(self):
        create_res = self.client.post("/api/repairs", json={
            "customer_name": "Tests Klients",
            "contact": "20001111",
            "device": "ASUS ZenBook",
            "service_type": "Klātienē",
            "preferred_time": "2026-12-20T14:30",
            "problem": "Nestrādā USB-C ports"
        })
        created = create_res.get_json()
        self.assertTrue(created["ok"])
        code = created["code"]

        track_res = self.client.get(f"/api/repairs/track/{code}")
        tracked = track_res.get_json()
        self.assertEqual(track_res.status_code, 200)
        self.assertEqual(tracked["preferred_time"], "2026-12-20 14:30")

        receipt_res = self.client.get(f"/receipt/{code}")
        self.assertEqual(receipt_res.status_code, 200)
        self.assertIn("ASUS ZenBook", receipt_res.get_data(as_text=True))

    def test_05_vault_auth_analytics_and_csv(self):
        unauth = self.client.get("/api/vault/analytics")
        self.assertEqual(unauth.status_code, 401)

        ok_pin = self.client.post("/api/vault/login", json={"pin": "2026"})
        self.assertEqual(ok_pin.status_code, 200)

        analytics_res = self.client.get("/api/vault/analytics")
        analytics = analytics_res.get_json()
        self.assertEqual(analytics_res.status_code, 200)
        self.assertIn("repairs_by_status", analytics)

        csv_res = self.client.get("/api/export/repairs.csv")
        self.assertEqual(csv_res.status_code, 200)
        self.assertIn("DB-1001", csv_res.get_data(as_text=True))

    def test_06_ai_assistant_recommendations_and_tracking(self):
        pc_res = self.client.post("/api/ai/chat", json={"message": "Iesaki datoru spēlēm līdz 700 €"})
        pc_data = pc_res.get_json()
        self.assertEqual(pc_res.status_code, 200)
        self.assertEqual(pc_data["intent"], "pc_recommendation")
        self.assertGreaterEqual(len(pc_data["cards"]), 1)

        rep_res = self.client.post("/api/ai/chat", json={"message": "Kāds ir statuss kodam DB-1001?"})
        rep_data = rep_res.get_json()
        self.assertEqual(rep_data["intent"], "track_repair")
        self.assertIn("DB-1001", rep_data["reply"])


if __name__ == "__main__":
    unittest.main()