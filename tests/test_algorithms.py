import tempfile
import unittest
from pathlib import Path
from src.equipment_store.adapter import load_equipment
from src.drone_sim.adapter import load_sim_results
from src.algorithms.matching import search_equipment, sort_equipment, recommend_equipment
from src.algorithms.resilience import generate_synthetic_dataset
from src.database.seed import seed_database
from src.database.queries import search_equipment_by_name


class TestAlgorithmsAndResilience(unittest.TestCase):
    def setUp(self):
        self.equipment = load_equipment()
        self.sims = load_sim_results()

    def test_search_by_crop_and_category(self):
        res_cat = search_equipment(self.equipment, category="опрыскивание")
        res_crop = search_equipment(self.equipment, crop="пшеница")
        self.assertEqual(len(res_cat), 2)
        self.assertGreaterEqual(len(res_crop), 1)

    def test_sort_by_payload_desc(self):
        res = sort_equipment(self.equipment, by="payload_kg", reverse=True)
        payloads = [item["payload_kg"] for item in res]
        self.assertEqual(payloads, sorted(payloads, reverse=True))

    def test_sort_invalid_field_raises(self):
        with self.assertRaises(ValueError):
            sort_equipment(self.equipment, by="unknown_field")

    def test_recommend_excludes_high_risk(self):
        res = recommend_equipment(
            self.equipment, self.sims, max_cost_per_ha=500, wind_ms=8.0
        )
        self.assertEqual(len(res), 1)
        self.assertEqual(res[0]["name"], "FieldSprayer X2")

    def test_recommend_invalid_budget_raises(self):
        with self.assertRaises(ValueError):
            recommend_equipment(self.equipment, self.sims, max_cost_per_ha=-100, wind_ms=5.0)

    def test_sql_injection_protection(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "sec.sqlite3"
            seed_database(db_path)
            res = search_equipment_by_name("' OR '1'='1", db_path)
            self.assertEqual(res, [])

    def test_large_dataset_matching(self):
        eq_big, sim_big = generate_synthetic_dataset(2000)
        res = recommend_equipment(eq_big, sim_big, crop="пшеница", max_cost_per_ha=400, wind_ms=8.0)
        self.assertGreater(len(res), 0)
        scores = [r["score"] for r in res]
        self.assertEqual(scores, sorted(scores, reverse=True))


if __name__ == "__main__":
    unittest.main()