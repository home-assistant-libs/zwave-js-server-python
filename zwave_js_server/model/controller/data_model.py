"""Data model for a Z-Wave JS controller."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, NotRequired, TypedDict

from .statistics import ControllerStatisticsDataType


class ZWaveApiVersionDataType(TypedDict):
    """Represent a Z-Wave API version (schema 47+)."""

    kind: Literal["official", "legacy"]
    version: int


class UnknownZWaveChipTypeDataType(TypedDict):
    """Represent an unknown Z-Wave chip type descriptor (schema 47+)."""

    type: int
    version: int


@dataclass(frozen=True)
class ZWaveChipType:
    """Z-Wave chip type descriptor (schema 47+).

    For known chips, `name` is set (e.g. ``"ZW0700"``).
    For unknown chips, `type` and `version` are set instead.
    """

    name: str | None = None
    type: int | None = None
    version: int | None = None

    @classmethod
    def from_dict(cls, data: str | UnknownZWaveChipTypeDataType) -> ZWaveChipType:
        """Initialize from dict."""
        if isinstance(data, str):
            return cls(name=data)
        return cls(type=data["type"], version=data["version"])


@dataclass(frozen=True)
class NVMProgress:
    """Class to represent an NVM operation progress event.

    Used for backup, restore, and convert progress updates.
    """

    bytes_read_or_written: int
    total_bytes: int


@dataclass(frozen=True)
class BackgroundRSSI:
    """Background RSSI noise levels for all channels."""

    channel_0: int
    channel_1: int
    channel_2: int | None = None
    channel_3: int | None = None


class ControllerDataType(TypedDict):
    """Represent a controller data dict type."""

    # https://github.com/zwave-js/zwave-js-server/blob/92aaa8e84890fc93e822da23ece038383e4c42d3/src/lib/state.ts#L80-L159
    isRebuildingRoutes: bool
    statistics: ControllerStatisticsDataType
    inclusionState: int
    status: int
    sdkVersion: NotRequired[str]
    type: NotRequired[int]
    homeId: NotRequired[int]
    ownNodeId: NotRequired[int]
    isPrimary: NotRequired[bool]
    isSUC: NotRequired[bool]
    nodeType: NotRequired[int]
    isUsingHomeIdFromOtherNetwork: NotRequired[bool]
    isSISPresent: NotRequired[bool]
    wasRealPrimary: NotRequired[bool]
    firmwareVersion: NotRequired[str]
    manufacturerId: NotRequired[int]
    productType: NotRequired[int]
    productId: NotRequired[int]
    supportedFunctionTypes: NotRequired[list[int]]
    sucNodeId: NotRequired[int]
    supportsTimers: NotRequired[bool]
    rfRegion: NotRequired[int]
    rebuildRoutesProgress: NotRequired[dict[str, str]]
    supportsLongRange: NotRequired[bool]
    # Schema 47+ properties
    isSIS: NotRequired[bool]
    maxPayloadSize: NotRequired[int]
    maxPayloadSizeLR: NotRequired[int]
    zwaveApiVersion: NotRequired[ZWaveApiVersionDataType]
    zwaveChipType: NotRequired[str | UnknownZWaveChipTypeDataType]
