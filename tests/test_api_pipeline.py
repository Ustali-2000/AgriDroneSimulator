import sqlite3
import tempfile
import unittest
from pathlib import Path
from src.api.equipment_client import EquipmentAPIClient
from src.api.drone_sim_client import DroneSimAPIClient
from src.database.seed import seed_database
from src.integration.pipeline import (
    run_sync_and_assess_scenario,
    run_mission_dispatch_scenario,
)


class TestApiAndPipeline(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp_dir.name) / "test_lr4.sqlite3"
        seed_database(self.db_path)

    def tearDown(self):
        self.tmp_dir.cleanup()

    def test_equipment_api_fetch_and_filter(self):
        client = EquipmentAPIClient()
        resp = client.fetch_equipment(category="опрыскивание")
        self.assertEqual(resp["status"], 200)
        self.assertEqual(resp["count"], 2)

    def test_equipment_api_submit_order(self):
        client = EquipmentAPIClient()
        order = client.submit_selection_order("eq-003", field_area_ha=10.0, crop="пшеница")
        self.assertEqual(order["status"], 201)
        self.assertGreater(order["estimated_cost"], 0)

    def test_drone_sim_api_dispatch(self):
        client = DroneSimAPIClient()
        resp = client.dispatch_simulation_task("eq-003", payload_kg=20, wind_ms=4.0, area_ha=8.0)
        self.assertEqual(resp["status"], 201)
        self.assertEqual(resp["data"]["source"], "drone_sim")

    def test_sync_scenario_returns_all_models(self):
        summary = run_sync_and_assess_scenario()
        self.assertEqual(len(summary), 4)

    def test_mission_dispatch_low_risk_saves_to_db_and_creates_order(self):
        result = run_mission_dispatch_scenario(
            "eq-003", crop="пшеница", area_ha=10.0, wind_ms=5.0, db_path=self.db_path
        )
        self.assertEqual(result["status"], "dispatched")
        self.assertIsNotNone(result["order"])

        conn = sqlite3.connect(self.db_path)
        count = conn.execute("SELECT COUNT(*) FROM sim_results").fetchone()[0]
        conn.close()
        self.assertEqual(count, 5)

    def test_mission_dispatch_high_risk_blocks_order(self):
        result = run_mission_dispatch_scenario(
            "eq-001", crop="кукуруза", area_ha=22.0, wind_ms=10.0, db_path=self.db_path
        )
        self.assertEqual(result["status"], "blocked_high_risk")
        self.assertIsNone(result["order"])


if __name__ == "__main__":
    unittest.main()