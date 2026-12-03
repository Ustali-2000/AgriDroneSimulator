import unittest
from src.equipment_store.adapter import load_equipment
from src.drone_sim.adapter import load_sim_results
from src.integration.service import build_passports, filter_by_tag, get_high_risk


class TestAgriIntegration(unittest.TestCase):
    def setUp(self):
        self.equipment = load_equipment()
        self.sims = load_sim_results()
        self.passports = build_passports(self.equipment, self.sims)

    def test_load_sources(self):
        self.assertEqual(len(self.equipment), 4)
        self.assertEqual(len(self.sims), 4)
        self.assertEqual(self.equipment[0]["source"], "equipment_store")
        self.assertEqual(self.sims[0]["source"], "drone_sim")

    def test_build_passports(self):
        self.assertEqual(len(self.passports), 4)
        self.assertIsNotNone(self.passports[0]["last_simulation"])

    def test_filter_by_tag(self):
        sprayers = filter_by_tag(self.passports, "опрыскивание")
        self.assertEqual(len(sprayers), 2)

    def test_high_risk_detection(self):
        high_risk = get_high_risk(self.passports)
        names = [p["name"] for p in high_risk]
        self.assertIn("AgroDrone T40", names)
        self.assertIn("ScoutAgro Mini", names)
        self.assertIn("SeedDrop V3", names)

    def test_sort_by_cost(self):
        sorted_eq = sorted(self.passports, key=lambda x: x["cost_per_ha"])
        self.assertEqual(sorted_eq[0]["name"], "ScoutAgro Mini")


if __name__ == "__main__":
    unittest.main()