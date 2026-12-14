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

    def test_01_homepage_and_qr_certificate(self):
        res = self.client.get("/")
        self.assertEqual(res.status_code, 200)
        self.assertIn("Bunkurs AI", res.get_data(as_text=True))

        cert_res = self.client.get("/certificate/1")
        html = cert_res.get_data(as_text=True)
        self.assertEqual(cert_res.status_code, 200)
        self.assertIn("Cinebench R23", html)
        self.assertIn("<svg", html)

    def test_02_pcs_filter_and_sort(self):
        res = self.client.get("/api/pcs?q=RTX&sort=price_asc")
        data = res.get_json()
        self.assertEqual(res.status_code, 200)
        self.assertGreaterEqual(len(data), 1)
        self.assertTrue(all("RTX" in pc["specs"] for pc in data))

    def test_03_configurator_evaluate_and_ai_optimizer(self):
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
        self.assertEqual(len(data["fps"]), 4)
        self.assertIn("fps_1440", data["fps"][0])

        opt_res = self.client.post("/api/configurator/optimize", json={
            "budget": 800,
            "goal": "gaming"
        })
        opt = opt_res.get_json()
        self.assertEqual(opt_res.status_code, 200)
        self.assertLessEqual(opt["final_price"], 800)
        self.assertIn("selection", opt)

    def test_04_bsod_diagnostics_and_ps1_script(self):
        diag_res = self.client.post("/api/diagnostics/analyze", json={
            "text": "Stop code: VIDEO_TDR_FAILURE (nvlddmkm.sys)\nModelis: ASUS ROG Zephyrus"
        })
        diag = diag_res.get_json()
        self.assertEqual(diag_res.status_code, 200)
        self.assertIn("GPU", diag["diagnosis"])
        self.assertEqual(diag["device_guess"], "ASUS ROG Zephyrus")

        ps_res = self.client.get("/api/diagnostics/script.ps1")
        self.assertEqual(ps_res.status_code, 200)
        self.assertIn("bunkurs_diagnostika.txt", ps_res.get_data(as_text=True))

    def test_05_repair_qr_receipt_and_live_queue(self):
        live_res = self.client.get("/api/workshop/live")
        live = live_res.get_json()
        self.assertEqual(live_res.status_code, 200)
        self.assertIn("est_wait_hours", live)

        receipt_res = self.client.get("/receipt/DB-1001")
        html = receipt_res.get_data(as_text=True)
        self.assertEqual(receipt_res.status_code, 200)
        self.assertIn("DB-1001", html)
        self.assertIn("<svg", html)

    def test_06_vault_analytics_and_ai_chat(self):
        ok_pin = self.client.post("/api/vault/login", json={"pin": "2026"})
        self.assertEqual(ok_pin.status_code, 200)

        analytics_res = self.client.get("/api/vault/analytics")
        self.assertEqual(analytics_res.status_code, 200)

        pc_res = self.client.post("/api/ai/chat", json={"message": "Iesaki datoru spēlēm līdz 700 €"})
        pc_data = pc_res.get_json()
        self.assertEqual(pc_data["intent"], "pc_recommendation")
        self.assertGreaterEqual(len(pc_data["cards"]), 1)


if __name__ == "__main__":
    unittest.main()