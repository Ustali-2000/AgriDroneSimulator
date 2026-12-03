import json
from pathlib import Path
from src.common.models import validate_sim_results


def load_sim_results(filepath: str | Path = "mock-data/sim_results.json") -> list[dict]:
    with open(filepath, "r", encoding="utf-8") as f:
        data = json.load(f)
    validate_sim_results(data)
    for item in data:
        item["source"] = "drone_sim"
    return data