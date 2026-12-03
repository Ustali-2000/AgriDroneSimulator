import sqlite3
from pathlib import Path
from src.equipment_store.adapter import load_equipment
from src.drone_sim.adapter import load_sim_results

DEFAULT_DB_PATH = Path("data/agri_system.sqlite3")

SCHEMA_SQL = """
PRAGMA foreign_keys = ON;

DROP TABLE IF EXISTS equipment_tags;
DROP TABLE IF EXISTS tags;
DROP TABLE IF EXISTS sim_results;
DROP TABLE IF EXISTS equipment;

CREATE TABLE equipment (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    category TEXT NOT NULL,
    payload_kg REAL NOT NULL CHECK (payload_kg > 0),
    cost_per_ha REAL NOT NULL CHECK (cost_per_ha > 0)
);

CREATE TABLE sim_results (
    id TEXT PRIMARY KEY,
    equipment_id TEXT NOT NULL,
    flight_time_min INTEGER NOT NULL CHECK (flight_time_min > 0),
    wind_limit_ms REAL NOT NULL CHECK (wind_limit_ms > 0),
    coverage_ha_per_hour REAL NOT NULL CHECK (coverage_ha_per_hour > 0),
    battery_drain_pct INTEGER NOT NULL CHECK (battery_drain_pct BETWEEN 0 AND 100),
    timestamp TEXT NOT NULL,
    FOREIGN KEY (equipment_id) REFERENCES equipment(id) ON DELETE CASCADE
);

CREATE TABLE tags (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE
);

CREATE TABLE equipment_tags (
    equipment_id TEXT NOT NULL,
    tag_id INTEGER NOT NULL,
    PRIMARY KEY (equipment_id, tag_id),
    FOREIGN KEY (equipment_id) REFERENCES equipment(id) ON DELETE CASCADE,
    FOREIGN KEY (tag_id) REFERENCES tags(id) ON DELETE CASCADE
);

CREATE INDEX idx_sim_equipment_time ON sim_results (equipment_id, timestamp);
"""


def seed_database(db_path: str | Path = DEFAULT_DB_PATH) -> tuple[int, int, int]:
    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)

    equipment_list = load_equipment()
    sim_list = load_sim_results()
    print(f"Загружено из JSON: оборудования={len(equipment_list)}, симуляций={len(sim_list)}")

    conn = sqlite3.connect(db_path)
    try:
        conn.executescript(SCHEMA_SQL)
        cur = conn.cursor()

        for eq in equipment_list:
            cur.execute(
                "INSERT INTO equipment (id, name, category, payload_kg, cost_per_ha) VALUES (?, ?, ?, ?, ?)",
                (eq["id"], eq["name"], eq["category"], eq["payload_kg"], eq["cost_per_ha"]),
            )
            for tag_name in eq["tags"]:
                cur.execute("INSERT OR IGNORE INTO tags (name) VALUES (?)", (tag_name,))
                cur.execute("SELECT id FROM tags WHERE name = ?", (tag_name,))
                tag_id = cur.fetchone()[0]
                cur.execute(
                    "INSERT OR IGNORE INTO equipment_tags (equipment_id, tag_id) VALUES (?, ?)",
                    (eq["id"], tag_id),
                )

        for sim in sim_list:
            cur.execute(
                """INSERT INTO sim_results
                   (id, equipment_id, flight_time_min, wind_limit_ms, coverage_ha_per_hour, battery_drain_pct, timestamp)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (
                    sim["id"],
                    sim["equipment_id"],
                    sim["flight_time_min"],
                    sim["wind_limit_ms"],
                    sim["coverage_ha_per_hour"],
                    sim["battery_drain_pct"],
                    sim["timestamp"],
                ),
            )

        conn.commit()

        eq_ids = [row[0] for row in cur.execute("SELECT id FROM equipment ORDER BY id").fetchall()]
        eq_count = cur.execute("SELECT COUNT(*) FROM equipment").fetchone()[0]
        sim_count = cur.execute("SELECT COUNT(*) FROM sim_results").fetchone()[0]
        tags_count = cur.execute("SELECT COUNT(*) FROM tags").fetchone()[0]

        print(f"Оборудование в базе: {eq_ids}")
        print(f"База создана: {db_path.resolve()}")
        print(f"Импортировано оборудования: {eq_count}; симуляций: {sim_count}; тегов: {tags_count}")
        return eq_count, sim_count, tags_count
    finally:
        conn.close()


if __name__ == "__main__":
    seed_database()