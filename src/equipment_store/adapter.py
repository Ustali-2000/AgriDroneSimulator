import json
from pathlib import Path
from src.common.models import validate_equipment


def load_equipment(filepath: str | Path = "mock-data/equipment.json") -> list[dict]:
    with open(filepath, "r", encoding="utf-8") as f:
        data = json.load(f)
    validate_equipment(data)
    for item in data:
        item["source"] = "equipment_store"
    return data