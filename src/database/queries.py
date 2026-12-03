import sqlite3
from pathlib import Path
from src.database.seed import DEFAULT_DB_PATH


def get_latest_simulations(db_path: str | Path = DEFAULT_DB_PATH) -> list[tuple]:
    conn = sqlite3.connect(db_path)
    try:
        return conn.execute(
            """
            SELECT e.name, e.category, s.battery_drain_pct, s.wind_limit_ms
            FROM equipment e
            JOIN sim_results s ON s.equipment_id = e.id
            WHERE s.timestamp = (
                SELECT MAX(s2.timestamp) FROM sim_results s2 WHERE s2.equipment_id = e.id
            )
            ORDER BY e.id
            """
        ).fetchall()
    finally:
        conn.close()


def get_high_risk_equipment(db_path: str | Path = DEFAULT_DB_PATH) -> list[tuple]:
    conn = sqlite3.connect(db_path)
    try:
        return conn.execute(
            """
            SELECT e.name, s.battery_drain_pct, s.wind_limit_ms
            FROM equipment e
            JOIN sim_results s ON s.equipment_id = e.id
            WHERE s.battery_drain_pct > 85 OR s.wind_limit_ms < 8.0
            ORDER BY s.battery_drain_pct DESC
            """
        ).fetchall()
    finally:
        conn.close()


def search_equipment_by_name(query: str, db_path: str | Path = DEFAULT_DB_PATH) -> list[tuple]:
    conn = sqlite3.connect(db_path)
    try:
        return conn.execute(
            "SELECT name, category, cost_per_ha FROM equipment WHERE name LIKE ? ORDER BY id",
            (f"%{query}%",),
        ).fetchall()
    finally:
        conn.close()


def get_stats_by_category(db_path: str | Path = DEFAULT_DB_PATH) -> list[tuple]:
    conn = sqlite3.connect(db_path)
    try:
        return conn.execute(
            "SELECT category, COUNT(*) FROM equipment GROUP BY category ORDER BY COUNT(*) DESC"
        ).fetchall()
    finally:
        conn.close()


def get_sim_counts_per_equipment(db_path: str | Path = DEFAULT_DB_PATH) -> list[tuple]:
    conn = sqlite3.connect(db_path)
    try:
        return conn.execute(
            """
            SELECT e.name, COUNT(s.id)
            FROM equipment e
            LEFT JOIN sim_results s ON s.equipment_id = e.id
            GROUP BY e.id
            ORDER BY e.id
            """
        ).fetchall()
    finally:
        conn.close()


if __name__ == "__main__":
    print("=== Оборудование с последней симуляцией ===")
    for name, category, drain, wind in get_latest_simulations():
        print(f"  {name}: разряд АКБ={drain}%  ветер={wind} м/с  [{category}]")

    high_risk = get_high_risk_equipment()
    print("\n=== Оборудование с высоким риском ===")
    print(f"Найдено: {len(high_risk)}")
    for name, drain, wind in high_risk:
        print(f"  - {name}: разряд АКБ={drain}%  ветер={wind} м/с")

    print('\n=== Поиск "Agro" ===')
    for name, category, cost in search_equipment_by_name("Agro"):
        print(f"  {name} ({category}, {cost} руб/га)")

    print("\n=== Статистика по категориям работ ===")
    for category, count in get_stats_by_category():
        print(f"  {category}: {count}")

    print("\n=== Количество симуляций на оборудование ===")
    for name, count in get_sim_counts_per_equipment():
        print(f"  {name}: {count}")