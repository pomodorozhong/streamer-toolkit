from __future__ import annotations

from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class ProcessSpec:
    module_id: str
    module: str
    description: str
    kind: Literal["publisher", "subscriber"]
    exchange: str
    queue: str | None = None
    config_schema: type | None = None

    @property
    def name(self) -> str:
        return self.module_id
