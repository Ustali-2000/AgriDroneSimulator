import time
import tempfile
from pathlib import Path
from src.algorithms.matching import search_equipment, sort_equipment, recommend_equipment
from src.database.seed import seed_database
from src.database.queries import search_equipment_by_name


def generate_synthetic_dataset(size: int = 10000) -> tuple[list[dict], list[dict]]:
    equipment = []
    sims = []
    for i in range(size):
        eq_id = f"eq-{i:05d}"
        equipment.append(
            {
                "id": eq_id,
                "name": f"AgroUnit-{i}",
                "category": "опрыскивание" if i % 2 == 0 else "посев",
                "payload_kg": 10 + (i % 40),
                "cost_per_ha": 150 + (i % 400),
                "supported_crops": ["пшеница", "кукуруза"],
                "tags": ["автопилот", "тест"],
            }
        )
        sims.append(
            {
                "id": f"sim-{i:05d}",
                "equipment_id": eq_id,
                "flight_time_min": 25,
                "wind_limit_ms": 6.0 + (i % 8),
                "coverage_ha_per_hour": 8.0 + (i % 10),
                "battery_drain_pct": 40 + (i % 55),
                "timestamp": "2026-12-10T12:00:00Z",
            }
        )
    return equipment, sims


def run_resilience_analysis() -> None:
    print("=== 1. Анализ крайних случаев ===")
    empty_search = search_equipment([], query="Agro")
    extreme_wind = recommend_equipment([], [], crop="пшеница", max_cost_per_ha=500, wind_ms=50.0)
    print(f"  Пустой каталог -> поиск: {empty_search}, подбор при ветре 50 м/с: {extreme_wind}")

    try:
        sort_equipment([], by="invalid_field")
    except ValueError as err:
        print(f"  Недопустимое поле сортировки -> перехвачено ValueError: {err}")

    print("\n=== 2. Проверка производительности (10 000 записей) ===")
    eq_big, sim_big = generate_synthetic_dataset(10000)

    t0 = time.perf_counter()
    found = search_equipment(eq_big, query="AgroUnit-99", crop="пшеница")
    t_search = (time.perf_counter() - t0) * 1000

    t0 = time.perf_counter()
    _ = sort_equipment(eq_big, by="cost_per_ha")
    t_sort = (time.perf_counter() - t0) * 1000

    t0 = time.perf_counter()
    matched = recommend_equipment(eq_big, sim_big, crop="пшеница", max_cost_per_ha=450, wind_ms=9.0)
    t_match = (time.perf_counter() - t0) * 1000

    print(f"  Поиск (10 000): {t_search:.2f} мс (найдено {len(found)})")
    print(f"  Сортировка (10 000): {t_sort:.2f} мс")
    print(f"  Подбор и ранжирование (10 000): {t_match:.2f} мс (подходит {len(matched)})")

    print("\n=== 3. Проверка безопасности (SQL-инъекция) ===")
    with tempfile.TemporaryDirectory() as tmp:
        db_path = Path(tmp) / "sec.sqlite3"
        seed_database(db_path)
        payload = "' OR '1'='1"
        res = search_equipment_by_name(payload, db_path)
        status = "ЗАЩИЩЕНО (0 строк)" if len(res) == 0 else "УЯЗВИМО"
        print(f"  Запрос с инъекцией [{payload}] -> {status}")


if __name__ == "__main__":
    run_resilience_analysis()