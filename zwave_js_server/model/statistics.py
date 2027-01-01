"""Common models for statistics."""

from __future__ import annotations

from dataclasses import dataclass, field
from functools import cached_property
from typing import TYPE_CHECKING, NotRequired, TypedDict

from zwave_js_server.exceptions import RepeaterRssiErrorReceived, RssiErrorReceived

from ..const import ProtocolDataRate, RssiError

if TYPE_CHECKING:
    from ..client import Client
    from .node import Node


class RouteStatisticsDataType(TypedDict):
    """Represent a route statistics data dict type."""

    repeaters: list[int]
    protocolDataRate: NotRequired[int]
    rssi: NotRequired[int]
    repeaterRSSI: NotRequired[list[int]]
    routeFailedBetween: NotRequired[list[int]]


class RouteStatisticsDict(TypedDict):
    """Represent a route statistics data dict type."""

    protocol_data_rate: int | None
    repeaters: list[Node]
    rssi: int | None
    repeater_rssi: list[int]
    route_failed_between: tuple[Node, Node] | None


@dataclass(frozen=True)
class RouteStatistics:
    """Represent route statistics."""

    client: Client = field(repr=False)
    data: RouteStatisticsDataType = field(repr=False)
    protocol_data_rate: ProtocolDataRate | None = field(init=False, default=None)

    def __post_init__(self) -> None:
        """Post initialize."""
        if (protocol_data_rate := self.data.get("protocolDataRate")) is not None:
            object.__setattr__(
                self, "protocol_data_rate", ProtocolDataRate(protocol_data_rate)
            )

    @cached_property
    def _known_repeaters(self) -> tuple[list[Node], list[int]]:
        """Return the known repeaters and their repeater RSSI values.

        The driver keeps the last known routes of a node when a repeater is
        removed, so a route can list a node that the controller doesn't have.
        Leave out these repeaters and their RSSI values, so both lists match.
        """
        assert self.client.driver
        nodes = self.client.driver.controller.nodes
        repeaters: list[Node] = []
        unknown_indexes: set[int] = set()
        for index, node_id in enumerate(self.data["repeaters"]):
            if (node := nodes.get(int(node_id))) is None:
                unknown_indexes.add(index)
            else:
                repeaters.append(node)
        repeater_rssi = [
            rssi
            for index, rssi in enumerate(self.data.get("repeaterRSSI", []))
            if index not in unknown_indexes
        ]
        return repeaters, repeater_rssi

    @property
    def repeaters(self) -> list[Node]:
        """Return the repeaters that are in the controller nodes."""
        return self._known_repeaters[0]

    @property
    def rssi(self) -> int | None:
        """Return RSSI."""
        if (rssi := self.data.get("rssi")) is None:
            return None
        if rssi in [item.value for item in RssiError]:
            raise RssiErrorReceived(RssiError(rssi))
        return rssi

    @property
    def repeater_rssi(self) -> list[int]:
        """Return the repeater RSSI values of the repeaters."""
        repeater_rssi = self._known_repeaters[1]
        rssi_errors = [item.value for item in RssiError]
        if any(rssi_ in rssi_errors for rssi_ in repeater_rssi):
            raise RepeaterRssiErrorReceived(repeater_rssi)

        return repeater_rssi

    @cached_property
    def route_failed_between(self) -> tuple[Node, Node] | None:
        """Return route failed between, or None if a node is not known."""
        if (node_ids := self.data.get("routeFailedBetween")) is None:
            return None
        assert self.client.driver
        assert len(node_ids) == 2
        nodes = self.client.driver.controller.nodes
        if (node_1 := nodes.get(int(node_ids[0]))) is None or (
            node_2 := nodes.get(int(node_ids[1]))
        ) is None:
            return None
        return (node_1, node_2)

    def as_dict(self) -> RouteStatisticsDict:
        """Return route statistics as dict."""
        return {
            "protocol_data_rate": (
                self.protocol_data_rate.value
                if self.protocol_data_rate is not None
                else None
            ),
            "repeaters": self.repeaters,
            "rssi": self.data.get("rssi"),
            "repeater_rssi": self._known_repeaters[1],
            "route_failed_between": (
                (
                    self.route_failed_between[0],
                    self.route_failed_between[1],
                )
                if self.route_failed_between
                else None
            ),
        }
