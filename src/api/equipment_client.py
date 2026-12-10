from datetime import datetime, timezone
import uuid
from src.equipment_store.adapter import load_equipment


class EquipmentAPIClient:
    """Эмуляция REST API системы выбора сельскохозяйственного оборудования."""

    BASE_URL = "https://api.agri-equipment.local/v1"

    def fetch_equipment(self, category: str | None = None) -> dict:
        """GET /v1/equipment — получение каталога оборудования."""
        items = load_equipment()
        if category:
            items = [item for item in items if item["category"].lower() == category.lower()]
        return {
            "endpoint": f"GET {self.BASE_URL}/equipment",
            "status": 200,
            "count": len(items),
            "data": items,
        }

    def get_equipment_by_id(self, equipment_id: str) -> dict:
        """GET /v1/equipment/{id} — получение карточки конкретной модели."""
        for item in load_equipment():
            if item["id"] == equipment_id:
                return item
        raise ValueError(f"Оборудование с id='{equipment_id}' не найдено в API каталога.")

    def submit_selection_order(self, equipment_id: str, field_area_ha: float, crop: str) -> dict:
        """POST /v1/orders — отправка подтверждённой заявки в систему выбора оборудования."""
        if field_area_ha <= 0:
            raise ValueError("Площадь поля должна быть больше 0 га.")

        eq = self.get_equipment_by_id(equipment_id)
        estimated_cost = round(eq["cost_per_ha"] * field_area_ha, 2)

        return {
            "endpoint": f"POST {self.BASE_URL}/orders",
            "status": 201,
            "order_id": f"ord-{uuid.uuid4().hex[:6]}",
            "equipment_id": eq["id"],
            "equipment_name": eq["name"],
            "crop": crop,
            "field_area_ha": field_area_ha,
            "estimated_cost": estimated_cost,
            "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        }