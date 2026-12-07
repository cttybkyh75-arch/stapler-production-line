"""
prod.py
=======
Stapler production line.  Supports two stapler variants that share the same
four components (base, anvil, magazine, top_cover) but differ in anvil quality:

  StaplerType.STANDARD  — regular anvil   (higher defect rate: 10 %)
  StaplerType.PREMIUM   — premium anvil   (lower  defect rate:  2 %)

Backward-compatible with hmi.py:
  • ProductionLine.COMPONENT_NAMES is still a class attribute
  • AssemblyStation.process(parts) still works (stapler_type defaults to STANDARD)
"""

from __future__ import annotations

import random
import time
from abc import ABC, abstractmethod
from collections import deque
from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Deque, Dict, List, Optional, Tuple


# ---------------------------------------------------------------------------
# 1. Domain model
# ---------------------------------------------------------------------------

class Quality(Enum):
    OK        = auto()
    DEFECTIVE = auto()


class StaplerType(Enum):
    STANDARD = "Standard"   # regular anvil
    PREMIUM  = "Premium"    # premium anvil


# Both variants use the same four components.
COMPONENT_NAMES: Tuple[str, ...] = ("base", "anvil", "magazine", "top_cover")

# The standard model has a higher simulated anvil defect rate.
ANVIL_DEFECT_RATE: Dict[StaplerType, float] = {
    StaplerType.STANDARD: 0.10,
    StaplerType.PREMIUM:  0.02,
}


@dataclass
class Component:
    name:      str
    serial:    int
    quality:   Quality = Quality.OK
    # Traceability — which part variant this is, which machine made it, and when.
    variant:   str     = ""
    machine:   str     = ""
    timestamp: float   = field(default_factory=time.time)


@dataclass
class Stapler:
    serial:       int
    stapler_type: StaplerType                = StaplerType.STANDARD
    components:   Dict[str, Component]   = field(default_factory=dict)
    quality:      Quality                = Quality.OK
    packaged:     bool                   = False
    # Traceability — which work order this stapler was built under, and when.
    order_number: int                    = 0
    order_name:   str                    = ""
    timestamp:    float                  = field(default_factory=time.time)

    def is_complete(self) -> bool:
        return all(self.components.get(n) for n in COMPONENT_NAMES)


# ---------------------------------------------------------------------------
# 2. Stations
# ---------------------------------------------------------------------------

class Station(ABC):
    def __init__(self, name: str, defect_rate: float = 0.0):
        self.name        = name
        self.defect_rate = defect_rate
        self.processed   = 0
        self.rejected    = 0

    @abstractmethod
    def process(self, item):
        ...

    def _maybe_defect(self) -> Quality:
        return Quality.DEFECTIVE if random.random() < self.defect_rate else Quality.OK

    def log(self, message: str) -> None:
        print(f"[{self.name:<20}] {message}")


class ComponentMaker(Station):
    def __init__(self, component_name: str, defect_rate: float = 0.05,
                 variant: str = "", machine_id: str = ""):
        super().__init__(name=f"Make {component_name}", defect_rate=defect_rate)
        self.component_name = component_name
        self.variant        = variant
        self.machine_id      = machine_id or f"MKR-{component_name.upper()}-1"
        self._counter = 0

    def process(self, _ignored=None) -> Component:
        self._counter += 1
        self.processed += 1
        part = Component(
            name=self.component_name,
            serial=self._counter,
            quality=self._maybe_defect(),
            variant=self.variant,
            machine=self.machine_id,
            timestamp=time.time(),
        )
        self.log(f"produced {part.name}#{part.serial} -> {part.quality.name}")
        return part


class QualityControl(Station):
    def process(self, item: Component) -> Optional[Component]:
        self.processed += 1
        if item.quality is Quality.DEFECTIVE:
            self.rejected += 1
            self.log(f"REJECT {item.name}#{item.serial}")
            return None
        self.log(f"pass   {item.name}#{item.serial}")
        return item


class AssemblyStation(Station):
    def __init__(self, defect_rate: float = 0.02):
        super().__init__(name="Assembly", defect_rate=defect_rate)
        self._counter = 0

    def process(self, parts: dict, stapler_type: StaplerType = StaplerType.STANDARD,
                order_number: int = 0, order_name: str = "") -> Stapler:
        self._counter += 1
        self.processed += 1
        stapler = Stapler(
            serial=self._counter,
            stapler_type=stapler_type,
            components=parts,
            quality=self._maybe_defect(),
            order_number=order_number,
            order_name=order_name or stapler_type.value,
            timestamp=time.time(),
        )
        self.log(f"assembled {stapler.stapler_type.value} Stapler#{stapler.serial} -> {stapler.quality.name}")
        return stapler


class FinalInspection(Station):
    def process(self, stapler: Stapler) -> Optional[Stapler]:
        self.processed += 1
        if not stapler.is_complete() or stapler.quality is Quality.DEFECTIVE:
            self.rejected += 1
            self.log(f"REJECT {stapler.stapler_type.value} Stapler#{stapler.serial}")
            return None
        self.log(f"pass   {stapler.stapler_type.value} Stapler#{stapler.serial}")
        return stapler


class Packaging(Station):
    def __init__(self):
        super().__init__(name="Packaging")

    def process(self, stapler: Stapler) -> Stapler:
        self.processed += 1
        stapler.packaged = True
        self.log(f"packaged {stapler.stapler_type.value} Stapler#{stapler.serial}")
        return stapler


# ---------------------------------------------------------------------------
# 3. Production line
# ---------------------------------------------------------------------------

class ProductionLine:
    """Orchestrates one variant's production stations."""

    # Class-level tuple kept for hmi.py backward compat.
    COMPONENT_NAMES = COMPONENT_NAMES

    def __init__(self, stapler_type: StaplerType = StaplerType.STANDARD,
                 order_number: int = 0, order_name: str = "",
                 part_variants: Optional[Dict[str, str]] = None,
                 defect_multipliers: Optional[Dict[str, float]] = None):
        self.stapler_type = stapler_type
        self.order_number = order_number
        self.order_name   = order_name or stapler_type.value

        part_variants      = part_variants or {}
        defect_multipliers = defect_multipliers or {}

        anvil_rate = ANVIL_DEFECT_RATE[stapler_type]
        self.makers: Dict[str, ComponentMaker] = {
            n: ComponentMaker(
                n,
                defect_rate=(anvil_rate if n == "anvil" else 0.05) * defect_multipliers.get(n, 1.0),
                variant=part_variants.get(n, ""),
                machine_id=f"MKR-{n.upper()}-{order_number or 1}",
            )
            for n in self.COMPONENT_NAMES
        }
        self.qcs: Dict[str, QualityControl] = {
            n: QualityControl(name=f"QC {n}") for n in self.COMPONENT_NAMES
        }
        self.bins: Dict[str, Deque[Component]] = {
            n: deque() for n in self.COMPONENT_NAMES
        }
        self.assembly  = AssemblyStation()
        self.final_qc  = FinalInspection(name="Final QC")
        self.packaging = Packaging()
        self.shipped:  List[Stapler] = []

    def _refill_bins(self) -> None:
        for name in self.COMPONENT_NAMES:
            while not self.bins[name]:
                raw = self.makers[name].process()
                inspected = self.qcs[name].process(raw)
                if inspected is not None:
                    self.bins[name].append(inspected)

    def _assemble_one(self) -> Optional[Stapler]:
        parts = {n: self.bins[n].popleft() for n in self.COMPONENT_NAMES}
        stapler   = self.assembly.process(parts, self.stapler_type, self.order_number, self.order_name)
        stapler   = self.final_qc.process(stapler)
        if stapler is None:
            return None
        return self.packaging.process(stapler)

    def run(self, target: int) -> None:
        print(f"\n=== {self.stapler_type.value} Stapler: target = {target} ===\n")
        while len(self.shipped) < target:
            self._refill_bins()
            stapler = self._assemble_one()
            if stapler is not None:
                self.shipped.append(stapler)
        self._report()

    def _report(self) -> None:
        print(f"\n=== {self.stapler_type.value} Stapler — Production Report ===")
        stations: List[Station] = [
            *self.makers.values(), *self.qcs.values(),
            self.assembly, self.final_qc, self.packaging,
        ]
        for s in stations:
            print(f"  {s.name:<20} processed={s.processed:<4} rejected={s.rejected}")
        print(f"\n  Shipped: {len(self.shipped)}")


# ---------------------------------------------------------------------------
# 4. Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    random.seed(42)
    ProductionLine(StaplerType.STANDARD).run(target=5)
    random.seed(42)
    ProductionLine(StaplerType.PREMIUM).run(target=5)
