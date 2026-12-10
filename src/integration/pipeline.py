import sqlite3
from pathlib import Path
from src.api.equipment_client import EquipmentAPIClient
from src.api.drone_sim_client import DroneSimAPIClient
from src.database.seed import DEFAULT_DB_PATH


def assess_risk(sim: dict) -> tuple[str, str]:
    if sim["battery_drain_pct"] > 85 or sim["wind_limit_ms"] < 8.0:
        return (
            "высокий",
            "Критический режим: высокий разряд АКБ или слабая ветроустойчивость. Заявка заблокирована.",
        )
    return (
        "низкий",
        "Параметры в норме. Оборудование допущено к выполнению работ.",
    )


def save_simulation_to_db(sim: dict, db_path: str | Path = DEFAULT_DB_PATH) -> None:
    conn = sqlite3.connect(db_path)
    try:
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute(
            """INSERT INTO sim_results
               (id, equipment_id, flight_time_min, wind_limit_ms,
                coverage_ha_per_hour, battery_drain_pct, timestamp)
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
    finally:
        conn.close()


def run_sync_and_assess_scenario() -> list[dict]:
    """Сценарий 1: загрузка данных из обоих API и формирование объединённой сводки."""
    eq_client = EquipmentAPIClient()
    sim_client = DroneSimAPIClient()

    eq_resp = eq_client.fetch_equipment()
    sim_resp = sim_client.fetch_simulations()

    latest_by_eq = {}
    for sim in sim_resp["data"]:
        eq_id = sim["equipment_id"]
        if eq_id not in latest_by_eq or sim["timestamp"] > latest_by_eq[eq_id]["timestamp"]:
            latest_by_eq[eq_id] = sim

    summary = []
    for eq in eq_resp["data"]:
        sim = latest_by_eq.get(eq["id"])
        risk, rec = assess_risk(sim) if sim else ("нет данных", "Требуется прогон симуляции.")
        summary.append(
            {
                "equipment_id": eq["id"],
                "name": eq["name"],
                "category": eq["category"],
                "battery_drain_pct": sim["battery_drain_pct"] if sim else None,
                "wind_limit_ms": sim["wind_limit_ms"] if sim else None,
                "risk": risk,
                "recommendation": rec,
            }
        )
    return summary


def run_mission_dispatch_scenario(
    equipment_id: str,
    crop: str,
    area_ha: float,
    wind_ms: float,
    db_path: str | Path = DEFAULT_DB_PATH,
) -> dict:
    """Сценарий 2: прогон новой задачи в API симулятора -> запись в БД -> отправка заявки в API каталога."""
    eq_client = EquipmentAPIClient()
    sim_client = DroneSimAPIClient()

    eq = eq_client.get_equipment_by_id(equipment_id)
    sim_resp = sim_client.dispatch_simulation_task(
        equipment_id=eq["id"],
        payload_kg=eq["payload_kg"],
        wind_ms=wind_ms,
        area_ha=area_ha,
    )
    sim_data = sim_resp["data"]
    save_simulation_to_db(sim_data, db_path=db_path)

    risk, rec = assess_risk(sim_data)
    if risk == "низкий":
        order = eq_client.submit_selection_order(eq["id"], area_ha, crop)
        return {
            "status": "dispatched",
            "equipment": eq["name"],
            "simulation": sim_data,
            "risk": risk,
            "recommendation": rec,
            "order": order,
        }

    return {
        "status": "blocked_high_risk",
        "equipment": eq["name"],
        "simulation": sim_data,
        "risk": risk,
        "recommendation": rec,
        "order": None,
    }


if __name__ == "__main__":
    print("=== Сценарий 1: Синхронизация данных через API-адаптеры ===")
    for row in run_sync_and_assess_scenario():
        print(
            f"  {row['name']} ({row['equipment_id']}) | АКБ={row['battery_drain_pct']}% | "
            f"ветер={row['wind_limit_ms']} м/с | риск: {row['risk']}"
        )

    print("\n=== Сценарий 2а: Отправка миссии в штатных условиях (низкий риск) ===")
    ok_res = run_mission_dispatch_scenario("eq-003", crop="пшеница", area_ha=10.0, wind_ms=5.0)
    print(f"  Статус: {ok_res['status']} | Оборудование: {ok_res['equipment']}")
    print(f"  Симуляция: {ok_res['simulation']['id']} (АКБ={ok_res['simulation']['battery_drain_pct']}%)")
    print(f"  Заявка в API: {ok_res['order']['order_id']}, стоимость={ok_res['order']['estimated_cost']} руб.")

    print("\n=== Сценарий 2б: Отправка миссии при высокой нагрузке (высокий риск) ===")
    bad_res = run_mission_dispatch_scenario("eq-001", crop="кукуруза", area_ha=22.0, wind_ms=10.0)
    print(f"  Статус: {bad_res['status']} | Оборудование: {bad_res['equipment']}")
    print(f"  Симуляция: {bad_res['simulation']['id']} (АКБ={bad_res['simulation']['battery_drain_pct']}%)")
    print(f"  Решение: {bad_res['recommendation']}")