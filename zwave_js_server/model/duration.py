"""Provide a model for Z-Wave JS Duration."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal, TypedDict


class DurationDataType(TypedDict, total=False):
    """Represent a Duration data dict type."""

    # https://github.com/zwave-js/zwave-js/blob/b3c5c21c8624b6e233115301c1c4e520ce5d7a0e/packages/core/src/values/Duration.ts#L18-L204
    unit: Literal["seconds", "minutes"]  # required
    value: int | float


@dataclass(frozen=True)
class Duration:
    """Duration class."""

    data: DurationDataType | Literal["unknown", "default"] = field(repr=False)
    unit: Literal["seconds", "minutes", "unknown", "default"] = field(init=False)
    value: int | float | None = field(init=False)

    def __post_init__(self) -> None:
        """Post init."""
        if isinstance(self.data, str):
            object.__setattr__(self, "unit", self.data)
            object.__setattr__(self, "value", None)
            return
        object.__setattr__(self, "unit", self.data["unit"])
        object.__setattr__(self, "value", self.data.get("value"))

    def __repr__(self) -> str:
        """Return the representation."""
        if self.value:
            return f"{self.value} {self.unit}"
        return f"{self.unit} duration"
