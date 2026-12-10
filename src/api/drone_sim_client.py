from datetime import datetime, timezone
import uuid
from src.drone_sim.adapter import load_sim_results


class DroneSimAPIClient:
    """Эмуляция REST API симулятора агродронов на платформе Unity 3D."""

    BASE_URL = "https://api.drone-sim-unity.local/v1"

    def fetch_simulations(self, equipment_id: str | None = None) -> dict:
        """GET /v1/simulations — получение истории прогонов симуляции."""
        items = load_sim_results()
        if equipment_id:
            items = [item for item in items if item["equipment_id"] == equipment_id]
        return {
            "endpoint": f"GET {self.BASE_URL}/simulations",
            "status": 200,
            "count": len(items),
            "data": items,
        }

    def dispatch_simulation_task(
        self,
        equipment_id: str,
        payload_kg: float,
        wind_ms: float,
        area_ha: float,
    ) -> dict:
        """POST /v1/simulations/run — отправка задания в симулятор и получение телеметрии."""
        if payload_kg <= 0 or area_ha <= 0 or wind_ms < 0:
            raise ValueError("Некорректные входные параметры для запуска симуляции.")

        flight_time_min = max(10, int(area_ha * 2.5 + payload_kg * 0.4))
        wind_limit_ms = round(max(5.0, 14.0 - payload_kg * 0.05), 1)
        coverage_ha_per_hour = round(max(1.0, area_ha / (flight_time_min / 60.0)), 1)
        battery_drain_pct = min(99, max(15, int(30 + area_ha * 2.2 + wind_ms * 3.0)))

        sim_record = {
            "id": f"sim-{uuid.uuid4().hex[:6]}",
            "equipment_id": equipment_id,
            "flight_time_min": flight_time_min,
            "wind_limit_ms": wind_limit_ms,
            "coverage_ha_per_hour": coverage_ha_per_hour,
            "battery_drain_pct": battery_drain_pct,
            "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "source": "drone_sim",
        }
        return {
            "endpoint": f"POST {self.BASE_URL}/simulations/run",
            "status": 201,
            "data": sim_record,
        }