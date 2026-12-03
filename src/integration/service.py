from src.equipment_store.adapter import load_equipment
from src.drone_sim.adapter import load_sim_results


def evaluate_risk(sim: dict | None) -> tuple[str, str]:
    if not sim:
        return "неизвестно", "Нет данных симуляции. Проведите тестовый прогон в Unity."
    if sim["battery_drain_pct"] > 85 or sim["wind_limit_ms"] < 8.0:
        return "высокий", "Критический режим: высокий разряд АКБ или слабая ветроустойчивость. Скорректируйте маршрут."
    return "низкий", "Параметры в норме. Оборудование готово к работе на поле."


def build_passports(equipment_list: list[dict], sim_list: list[dict]) -> list[dict]:
    latest_sim = {}
    for sim in sorted(sim_list, key=lambda x: x["timestamp"]):
        latest_sim[sim["equipment_id"]] = sim

    passports = []
    for eq in equipment_list:
        sim = latest_sim.get(eq["id"])
        risk, recommendation = evaluate_risk(sim)
        passports.append({
            **eq,
            "last_simulation": sim,
            "risk": risk,
            "recommendation": recommendation,
        })
    return passports


def filter_by_tag(passports: list[dict], tag: str) -> list[dict]:
    return [p for p in passports if tag.lower() in [t.lower() for t in p["tags"]]]


def get_high_risk(passports: list[dict]) -> list[dict]:
    return [p for p in passports if p["risk"] == "высокий"]


if __name__ == "__main__":
    equipment = load_equipment()
    sims = load_sim_results()
    passports = build_passports(equipment, sims)

    print("=== Паспорта оборудования и результаты симуляции ===\n")
    for p in passports:
        print(f"{p['name']} ({p['id']}) — [{p['category']}]")
        print(f"  Риск: {p['risk']}")
        print(f"  Рекомендация: {p['recommendation']}\n")

    high_risk = get_high_risk(passports)
    print("=== Оборудование с высоким риском ===")
    print(f"Найдено: {len(high_risk)}")
    for p in high_risk:
        print(f"  - {p['name']}")