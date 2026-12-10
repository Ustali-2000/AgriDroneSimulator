import sqlite3
import tempfile
import unittest
from pathlib import Path

from src.api.equipment_client import EquipmentAPIClient
from src.api.drone_sim_client import DroneSimAPIClient
from src.algorithms.matching import search_equipment, sort_equipment, recommend_equipment
from src.database.seed import seed_database
from src.database.queries import search_equipment_by_name
from src.integration.pipeline import (
    run_sync_and_assess_scenario,
    run_mission_dispatch_scenario,
)


class TestSystemScenarios(unittest.TestCase):
    """Сквозные, граничные и негативные тестовые сценарии для ЛР № 6."""

    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp_dir.name) / "system_lr6.sqlite3"
        seed_database(self.db_path)
        self.eq_client = EquipmentAPIClient()
        self.sim_client = DroneSimAPIClient()

    def tearDown(self):
        self.tmp_dir.cleanup()

    # 1. Сквозной сценарий (End-to-End): API -> Подбор -> Симуляция -> SQLite -> Заявка
    def test_e2e_recommend_dispatch_and_persist(self):
        eq_list = self.eq_client.fetch_equipment()["data"]
        sim_list = self.sim_client.fetch_simulations()["data"]

        recommended = recommend_equipment(eq_list, sim_list, max_cost_per_ha=500, wind_ms=8.0)
        self.assertGreaterEqual(len(recommended), 1)
        best_id = recommended[0]["equipment_id"]

        res = run_mission_dispatch_scenario(
            best_id, crop="пшеница", area_ha=10.0, wind_ms=5.0, db_path=self.db_path
        )
        self.assertEqual(res["status"], "dispatched")
        self.assertIsNotNone(res["order"])

        conn = sqlite3.connect(self.db_path)
        saved = conn.execute(
            "SELECT id FROM sim_results WHERE id = ?", (res["simulation"]["id"],)
        ).fetchone()
        conn.close()
        self.assertIsNotNone(saved)

    # 2. Сквозной сценарий блокировки высокого риска с сохранением телеметрии в БД
    def test_e2e_high_risk_blocks_order_but_logs_telemetry(self):
        res = run_mission_dispatch_scenario(
            "eq-001", crop="кукуруза", area_ha=22.0, wind_ms=10.0, db_path=self.db_path
        )
        self.assertEqual(res["status"], "blocked_high_risk")
        self.assertIsNone(res["order"])

        conn = sqlite3.connect(self.db_path)
        count = conn.execute("SELECT COUNT(*) FROM sim_results").fetchone()[0]
        conn.close()
        self.assertEqual(count, 5)

    # 3. Согласованность оценки риска между пайплайном и данными в SQLite
    def test_risk_consistency_pipeline_vs_sqlite(self):
        summary = run_sync_and_assess_scenario()
        pipeline_high_risk = {item["equipment_id"] for item in summary if item["risk"] == "высокий"}

        conn = sqlite3.connect(self.db_path)
        rows = conn.execute(
            "SELECT DISTINCT equipment_id FROM sim_results WHERE battery_drain_pct > 85 OR wind_limit_ms < 8.0"
        ).fetchall()
        conn.close()
        db_high_risk = {r[0] for r in rows}

        self.assertEqual(pipeline_high_risk, db_high_risk)
        self.assertEqual(len(db_high_risk), 3)

    # 4. Негативный тест API: несуществующий ID оборудования
    def test_api_unknown_equipment_id_raises(self):
        with self.assertRaises(ValueError):
            self.eq_client.get_equipment_by_id("eq-404")

    # 5. Негативный тест API: некорректные параметры полётного задания
    def test_api_invalid_simulation_params_raise(self):
        with self.assertRaises(ValueError):
            self.sim_client.dispatch_simulation_task("eq-001", payload_kg=-5, wind_ms=4.0, area_ha=10.0)

    # 6. Граничный случай: экстремальный ветер и отсутствие совпадений
    def test_boundary_extreme_wind_and_empty_search(self):
        eq_list = self.eq_client.fetch_equipment()["data"]
        sim_list = self.sim_client.fetch_simulations()["data"]
        self.assertEqual(recommend_equipment(eq_list, sim_list, max_cost_per_ha=1000, wind_ms=40.0), [])
        self.assertEqual(search_equipment_by_name("НесуществующийДрон", self.db_path), [])
        self.assertEqual(search_equipment(eq_list, query="НетТакого"), [])

    # 7. Целостность SQLite: ограничение CHECK (battery_drain_pct > 100)
    def test_db_check_constraint_rejects_invalid_battery(self):
        conn = sqlite3.connect(self.db_path)
        conn.execute("PRAGMA foreign_keys = ON;")
        with self.assertRaises(sqlite3.IntegrityError):
            conn.execute(
                """INSERT INTO sim_results
                   (id, equipment_id, flight_time_min, wind_limit_ms,
                    coverage_ha_per_hour, battery_drain_pct, timestamp)
                   VALUES ('sim-bad', 'eq-001', 20, 10.0, 5.0, 150, '2026-12-10T10:00:00Z')"""
            )
        conn.close()

    # 8. Целостность SQLite: ограничение FOREIGN KEY (симуляция без оборудования)
    def test_db_foreign_key_rejects_orphan_simulation(self):
        conn = sqlite3.connect(self.db_path)
        conn.execute("PRAGMA foreign_keys = ON;")
        with self.assertRaises(sqlite3.IntegrityError):
            conn.execute(
                """INSERT INTO sim_results
                   (id, equipment_id, flight_time_min, wind_limit_ms,
                    coverage_ha_per_hour, battery_drain_pct, timestamp)
                   VALUES ('sim-orphan', 'eq-404', 20, 10.0, 5.0, 50, '2026-12-10T10:00:00Z')"""
            )
        conn.close()

    # 9. Каскадное удаление в SQLite (ON DELETE CASCADE)
    def test_db_cascade_delete_removes_related_simulations(self):
        conn = sqlite3.connect(self.db_path)
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute("DELETE FROM equipment WHERE id = 'eq-001'")
        conn.commit()
        remaining = conn.execute(
            "SELECT COUNT(*) FROM sim_results WHERE equipment_id = 'eq-001'"
        ).fetchone()[0]
        conn.close()
        self.assertEqual(remaining, 0)


if __name__ == "__main__":
    unittest.main()