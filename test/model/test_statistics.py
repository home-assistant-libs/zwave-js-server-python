"""Test the statistics models."""

import pytest

from zwave_js_server.model.node import Node
from zwave_js_server.model.statistics import RouteStatistics


async def test_route_statistics_unknown_repeater(
    multisensor_6: Node, ring_keypad: Node
) -> None:
    """Test route statistics skip repeaters that are not in the controller nodes."""
    route_statistics = RouteStatistics(
        client=multisensor_6.client,
        data={
            "protocolDataRate": 1,
            "repeaters": [multisensor_6.node_id, 273, ring_keypad.node_id],
            "repeaterRSSI": [-50, -60, -70],
        },
    )

    assert route_statistics.repeater_rssi == [-50, -70]
    assert route_statistics.repeaters == [multisensor_6, ring_keypad]
    assert route_statistics.as_dict() == {
        "protocol_data_rate": 1,
        "repeaters": [multisensor_6, ring_keypad],
        "rssi": None,
        "repeater_rssi": [-50, -70],
        "route_failed_between": None,
    }


@pytest.mark.parametrize(
    "route_failed_between", [[52, 273], [273, 52]], ids=["second", "first"]
)
async def test_route_statistics_route_failed_between_unknown_node(
    multisensor_6: Node, route_failed_between: list[int]
) -> None:
    """Test route failed between is None when a node is not in the controller nodes."""
    route_statistics = RouteStatistics(
        client=multisensor_6.client,
        data={
            "protocolDataRate": 1,
            "repeaters": [],
            "routeFailedBetween": route_failed_between,
        },
    )

    assert route_statistics.route_failed_between is None
    assert route_statistics.as_dict() == {
        "protocol_data_rate": 1,
        "repeaters": [],
        "rssi": None,
        "repeater_rssi": [],
        "route_failed_between": None,
    }
