import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import app
from services import ASSEMBLY_FEE, PC_PARTS, apply_promo


class ConfiguratorExtraTestCase(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()

    def test_heavy_build_triggers_psu_warning_and_4k(self):
        res = self.client.post("/api/configurator/evaluate", json={
            "cpu": "i7-13700f",
            "gpu": "rtx4070",
            "ram": "64gb",
            "storage": "2tb",
            "psu_case": "600w",
            "promo_code": ""
        })
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertGreater(data["psu_pct"], 80)
        self.assertGreaterEqual(data["recommended_psu"], 750)
        self.assertEqual(data["recommended_psu_id"], "750w")
        self.assertTrue(any("barošanas bloku" in w for w in data["warnings"]))
        self.assertTrue(all("fps_4k" in row for row in data["fps"]))

    def test_bottleneck_and_upgrade_hint_fields(self):
        res = self.client.post("/api/configurator/evaluate", json={
            "cpu": "i5-12400f",
            "gpu": "rtx4070",
            "ram": "16gb",
            "storage": "500gb",
            "psu_case": "600w",
            "promo_code": ""
        })
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertFalse(data["balance"]["balanced"])
        hint = data["upgrade_hint"]
        self.assertIsInstance(hint, dict)
        for key in ("slot", "part_id", "extra_price", "total_extra_price", "recommended_psu_id"):
            self.assertIn(key, hint)

    def test_promo_matches_apply_promo(self):
        res = self.client.post("/api/configurator/evaluate", json={
            "cpu": "r7-5800x",
            "gpu": "rtx4060",
            "ram": "32gb",
            "storage": "1tb",
            "psu_case": "600w",
            "promo_code": "BUNKURS10"
        })
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        expected = apply_promo(data["subtotal"], "BUNKURS10")
        self.assertTrue(data["promo_entered"])
        self.assertEqual(data["promo_valid"], expected["valid"])
        self.assertEqual(data["discount"], expected["discount"])
        self.assertEqual(data["final_price"], expected["final_price"])

    def test_optimize_respects_psu_limit_and_ceiling_note(self):
        max_build = sum(max(p["price"] for p in PC_PARTS[k]) for k in ("cpu", "gpu", "ram", "storage", "psu_case")) + ASSEMBLY_FEE
        res = self.client.post("/api/configurator/optimize", json={
            "budget": max_build + 150,
            "goal": "gaming",
            "promo_code": ""
        })
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertLessEqual(data["psu_pct"], 80)
        self.assertIn(str(max_build), data["reason"])

    def test_invalid_payloads_return_400(self):
        r1 = self.client.post("/api/configurator/evaluate", data="not-json", content_type="application/json")
        self.assertEqual(r1.status_code, 400)
        r2 = self.client.post("/api/configurator/optimize", json={"budget": "abc"})
        self.assertEqual(r2.status_code, 400)



    def test_ram_and_ssd_certificate_metrics(self):
        from services import generate_pc_benchmark
        ram_cert = generate_pc_benchmark({"id": 7, "name": "Kingston Fury 32GB DDR4", "price": 89, "category": "Komponentes", "specs": "DDR4 3200MHz", "is_new": True})
        self.assertIn("MemTest86", str(ram_cert["cinebench_r23"]))
        self.assertNotIn("Arctic MX-6", ram_cert["thermal_paste"])
        ssd_cert = generate_pc_benchmark({"id": 8, "name": "Samsung 980 PRO 1TB NVMe SSD", "price": 99, "category": "Komponentes", "specs": "NVMe Gen4", "is_new": True})
        self.assertIn("MB/s", str(ssd_cert["cinebench_r23"]))

if __name__ == "__main__":
    unittest.main()
