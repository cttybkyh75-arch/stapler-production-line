"""Work order and part recipe configuration for the stapler MES."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from typing import Dict, List

COMPONENT_NAMES = ("base", "anvil", "magazine", "top_cover")

# Lower multipliers represent tighter process controls and fewer simulated rejects.
PART_CATALOG: Dict[str, Dict[str, float]] = {
    "base": {"Steel Base": 1.0, "Reinforced Base": 0.55, "Lightweight Base": 0.8},
    "anvil": {"Standard Anvil": 1.0, "Hardened Anvil": 0.45, "Precision Anvil": 0.25},
    "magazine": {"Standard Magazine": 1.0, "Long Magazine": 0.8, "Heavy-Duty Magazine": 0.5},
    "top_cover": {"Standard Top Cover": 1.0, "Ergonomic Top Cover": 0.7},
}

DEFAULT_PARTS = {
    "base": "Steel Base",
    "anvil": "Standard Anvil",
    "magazine": "Standard Magazine",
    "top_cover": "Standard Top Cover",
}

PRESETS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "wo_presets.json")
_BUILTIN_PRESETS = {
    "Office Stapler": dict(DEFAULT_PARTS),
    "Heavy-Duty Stapler": {
        "base": "Reinforced Base", "anvil": "Hardened Anvil",
        "magazine": "Heavy-Duty Magazine", "top_cover": "Standard Top Cover",
    },
    "Ergonomic Stapler": {
        "base": "Lightweight Base", "anvil": "Precision Anvil",
        "magazine": "Long Magazine", "top_cover": "Ergonomic Top Cover",
    },
}


@dataclass
class WorkOrder:
    order_number: int
    name: str
    quantity: int
    parts: Dict[str, str] = field(default_factory=lambda: dict(DEFAULT_PARTS))

    def part(self, component: str) -> str:
        return self.parts.get(component, DEFAULT_PARTS[component])

    def defect_multiplier(self, component: str) -> float:
        return PART_CATALOG[component].get(self.part(component), 1.0)

    def multipliers(self) -> Dict[str, float]:
        return {part: self.defect_multiplier(part) for part in COMPONENT_NAMES}

    def parts_summary(self) -> str:
        return "  |  ".join(f"{part.replace('_', ' ').title()}: {self.part(part)}" for part in COMPONENT_NAMES)


def load_presets() -> Dict[str, Dict[str, str]]:
    presets = dict(_BUILTIN_PRESETS)
    try:
        with open(PRESETS_FILE, "r", encoding="utf-8") as handle:
            data = json.load(handle)
        if isinstance(data, dict):
            presets.update(data)
    except (OSError, json.JSONDecodeError):
        pass
    return presets


def save_preset(name: str, parts: Dict[str, str]) -> None:
    presets = load_presets()
    presets[name] = {part: parts.get(part, DEFAULT_PARTS[part]) for part in COMPONENT_NAMES}
    with open(PRESETS_FILE, "w", encoding="utf-8") as handle:
        json.dump(presets, handle, indent=2)


def delete_preset(name: str) -> None:
    presets = load_presets()
    if name in presets:
        del presets[name]
        with open(PRESETS_FILE, "w", encoding="utf-8") as handle:
            json.dump(presets, handle, indent=2)


def default_work_orders() -> List[WorkOrder]:
    presets = load_presets()
    return [
        WorkOrder(i, name, 10, dict(presets.get(name, DEFAULT_PARTS)))
        for i, name in enumerate(("Office Stapler", "Heavy-Duty Stapler", "Ergonomic Stapler"), start=1)
    ]
