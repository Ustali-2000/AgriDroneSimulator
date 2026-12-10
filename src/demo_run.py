import sqlite3
import tempfile
from pathlib import Path

from src.api.equipment_client import EquipmentAPIClient
from src.api.drone_sim_client import DroneSimAPIClient
from src.algorithms.matching import recommend_equipment, sort_equipment
from src.database.seed import seed_database
from src.integration.pipeline import run_mission_dispatch_scenario


def run_full_demo() -> None:
    print("=== ДЕМОНСТРАЦИЯ РАБОТЫ ИНТЕГРАЦИОННОЙ СИСТЕМЫ AGRIDRONESIMULATOR ===\n")

    with tempfile.TemporaryDirectory() as tmp:
        db_path = Path(tmp) / "demo_agri.sqlite3"
        print("[Шаг 1] Инициализация и заполнение БД SQLite...")
        seed_database(db_path)

        eq_client = EquipmentAPIClient()
        sim_client = DroneSimAPIClient()

        print("\n[Шаг 2] Загрузка данных через API-адаптеры...")
        equipment = eq_client.fetch_equipment()["data"]
        simulations = sim_client.fetch_simulations()["data"]
        print(f"  Получено моделей оборудования: {len(equipment)}, прогонов симуляции: {len(simulations)}")

        print("\n[Шаг 3] Многокритериальный подбор оборудования (бюджет <= 500 руб/га, ветер 8 м/с)...")
        ranked = recommend_equipment(equipment, simulations, max_cost_per_ha=500, wind_ms=8.0)
        best = ranked[0]
        print(
            f"  Рекомендована модель: {best['name']} ({best['equipment_id']}) | "
            f"балл={best['score']} | риск={best['risk']} | цена={best['cost_per_ha']} руб/га"
        )

        print("\n[Шаг 4] Запуск миссии в симуляторе и оформление заявки (штатный режим)...")
        ok_mission = run_mission_dispatch_scenario(
            best["equipment_id"], crop="подсолнечник", area_ha=10.0, wind_ms=5.0, db_path=db_path
        )
        print(
            f"  Статус: {ok_mission['status']} | симуляция: {ok_mission['simulation']['id']} "
            f"(АКБ={ok_mission['simulation']['battery_drain_pct']}%) | "
            f"заявка: {ok_mission['order']['order_id']} ({ok_mission['order']['estimated_cost']} руб.)"
        )

        print("\n[Шаг 5] Попытка запуска перегруженной миссии (контроль блокировки риска)...")
        heaviest = sort_equipment(equipment, by="payload_kg", reverse=True)[0]
        bad_mission = run_mission_dispatch_scenario(
            heaviest["id"], crop="кукуруза", area_ha=22.0, wind_ms=10.0, db_path=db_path
        )
        print(
            f"  Модель: {heaviest['name']} | статус: {bad_mission['status']} | "
            f"АКБ={bad_mission['simulation']['battery_drain_pct']}% | заявка: {bad_mission['order']}"
        )

        conn = sqlite3.connect(db_path)
        total_sims = conn.execute("SELECT COUNT(*) FROM sim_results").fetchone()[0]
        conn.close()
        print(f"\n[Итог] Всего записей симуляций в БД после демонстрации: {total_sims} (было 4, добавлено 2).")


if __name__ == "__main__":
    run_full_demo()