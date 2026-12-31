"""Test that the state fixtures match the data models of the server schema."""

from copy import deepcopy
import json
from pathlib import Path
from typing import Any, TypedDict

from pydantic import TypeAdapter, ValidationError
import pytest

from zwave_js_server.model.controller.data_model import ControllerDataType
from zwave_js_server.model.device_config import DeviceConfigDataType
from zwave_js_server.model.driver import DriverDataType
from zwave_js_server.model.node.data_model import NodeDataType

from . import load_fixture

FIXTURES = Path(__file__).parent / "fixtures"

# Keys that the server sends but the data models don't have yet.
_UNMODELED_NODE_KEYS = (
    # Node.nodeType
    "nodeType",
    # Value metadata of string and buffer values
    "values.*.metadata.minLength",
    "values.*.metadata.maxLength",
    # Value metadata with allowed steps
    "values.*.metadata.steps",
    # DeviceConfig.preferred
    "deviceConfig.preferred",
)
UNMODELED_KEYS = frozenset(
    (
        *_UNMODELED_NODE_KEYS,
        *(f"nodes.*.{key}" for key in _UNMODELED_NODE_KEYS),
        # Driver log config
        "driver.logConfig.maxFiles",
    )
)


class StateDataType(TypedDict):
    """Represent the full state that the server sends."""

    driver: DriverDataType
    controller: ControllerDataType
    nodes: list[NodeDataType]


NODE_ADAPTER: TypeAdapter[NodeDataType] = TypeAdapter(NodeDataType)
STATE_ADAPTER: TypeAdapter[StateDataType] = TypeAdapter(StateDataType)
DEVICE_CONFIG_ADAPTER: TypeAdapter[DeviceConfigDataType] = TypeAdapter(
    DeviceConfigDataType
)

NODE_FIXTURES = sorted(
    path.name
    for path in FIXTURES.glob("*_state.json")
    if path.name != "controller_state.json"
)


def _schema_errors(adapter: TypeAdapter[Any], data: Any) -> list[tuple[str, str]]:
    """Return the type and location of each schema error in the data.

    List indexes in the location are replaced by `*`. Unknown keys are errors,
    except the keys in UNMODELED_KEYS.
    """
    try:
        adapter.validate_python(data, extra="forbid")
    except ValidationError as err:
        errors = [
            (
                error["type"],
                ".".join(
                    "*" if isinstance(part, int) else part for part in error["loc"]
                ),
            )
            for error in err.errors()
        ]
        return [
            (error_type, location)
            for error_type, location in errors
            if error_type != "extra_forbidden" or location not in UNMODELED_KEYS
        ]
    return []


@pytest.mark.parametrize("fixture_name", NODE_FIXTURES)
def test_node_fixture(fixture_name: str) -> None:
    """Test that a node state fixture matches the node data model."""
    data = json.loads(load_fixture(fixture_name))

    assert _schema_errors(NODE_ADAPTER, data) == []


@pytest.mark.parametrize(
    "state",
    [
        pytest.param(
            json.loads(load_fixture("controller_state.json")),
            id="controller_state.json",
        ),
        pytest.param(
            json.loads(load_fixture("basic_dump.txt").split("\n")[0])["result"][
                "state"
            ],
            id="basic_dump.txt",
        ),
    ],
)
def test_state_fixture(state: dict[str, Any]) -> None:
    """Test that a full state fixture matches the state data models."""
    assert _schema_errors(STATE_ADAPTER, state) == []


def test_device_config_fixture(device_config: dict[str, Any]) -> None:
    """Test that the device config fixture matches the device config data model."""
    assert _schema_errors(DEVICE_CONFIG_ADAPTER, device_config) == []


@pytest.mark.parametrize(
    ("remove_keys", "add_items", "errors"),
    [
        ((), {}, []),
        (("protocol",), {}, [("missing", "protocol")]),
        ((), {"neighbors": []}, [("extra_forbidden", "neighbors")]),
        ((), {"nodeType": 0}, []),
        ((), {"isSecure": "unknown"}, [("bool_parsing", "isSecure")]),
    ],
)
def test_schema_errors(
    multisensor_6_state: NodeDataType,
    remove_keys: tuple[str, ...],
    add_items: dict[str, Any],
    errors: list[tuple[str, str]],
) -> None:
    """Test that the schema check finds missing, unknown and invalid keys."""
    state = {
        key: deepcopy(value)
        for key, value in multisensor_6_state.items()
        if key not in remove_keys
    } | add_items

    assert _schema_errors(NODE_ADAPTER, state) == errors
