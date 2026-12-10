from src.equipment_store.adapter import load_equipment
from src.drone_sim.adapter import load_sim_results
from src.integration.pipeline import assess_risk

ALLOWED_SORT_FIELDS = {"cost_per_ha", "payload_kg", "name"}


def search_equipment(
    items: list[dict],
    query: str = "",
    crop: str | None = None,
    category: str | None = None,
) -> list[dict]:
    """Поиск оборудования по названию/тегам с опциональной фильтрацией по культуре и категории."""
    q = query.strip().lower()
    crop_norm = crop.strip().lower() if crop else None
    cat_norm = category.strip().lower() if category else None

    result = []
    for item in items:
        if q:
            in_name = q in item["name"].lower()
            in_tags = any(q in tag.lower() for tag in item.get("tags", []))
            if not (in_name or in_tags):
                continue
        if crop_norm:
            crops = [c.lower() for c in item.get("supported_crops", [])]
            if crop_norm not in crops:
                continue
        if cat_norm and item["category"].lower() != cat_norm:
            continue
        result.append(item)
    return result


def sort_equipment(
    items: list[dict],
    by: str = "cost_per_ha",
    reverse: bool = False,
) -> list[dict]:
    """Сортировка оборудования по заданному критерию с проверкой допустимости поля."""
    if by not in ALLOWED_SORT_FIELDS:
        raise ValueError(f"Недопустимое поле сортировки: '{by}'. Доступны: {sorted(ALLOWED_SORT_FIELDS)}")
    return sorted(items, key=lambda x: x[by], reverse=reverse)


def recommend_equipment(
    equipment_list: list[dict],
    sim_results: list[dict],
    max_cost_per_ha: float,
    wind_ms: float,
    crop: str | None = None,
    exclude_high_risk: bool = True,
) -> list[dict]:
    """Многокритериальный подбор и ранжирование оборудования под условия поля."""
    if max_cost_per_ha <= 0:
        raise ValueError("Максимальный бюджет на гектар должен быть больше 0.")
    if wind_ms < 0:
        raise ValueError("Скорость ветра не может быть отрицательной.")

    latest_sim = {}
    for sim in sim_results:
        eq_id = sim["equipment_id"]
        if eq_id not in latest_sim or sim["timestamp"] > latest_sim[eq_id]["timestamp"]:
            latest_sim[eq_id] = sim

    candidates = search_equipment(equipment_list, crop=crop)
    ranked = []

    for eq in candidates:
        if eq["cost_per_ha"] > max_cost_per_ha:
            continue

        sim = latest_sim.get(eq["id"])
        if not sim or sim["wind_limit_ms"] < wind_ms:
            continue

        risk, _ = assess_risk(sim)
        if exclude_high_risk and risk == "высокий":
            continue

        # Интегральный балл (0..100): экономия бюджета + запас заряда АКБ + производительность
        cost_score = max(0.0, (1.0 - eq["cost_per_ha"] / max_cost_per_ha) * 40.0)
        battery_score = max(0.0, (100 - sim["battery_drain_pct"]) * 0.4)
        coverage_score = min(20.0, sim["coverage_ha_per_hour"] * 1.5)
        total_score = round(cost_score + battery_score + coverage_score, 2)

        ranked.append(
            {
                "equipment_id": eq["id"],
                "name": eq["name"],
                "category": eq["category"],
                "cost_per_ha": eq["cost_per_ha"],
                "wind_limit_ms": sim["wind_limit_ms"],
                "battery_drain_pct": sim["battery_drain_pct"],
                "risk": risk,
                "score": total_score,
            }
        )

    return sorted(ranked, key=lambda r: r["score"], reverse=True)


if __name__ == "__main__":
    eq_data = load_equipment()
    sim_data = load_sim_results()

    print("=== Поиск по культуре 'пшеница' ===")
    for item in search_equipment(eq_data, crop="пшеница"):
        print(f"  {item['name']} ({item['category']}, {item['cost_per_ha']} руб/га)")

    print("\n=== Сортировка по грузоподъёмности (по убыванию) ===")
    for item in sort_equipment(eq_data, by="payload_kg", reverse=True):
        print(f"  {item['name']}: {item['payload_kg']} кг")

    print("\n=== Подбор оборудования (бюджет <= 500 руб/га, ветер 8 м/с, без высокого риска) ===")
    best = recommend_equipment(eq_data, sim_data, max_cost_per_ha=500, wind_ms=8.0)
    for rec in best:
        print(f"  {rec['name']} | балл={rec['score']} | риск={rec['risk']} | цена={rec['cost_per_ha']} руб/га")