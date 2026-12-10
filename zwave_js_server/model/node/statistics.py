"""Provide a model for the Z-Wave JS node's statistics."""

from __future__ import annotations

from contextlib import suppress
from dataclasses import dataclass, field
from datetime import datetime
from typing import TYPE_CHECKING, NotRequired, TypedDict

from zwave_js_server.exceptions import RssiErrorReceived

from ...const import RssiError
from ..statistics import RouteStatistics, RouteStatisticsDataType

if TYPE_CHECKING:
    from ...client import Client


class NodeStatisticsDataType(TypedDict):
    """Represent a node statistics data dict type."""

    # https://github.com/zwave-js/zwave-js/blob/b3c5c21c8624b6e233115301c1c4e520ce5d7a0e/packages/zwave-js/src/lib/node/NodeStatistics.ts#L46-L78
    commandsTX: int
    commandsRX: int
    commandsDroppedTX: int
    commandsDroppedRX: int
    timeoutResponse: int
    rtt: NotRequired[float]
    rssi: NotRequired[int]
    lwr: NotRequired[RouteStatisticsDataType]
    nlwr: NotRequired[RouteStatisticsDataType]
    lastSeen: NotRequired[str]


@dataclass(frozen=True)
class NodeStatistics:
    """Represent a node statistics update."""

    client: Client = field(repr=False)
    data: NodeStatisticsDataType = field(repr=False)
    commands_tx: int = field(init=False)
    commands_rx: int = field(init=False)
    commands_dropped_rx: int = field(init=False)
    commands_dropped_tx: int = field(init=False)
    timeout_response: int = field(init=False)
    rtt: float | None = field(init=False)
    lwr: RouteStatistics | None = field(init=False, default=None)
    nlwr: RouteStatistics | None = field(init=False, default=None)
    last_seen: datetime | None = field(init=False, default=None)

    def __post_init__(self) -> None:
        """Post initialize."""
        object.__setattr__(self, "commands_tx", self.data["commandsTX"])
        object.__setattr__(self, "commands_rx", self.data["commandsRX"])
        object.__setattr__(self, "commands_dropped_rx", self.data["commandsDroppedRX"])
        object.__setattr__(self, "commands_dropped_tx", self.data["commandsDroppedTX"])
        object.__setattr__(self, "timeout_response", self.data["timeoutResponse"])
        object.__setattr__(self, "rtt", self.data.get("rtt"))
        if last_seen := self.data.get("lastSeen"):
            object.__setattr__(self, "last_seen", datetime.fromisoformat(last_seen))
        if lwr := self.data.get("lwr"):
            with suppress(ValueError):
                object.__setattr__(self, "lwr", RouteStatistics(self.client, lwr))
        if nlwr := self.data.get("nlwr"):
            with suppress(ValueError):
                object.__setattr__(self, "nlwr", RouteStatistics(self.client, nlwr))

    @property
    def rssi(self) -> int | None:
        """
        Return average RSSI of frames received by this node.

        Consecutive non-error measurements are combined using an exponential moving
        average.
        """
        if not self.data or (rssi_ := self.data.get("rssi")) is None:
            return None
        if rssi_ in [item.value for item in RssiError]:
            raise RssiErrorReceived(RssiError(rssi_))
        return rssi_
