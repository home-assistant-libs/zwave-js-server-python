"""Test command class utility functions."""

from typing import Any

import pytest

from zwave_js_server.const import CommandClass
from zwave_js_server.const.command_class.meter import (
    CC_SPECIFIC_METER_TYPE,
    CC_SPECIFIC_SCALE,
    ElectricScale,
    MeterType,
)
from zwave_js_server.exceptions import (
    FailedZWaveCommand,
    InvalidCommandClass,
    NotFoundError,
    SetValueFailed,
    UnknownValueData,
)
from zwave_js_server.model.node import Node
from zwave_js_server.model.value import (
    MetaDataType,
    Value,
    ValueDataType,
    get_value_id_str,
)
from zwave_js_server.util.command_class.meter import (
    MeterPropertyKey,
    async_reset_meters,
    get_meter_reset_values,
    get_meter_scale_type,
    get_meter_type,
    split_meter_property_key,
)

from ...common import MockCommandProtocol


async def test_get_meter_type(inovelli_switch: Node):
    """Test get_meter_type function."""
    node = inovelli_switch

    value_id = get_value_id_str(node, CommandClass.SWITCH_BINARY, "currentValue")
    with pytest.raises(InvalidCommandClass):
        get_meter_type(node.values.get(value_id))

    value_id = get_value_id_str(node, CommandClass.METER, "value", property_key=65537)
    assert get_meter_type(node.values.get(value_id)) == MeterType.ELECTRIC


async def test_get_invalid_meter_type(invalid_multilevel_sensor_type: Node):
    """Test receiving an invalid meter type."""
    node = invalid_multilevel_sensor_type

    # Create value with an invalid meterType ID
    metadata = MetaDataType(ccSpecific={CC_SPECIFIC_METER_TYPE: -1})
    value_data = ValueDataType(
        commandClass=CommandClass.METER,
        commandClassName="Meter",
        endpoint=0,
        property="value",
        propertyKey=9999999,
        metadata=metadata,
    )
    value = Value(node, value_data)
    with pytest.raises(UnknownValueData):
        get_meter_type(value)


async def test_get_meter_scale_type(inovelli_switch: Node):
    """Test get_meter_scale_type function."""
    node = inovelli_switch

    value_id = get_value_id_str(node, CommandClass.METER, "value", property_key=65537)
    assert (
        get_meter_scale_type(node.values.get(value_id)) == ElectricScale.KILOWATT_HOUR
    )


async def test_get_invalid_meter_scale_type(invalid_multilevel_sensor_type: Node):
    """Test receiving an invalid meter scale type."""
    node = invalid_multilevel_sensor_type

    # Create value with an invalid scale ID
    metadata = MetaDataType(
        ccSpecific={CC_SPECIFIC_METER_TYPE: 1, CC_SPECIFIC_SCALE: -1}
    )
    value_data = ValueDataType(
        commandClass=CommandClass.METER,
        commandClassName="Meter",
        endpoint=0,
        property="value",
        propertyKey=9999999,
        metadata=metadata,
    )
    value = Value(node, value_data)
    with pytest.raises(UnknownValueData):
        get_meter_scale_type(value)


def _set_value_command(
    *, node_id: int, endpoint: int, message_id: str, **value_id_extra: int
) -> dict[str, Any]:
    """Return the expected set_value command for a Meter CC reset value."""
    return {
        "command": "node.set_value",
        "nodeId": node_id,
        "valueId": {
            "commandClass": 50,
            "endpoint": endpoint,
            "property": "reset",
            **value_id_extra,
        },
        "value": True,
        "messageId": message_id,
    }


def _invoke_cc_api_command(
    *, node_id: int, endpoint: int, message_id: str, args: list[Any]
) -> dict[str, Any]:
    """Return the expected Meter CC API reset command."""
    return {
        "command": "endpoint.invoke_cc_api",
        "nodeId": node_id,
        "endpoint": endpoint,
        "commandClass": 50,
        "methodName": "reset",
        "args": args,
        "messageId": message_id,
    }


@pytest.mark.parametrize(
    ("property_key", "expected"),
    [
        (65537, MeterPropertyKey(meter_type=1, scale=0, rate_type=1)),
        (65793, MeterPropertyKey(meter_type=1, scale=1, rate_type=1)),
        (67585, MeterPropertyKey(meter_type=1, scale=8, rate_type=1)),
        (131073, MeterPropertyKey(meter_type=2, scale=0, rate_type=1)),
        (1, MeterPropertyKey(meter_type=0, scale=0, rate_type=1)),
    ],
)
def test_split_meter_property_key(
    property_key: int, expected: MeterPropertyKey
) -> None:
    """Test split_meter_property_key."""
    assert split_meter_property_key(property_key) == expected


@pytest.mark.parametrize(
    ("node_fixture", "endpoint", "meter_type", "expected_value_ids"),
    [
        (
            "meter_reset",
            1,
            None,
            ["39-50-1-reset-65537", "39-50-1-reset-65793", "39-50-1-reset-67585"],
        ),
        (
            "meter_reset",
            1,
            MeterType.ELECTRIC,
            ["39-50-1-reset-65537", "39-50-1-reset-65793", "39-50-1-reset-67585"],
        ),
        ("meter_reset", 1, MeterType.GAS, []),
        ("meter_reset", 0, None, []),
        ("meter_reset_single_only", 1, MeterType.GAS, ["39-50-1-reset-131073"]),
        ("shelly_wave_shutter", 1, None, []),
        ("inovelli_switch", 0, None, []),
    ],
)
def test_get_meter_reset_values(
    request: pytest.FixtureRequest,
    node_fixture: str,
    endpoint: int,
    meter_type: MeterType | None,
    expected_value_ids: list[str],
) -> None:
    """Test get_meter_reset_values."""
    node: Node = request.getfixturevalue(node_fixture)

    assert [
        value.value_id
        for value in get_meter_reset_values(
            endpoint=node.endpoints[endpoint], meter_type=meter_type
        )
    ] == expected_value_ids


@pytest.mark.parametrize(
    ("node_fixture", "endpoint", "meter_type", "expected_value_id_extras"),
    [
        pytest.param("meter_reset", 1, None, [{}], id="reset_all"),
        pytest.param("meter_reset", 9, None, [{}], id="reset_all_other_endpoint"),
        pytest.param(
            "meter_reset_single_only",
            1,
            None,
            [
                {"propertyKey": 65537},
                {"propertyKey": 65793},
                {"propertyKey": 67585},
                {"propertyKey": 131073},
            ],
            id="single_meters",
        ),
        pytest.param("shelly_wave_shutter", 1, None, [{}], id="old_keyed_format"),
        pytest.param(
            "meter_reset_single_only",
            1,
            MeterType.GAS,
            [{"propertyKey": 131073}],
            id="meter_type_gas",
        ),
        pytest.param(
            "meter_reset",
            1,
            MeterType.ELECTRIC,
            [{"propertyKey": 65537}, {"propertyKey": 65793}, {"propertyKey": 67585}],
            id="meter_type_electric_with_reset_all",
        ),
    ],
)
async def test_reset_meters_set_value(
    request: pytest.FixtureRequest,
    mock_command: MockCommandProtocol,
    uuid4: str,
    node_fixture: str,
    endpoint: int,
    meter_type: MeterType | None,
    expected_value_id_extras: list[dict[str, int]],
) -> None:
    """Test async_reset_meters writes the reset values."""
    node: Node = request.getfixturevalue(node_fixture)
    ack_commands = mock_command(
        {"command": "node.set_value", "nodeId": node.node_id},
        {"result": {"status": 255}},
    )

    await async_reset_meters(endpoint=node.endpoints[endpoint], meter_type=meter_type)

    assert ack_commands == [
        _set_value_command(
            node_id=node.node_id, endpoint=endpoint, message_id=uuid4, **extra
        )
        for extra in expected_value_id_extras
    ]


@pytest.mark.parametrize(
    ("endpoint", "meter_type", "target_value", "expected_args"),
    [
        pytest.param(0, None, None, [[]], id="no_reset_values"),
        pytest.param(
            1,
            None,
            5,
            [
                [{"type": 1, "scale": 0, "rateType": 1, "targetValue": 5}],
                [{"type": 1, "scale": 1, "rateType": 1, "targetValue": 5}],
                [{"type": 1, "scale": 8, "rateType": 1, "targetValue": 5}],
                [{"type": 2, "scale": 0, "rateType": 1, "targetValue": 5}],
            ],
            id="target_value",
        ),
        pytest.param(
            1,
            MeterType.ELECTRIC,
            0,
            [
                [{"type": 1, "scale": 0, "rateType": 1, "targetValue": 0}],
                [{"type": 1, "scale": 1, "rateType": 1, "targetValue": 0}],
                [{"type": 1, "scale": 8, "rateType": 1, "targetValue": 0}],
            ],
            id="meter_type_and_target_value",
        ),
    ],
)
async def test_reset_meters_cc_api(
    meter_reset_single_only: Node,
    mock_command: MockCommandProtocol,
    uuid4: str,
    endpoint: int,
    meter_type: MeterType | None,
    target_value: int | None,
    expected_args: list[list[Any]],
) -> None:
    """Test async_reset_meters calls the Meter CC API."""
    node = meter_reset_single_only
    ack_commands = mock_command(
        {"command": "endpoint.invoke_cc_api", "nodeId": node.node_id},
        {"response": None},
    )

    await async_reset_meters(
        endpoint=node.endpoints[endpoint],
        meter_type=meter_type,
        target_value=target_value,
    )

    assert ack_commands == [
        _invoke_cc_api_command(
            node_id=node.node_id, endpoint=endpoint, message_id=uuid4, args=args
        )
        for args in expected_args
    ]


@pytest.mark.parametrize(
    ("node_fixture", "endpoint", "meter_type", "target_value", "match"),
    [
        pytest.param(
            "inovelli_switch",
            0,
            MeterType.ELECTRIC,
            None,
            r"^No single meter reset value of meter type 1 found on endpoint ",
            id="meter_type_reset_all_only",
        ),
        pytest.param(
            "inovelli_switch",
            0,
            None,
            5,
            r"^No single meter reset value found on endpoint ",
            id="target_value_reset_all_only",
        ),
        pytest.param(
            "meter_reset",
            1,
            MeterType.GAS,
            None,
            r"^No single meter reset value of meter type 2 found on endpoint ",
            id="missing_meter_type",
        ),
        pytest.param(
            "shelly_wave_shutter",
            1,
            None,
            5,
            r"^No single meter reset value found on endpoint ",
            id="old_keyed_format",
        ),
    ],
)
async def test_reset_meters_not_found(
    request: pytest.FixtureRequest,
    mock_command: MockCommandProtocol,
    node_fixture: str,
    endpoint: int,
    meter_type: MeterType | None,
    target_value: int | None,
    match: str,
) -> None:
    """Test async_reset_meters raises before sending anything."""
    node: Node = request.getfixturevalue(node_fixture)
    ack_commands = mock_command({"nodeId": node.node_id}, {})

    with pytest.raises(NotFoundError, match=match):
        await async_reset_meters(
            endpoint=node.endpoints[endpoint],
            meter_type=meter_type,
            target_value=target_value,
        )

    assert ack_commands == []


async def test_reset_meters_set_value_failed(
    meter_reset_single_only: Node, mock_command: MockCommandProtocol, uuid4: str
) -> None:
    """Test async_reset_meters raises when writing a reset value fails."""
    node = meter_reset_single_only
    ack_commands = mock_command(
        {"command": "node.set_value", "nodeId": node.node_id},
        {"result": {"status": 2}},
    )

    with pytest.raises(SetValueFailed, match="^Fail$"):
        await async_reset_meters(endpoint=node.endpoints[1])

    assert ack_commands == [
        _set_value_command(
            node_id=node.node_id, endpoint=1, message_id=uuid4, propertyKey=65537
        )
    ]


@pytest.mark.parametrize(
    "response",
    [
        pytest.param({"status": 255}, id="success"),
        pytest.param(
            {"status": 1, "remainingDuration": {"unit": "seconds", "value": 5}},
            id="working",
        ),
    ],
)
async def test_reset_meters_cc_api_supervised(
    meter_reset_single_only: Node,
    mock_command: MockCommandProtocol,
    uuid4: str,
    response: dict[str, Any],
) -> None:
    """Test async_reset_meters accepts a supervised reset that isn't rejected."""
    node = meter_reset_single_only
    ack_commands = mock_command(
        {"command": "endpoint.invoke_cc_api", "nodeId": node.node_id},
        {"response": response},
    )

    await async_reset_meters(endpoint=node.endpoints[0])

    assert ack_commands == [
        _invoke_cc_api_command(
            node_id=node.node_id, endpoint=0, message_id=uuid4, args=[]
        )
    ]


@pytest.mark.parametrize(
    ("endpoint", "target_value", "expected_args"),
    [
        pytest.param(0, None, [], id="no_reset_values"),
        pytest.param(
            1,
            5,
            [{"type": 1, "scale": 0, "rateType": 1, "targetValue": 5}],
            id="target_value",
        ),
    ],
)
async def test_reset_meters_cc_api_rejected(
    meter_reset_single_only: Node,
    mock_command: MockCommandProtocol,
    uuid4: str,
    endpoint: int,
    target_value: int | None,
    expected_args: list[dict[str, int]],
) -> None:
    """Test async_reset_meters raises when the device rejects a supervised reset."""
    node = meter_reset_single_only
    ack_commands = mock_command(
        {"command": "endpoint.invoke_cc_api", "nodeId": node.node_id},
        {"response": {"status": 2}},
    )

    with pytest.raises(SetValueFailed, match="^The device rejected the meter reset"):
        await async_reset_meters(
            endpoint=node.endpoints[endpoint], target_value=target_value
        )

    assert ack_commands == [
        _invoke_cc_api_command(
            node_id=node.node_id,
            endpoint=endpoint,
            message_id=uuid4,
            args=expected_args,
        )
    ]


@pytest.mark.parametrize(
    ("command", "endpoint", "expected_command"),
    [
        pytest.param(
            "node.set_value",
            1,
            {
                "command": "node.set_value",
                "nodeId": 39,
                "valueId": {"commandClass": 50, "endpoint": 1, "property": "reset"},
                "value": True,
            },
            id="set_value",
        ),
        pytest.param(
            "endpoint.invoke_cc_api",
            0,
            {
                "command": "endpoint.invoke_cc_api",
                "nodeId": 39,
                "endpoint": 0,
                "commandClass": 50,
                "methodName": "reset",
                "args": [],
            },
            id="invoke_cc_api",
        ),
    ],
)
async def test_reset_meters_failed_command(
    meter_reset: Node,
    mock_command: MockCommandProtocol,
    uuid4: str,
    command: str,
    endpoint: int,
    expected_command: dict[str, Any],
) -> None:
    """Test async_reset_meters raises when a command fails."""
    ack_commands = mock_command(
        {"command": command, "nodeId": meter_reset.node_id},
        {
            "errorCode": "zwave_error",
            "zwaveErrorCode": 3,
            "zwaveErrorMessage": "Node 39 is dead",
        },
        success=False,
    )

    with pytest.raises(FailedZWaveCommand, match="Node 39 is dead"):
        await async_reset_meters(endpoint=meter_reset.endpoints[endpoint])

    assert ack_commands == [{**expected_command, "messageId": uuid4}]


async def test_reset_meters_without_meter_cc(lock_schlage_be469: Node) -> None:
    """Test async_reset_meters on an endpoint without Meter CC."""
    with pytest.raises(NotFoundError, match="^Command class"):
        await async_reset_meters(endpoint=lock_schlage_be469.endpoints[0])
