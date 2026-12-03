import sqlite3
import tempfile
import unittest
from pathlib import Path
from src.database.seed import seed_database
from src.database.queries import (
    get_high_risk_equipment,
    search_equipment_by_name,
    get_stats_by_category,
)


class TestDatabase(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp_dir.name) / "test_agri.sqlite3"
        seed_database(self.db_path)

    def tearDown(self):
        self.tmp_dir.cleanup()

    def test_equipment_count(self):
        conn = sqlite3.connect(self.db_path)
        count = conn.execute("SELECT COUNT(*) FROM equipment").fetchone()[0]
        conn.close()
        self.assertEqual(count, 4)

    def test_sim_results_count(self):
        conn = sqlite3.connect(self.db_path)
        count = conn.execute("SELECT COUNT(*) FROM sim_results").fetchone()[0]
        conn.close()
        self.assertEqual(count, 4)

    def test_tags_exist(self):
        conn = sqlite3.connect(self.db_path)
        count = conn.execute("SELECT COUNT(*) FROM tags").fetchone()[0]
        conn.close()
        self.assertEqual(count, 9)

    def test_high_risk(self):
        rows = get_high_risk_equipment(self.db_path)
        names = [r[0] for r in rows]
        self.assertEqual(len(rows), 3)
        self.assertIn("AgroDrone T40", names)
        self.assertIn("ScoutAgro Mini", names)
        self.assertIn("SeedDrop V3", names)

    def test_search_agro(self):
        rows = search_equipment_by_name("Agro", self.db_path)
        names = [r[0] for r in rows]
        self.assertEqual(len(rows), 2)
        self.assertIn("AgroDrone T40", names)
        self.assertIn("ScoutAgro Mini", names)

    def test_stats(self):
        stats = dict(get_stats_by_category(self.db_path))
        self.assertEqual(stats["опрыскивание"], 2)
        self.assertEqual(stats["мониторинг"], 1)
        self.assertEqual(stats["посев"], 1)


if __name__ == "__main__":
    unittest.main()