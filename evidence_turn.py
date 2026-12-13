"""Store source comparisons without changing the shared conversation constructor."""
from dataclasses import dataclass

from conversation import Turn


@dataclass(frozen=True)
class EvidenceTurn(Turn):
    checks: tuple = ()
    route_version: str = ""
