REQUIRED_EQUIPMENT_FIELDS = {"id", "name", "category", "payload_kg", "cost_per_ha", "tags"}
REQUIRED_SIM_FIELDS = {"id", "equipment_id", "flight_time_min", "wind_limit_ms", "coverage_ha_per_hour", "battery_drain_pct", "timestamp"}


def validate_equipment(items: list[dict]) -> list[dict]:
    for item in items:
        missing = REQUIRED_EQUIPMENT_FIELDS - item.keys()
        if missing:
            raise ValueError(f"Оборудование {item.get('id', 'unknown')}: отсутствуют поля {missing}")
    return items


def validate_sim_results(items: list[dict]) -> list[dict]:
    for item in items:
        missing = REQUIRED_SIM_FIELDS - item.keys()
        if missing:
            raise ValueError(f"Симуляция {item.get('id', 'unknown')}: отсутствуют поля {missing}")
    return items