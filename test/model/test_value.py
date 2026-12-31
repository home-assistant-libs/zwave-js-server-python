"""Test value model."""

from copy import deepcopy
from typing import Any

import pytest

from zwave_js_server.const import (
    ConfigurationValueType,
    SetValueStatus,
    SupervisionStatus,
)
from zwave_js_server.event import Event
from zwave_js_server.model.duration import Duration
from zwave_js_server.model.node import Node
from zwave_js_server.model.value import (
    AllowedRangeValue,
    AllowedSingleValue,
    ConfigurationValue,
    ConfigurationValueFormat,
    MetaDataType,
    SetValueResult,
    SupervisionResult,
    Value,
    ValueDataType,
    ValueMetadata,
    get_value_id_str,
)


def test_value_size(lock_schlage_be469):
    """Test the value size property for a value."""
    node = lock_schlage_be469
    zwave_value = node.values["20-112-0-3"]
    assert zwave_value.metadata.value_size == 1


def test_buffer_dict(client, idl_101_lock_state):
    """Test that we handle buffer dictionary correctly."""
    node_data = deepcopy(idl_101_lock_state)
    node = Node(client, node_data)

    value_id = get_value_id_str(node, 99, "userCode", 0, 3)

    assert value_id == "26-99-0-userCode-3"

    zwave_value = node.values[value_id]

    assert zwave_value.metadata.type == "buffer"
    assert zwave_value.value == "¤\x0eªV"


def test_unparseable_value(client, unparseable_json_string_value_state):
    """Test that we handle string value with unparseable format."""
    node = Node(client, unparseable_json_string_value_state)

    value_id = get_value_id_str(node, 99, "userCode", 0, 4)

    assert value_id == "20-99-0-userCode-4"
    assert value_id not in node.values


def test_allow_manual_entry(client, inovelli_switch_state):
    """Test that allow_manaual_entry works correctly."""
    node = Node(client, inovelli_switch_state)

    config_values = node.get_configuration_values()
    value_id = get_value_id_str(node, 112, 8, 0, 255)

    zwave_value = config_values[value_id]

    assert zwave_value.configuration_value_type == ConfigurationValueType.MANUAL_ENTRY

    value_id = get_value_id_str(node, 112, 8, 0, 65280)
    zwave_value = config_values[value_id]

    assert zwave_value.configuration_value_type == ConfigurationValueType.ENUMERATED


def test_stateful(lock_schlage_be469):
    """Test the stateful property for a value."""
    node = lock_schlage_be469
    zwave_value = node.values["20-112-0-3"]
    assert not zwave_value.metadata.secret


def test_secret(lock_schlage_be469):
    """Test the secret property for a value."""
    node = lock_schlage_be469
    zwave_value = node.values["20-112-0-3"]
    assert zwave_value.metadata.stateful


def test_metadata_purpose():
    """`purpose` is None by default and exposes the raw string when set."""
    assert ValueMetadata(MetaDataType(type="number")).purpose is None
    metadata = ValueMetadata(MetaDataType(type="number", purpose="dimmer ramp rate"))
    assert metadata.purpose == "dimmer ramp rate"


def test_metadata_allowed_parsing():
    """`allowed` returns None by default and parses both shapes via isinstance."""
    assert ValueMetadata(MetaDataType(type="number")).allowed is None

    metadata = ValueMetadata(
        MetaDataType(
            type="number",
            allowed=[
                {"value": 0},
                {"from": 10, "to": 20, "step": 2},
                {"from": -5, "to": 5},
            ],
        )
    )
    allowed = metadata.allowed
    assert allowed is not None
    assert allowed == [
        AllowedSingleValue(value=0),
        AllowedRangeValue(from_=10, to=20, step=2),
        AllowedRangeValue(from_=-5, to=5, step=None),
    ]
    # Discrimination via isinstance is the public API.
    assert isinstance(allowed[0], AllowedSingleValue)
    assert isinstance(allowed[1], AllowedRangeValue)


def test_metadata_allowed_cache_invalidation():
    """`allowed` is cached and only re-parsed when `update()` touches the key."""
    metadata = ValueMetadata(MetaDataType(type="number", allowed=[{"value": 1}]))
    first = metadata.allowed
    assert metadata.allowed is first  # cache hit

    # Updating an unrelated field keeps the cached list.
    metadata.update(MetaDataType(label="renamed"))
    assert metadata.allowed is first

    # Updating the `allowed` key invalidates the cache.
    metadata.update(MetaDataType(allowed=[{"from": 0, "to": 5}]))
    assert metadata.allowed is not first
    assert metadata.allowed == [AllowedRangeValue(from_=0, to=5, step=None)]

    # Replacing the data invalidates the cache.
    metadata.replace(MetaDataType(type="number"))
    assert metadata.allowed is None


def test_configuration_value_type(inovelli_switch: Node) -> None:
    """Test configuration value types."""
    value = ConfigurationValue(
        inovelli_switch,
        data=ValueDataType(
            commandClass=112,
            property=8,
            propertyName="8",
            endpoint=0,
            metadata=MetaDataType(
                type="boolean",
                max=2,
                min=0,
                allowManualEntry=True,
                states={True: "On", False: "Off"},
            ),
        ),
    )
    assert value.configuration_value_type == ConfigurationValueType.MANUAL_ENTRY

    value = ConfigurationValue(
        inovelli_switch,
        data=ValueDataType(
            commandClass=112,
            property=8,
            propertyName="8",
            endpoint=0,
            metadata=MetaDataType(
                type="boolean",
                max=1,
                min=0,
                allowManualEntry=False,
                states={True: "On", False: "Off"},
            ),
        ),
    )
    assert value.configuration_value_type == ConfigurationValueType.ENUMERATED

    value = ConfigurationValue(
        inovelli_switch,
        data=ValueDataType(
            commandClass=112,
            property=8,
            propertyName="8",
            endpoint=0,
            metadata=MetaDataType(
                type="boolean",
                max=1,
                min=0,
                allowManualEntry=False,
            ),
        ),
    )
    assert value.configuration_value_type == ConfigurationValueType.BOOLEAN

    value = ConfigurationValue(
        inovelli_switch,
        data=ValueDataType(
            commandClass=112,
            property=8,
            propertyName="8",
            endpoint=0,
            metadata=MetaDataType(
                type="number",
                max=2,
                min=0,
                allowManualEntry=True,
                states={0: "On", 1: "Off"},
            ),
        ),
    )
    assert value.configuration_value_type == ConfigurationValueType.MANUAL_ENTRY

    value = ConfigurationValue(
        inovelli_switch,
        data=ValueDataType(
            commandClass=112,
            property=8,
            propertyName="8",
            endpoint=0,
            metadata=MetaDataType(
                type="number",
                max=1,
                min=0,
                allowManualEntry=False,
                states={"1": "On", "0": "Off"},
            ),
        ),
    )
    assert value.configuration_value_type == ConfigurationValueType.ENUMERATED

    value = ConfigurationValue(
        inovelli_switch,
        data=ValueDataType(
            commandClass=112,
            property=8,
            propertyName="8",
            endpoint=0,
            metadata=MetaDataType(
                type="number",
                max=2,
                min=0,
                allowManualEntry=False,
            ),
        ),
    )
    assert value.configuration_value_type == ConfigurationValueType.RANGE

    value = ConfigurationValue(
        inovelli_switch,
        data=ValueDataType(
            commandClass=112,
            property=8,
            propertyName="8",
            endpoint=0,
            metadata=MetaDataType(
                type="number",
                allowManualEntry=False,
            ),
        ),
    )
    assert value.configuration_value_type == ConfigurationValueType.UNDEFINED


def test_set_value_result_str():
    """Test SetValueResult str."""
    result = SetValueResult({"status": 255})
    assert result.status == SetValueStatus.SUCCESS
    assert str(result) == "Success"

    result = SetValueResult({"status": 1, "remainingDuration": {"unit": "default"}})
    assert result.status == SetValueStatus.WORKING
    assert str(result) == "Working (default duration)"

    result = SetValueResult(
        {"status": 1, "remainingDuration": {"unit": "seconds", "value": 1}}
    )
    assert result.status == SetValueStatus.WORKING
    assert str(result) == "Working (1 seconds)"

    result = SetValueResult({"status": 3, "message": "test"})
    assert result.status == SetValueStatus.ENDPOINT_NOT_FOUND
    assert str(result) == "Endpoint Not Found: test"

    result = SetValueResult({"status": 1, "remainingDuration": "unknown"})
    assert result.status == SetValueStatus.WORKING
    assert str(result) == "Working (unknown duration)"


@pytest.mark.parametrize("status", list(SupervisionStatus), ids=lambda s: s.name)
@pytest.mark.parametrize(
    ("duration_data", "expected_duration"),
    [
        ({}, None),
        ({"remainingDuration": "unknown"}, Duration("unknown")),
        (
            {"remainingDuration": {"unit": "seconds", "value": 5}},
            Duration({"unit": "seconds", "value": 5}),
        ),
    ],
    ids=["no_duration", "unknown_duration", "seconds_duration"],
)
def test_supervision_result(
    status: SupervisionStatus,
    duration_data: dict[str, Any],
    expected_duration: Duration | None,
) -> None:
    """Test that a supervision result keeps any status and duration from the driver."""
    result = SupervisionResult({"status": status, **duration_data})
    assert result.status is status
    assert result.remaining_duration == expected_duration


def test_configuration_value_metadata(inovelli_switch: Node) -> None:
    """Test configuration value specific metadata."""
    value = ConfigurationValue(
        inovelli_switch,
        data=ValueDataType(
            commandClass=112,
            property=8,
            propertyName="8",
            endpoint=0,
            metadata=MetaDataType(
                type="boolean",
                max=2,
                min=0,
                allowManualEntry=True,
                states={True: "On", False: "Off"},
            ),
        ),
    )
    metadata = value.metadata
    assert metadata.default is None
    assert metadata.is_advanced is None
    assert metadata.is_from_config is None
    assert metadata.requires_re_inclusion is None
    assert metadata.no_bulk_support is None
    assert metadata.value_size is None
    assert metadata.format is None

    value = ConfigurationValue(
        inovelli_switch,
        data=ValueDataType(
            commandClass=112,
            property=8,
            propertyName="8",
            endpoint=0,
            metadata=MetaDataType(
                type="boolean",
                max=2,
                min=0,
                allowManualEntry=True,
                states={True: "On", False: "Off"},
                default=2,
                isAdvanced=True,
                isFromConfig=True,
                requiresReInclusion=True,
                noBulkSupport=True,
                valueSize=1,
                format=0,
            ),
        ),
    )
    metadata = value.metadata
    assert metadata.default == 2
    assert metadata.is_advanced
    assert metadata.is_from_config
    assert metadata.requires_re_inclusion
    assert metadata.no_bulk_support
    assert metadata.value_size == 1
    assert metadata.format == ConfigurationValueFormat.SIGNED_INTEGER


@pytest.mark.parametrize(
    ("value_data", "value_id"),
    [
        pytest.param(
            ValueDataType(commandClass=32, property="foo"),
            "52-32-0-foo",
            id="no_endpoint",
        ),
        pytest.param(
            ValueDataType(commandClass=32, property="foo", endpoint=2),
            "52-32-2-foo",
            id="endpoint",
        ),
        pytest.param(
            ValueDataType(commandClass=112, property=8, propertyKey=0),
            "52-112-0-8-0",
            id="property_key_zero",
        ),
        pytest.param(
            ValueDataType(commandClass=91, property="scene", propertyKey="005"),
            "52-91-0-scene-005",
            id="string_property_key",
        ),
    ],
)
def test_value_id(
    multisensor_6: Node, value_data: ValueDataType, value_id: str
) -> None:
    """Test the value ID of a value."""
    value = Value(multisensor_6, data=value_data)

    assert value.value_id == value_id
    assert repr(value) == f"Value(value_id={value_id!r})"


def test_value_id_computed_once(multisensor_6: Node) -> None:
    """Test that the value ID is computed once."""
    value = multisensor_6.values["52-32-0-currentValue"]

    value_id = value.value_id

    assert value_id == "52-32-0-currentValue"
    assert value.value_id is value_id


@pytest.mark.parametrize(
    "event_type", ["value added", "value updated", "metadata updated"]
)
def test_value_id_after_value_event(multisensor_6: Node, event_type: str) -> None:
    """Test that a value event keeps the value ID."""
    value = multisensor_6.values["52-112-0-2"]
    event = Event(
        type=event_type,
        data={
            "source": "node",
            "event": event_type,
            "nodeId": 52,
            "args": {
                "commandClassName": "Configuration",
                "commandClass": 112,
                "property": 2,
                "propertyName": "Wake up 10 minutes on Power On",
                "newValue": 1,
                "prevValue": 0,
            },
        },
    )
    multisensor_6.receive_event(event)

    assert event.data["value"] is value
    assert value.value_id == "52-112-0-2"
    assert [val.value_id for val in multisensor_6.values.values()] == list(
        multisensor_6.values
    )


def test_value_id_after_node_update(
    multisensor_6: Node, multisensor_6_state: dict[str, Any]
) -> None:
    """Test that a node update keeps the value objects and their value IDs."""
    value = multisensor_6.values["52-32-0-currentValue"]

    multisensor_6.update(data=deepcopy(multisensor_6_state))

    assert multisensor_6.values["52-32-0-currentValue"] is value
    assert value.value_id == "52-32-0-currentValue"
    assert [val.value_id for val in multisensor_6.values.values()] == list(
        multisensor_6.values
    )


def test_value_id_after_node_id_change(
    multisensor_6: Node, multisensor_6_state: dict[str, Any]
) -> None:
    """Test that a changed node ID gives new values with new value IDs."""
    value = multisensor_6.values["52-32-0-currentValue"]

    multisensor_6.update(data={**deepcopy(multisensor_6_state), "nodeId": 53})

    assert value.value_id == "52-32-0-currentValue"
    assert "52-32-0-currentValue" not in multisensor_6.values
    assert multisensor_6.values["53-32-0-currentValue"] is not value
    assert [val.value_id for val in multisensor_6.values.values()] == list(
        multisensor_6.values
    )


def test_value_id_fixed_at_creation(multisensor_6: Node) -> None:
    """Test that a direct value update does not change the value ID.

    No library path updates a value with data of another value ID: the node only
    updates a value that it found by this ID.
    """
    value = multisensor_6.values["52-32-0-currentValue"]

    value.update(
        data=ValueDataType(
            commandClass=32,
            commandClassName="Basic",
            property="currentValue",
            endpoint=1,
        )
    )

    assert value.endpoint == 1
    assert value.value_id == "52-32-0-currentValue"


def test_value_notification_value_id(wallmote_central_scene: Node) -> None:
    """Test the value ID of a value notification for a known value."""
    event = Event(
        type="value notification",
        data={
            "source": "node",
            "event": "value notification",
            "nodeId": 35,
            "args": {
                "commandClass": 91,
                "commandClassName": "Central Scene",
                "property": "scene",
                "propertyKey": "002",
                "propertyName": "scene",
                "propertyKeyName": "002",
                "ccVersion": 2,
                "value": 1,
            },
        },
    )

    wallmote_central_scene.receive_event(event)

    assert event.data["value_notification"].value_id == "35-91-0-scene-002"
    assert wallmote_central_scene.values["35-91-0-scene-002"].value_id == (
        "35-91-0-scene-002"
    )
