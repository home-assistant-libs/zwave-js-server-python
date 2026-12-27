"""Test the driver model."""

import json
import logging
from typing import Any

import pytest

from zwave_js_server.client import Client
from zwave_js_server.const import CommandClass, LogLevel
from zwave_js_server.event import Event
from zwave_js_server.model import (
    log_config as log_config_pkg,
    log_message as log_message_pkg,
)
from zwave_js_server.model.driver import Driver
from zwave_js_server.model.driver.firmware import DriverFirmwareUpdateStatus
from zwave_js_server.model.firmware import FirmwareUpdateData, FirmwareUpdateInfo

from .. import load_fixture
from ..common import MockCommandProtocol
from .common import FIRMWARE_UPDATE_INFO


def test_from_state(client, log_config):
    """Test from_state method."""
    ws_msgs = load_fixture("basic_dump.txt").strip().split("\n")

    driver = Driver(client, json.loads(ws_msgs[0])["result"]["state"], log_config)
    assert driver == Driver(
        client, json.loads(ws_msgs[0])["result"]["state"], log_config
    )
    assert driver != driver.controller.home_id
    assert hash(driver) == hash(driver.controller.home_id)

    for msg in ws_msgs[1:]:
        msg = json.loads(msg)
        assert msg["type"] == "event"
        event = Event(type=msg["event"]["event"], data=msg["event"])
        driver.receive_event(event)

    assert len(driver.controller.nodes) == 8


async def test_update_log_config(driver, uuid4, mock_command):
    """Test update log config."""
    # Update log level
    ack_commands = mock_command(
        {"command": "driver.update_log_config", "config": {"level": "error"}},
        {"success": True},
    )

    assert (
        await driver.async_update_log_config(
            log_config_pkg.LogConfig(level=LogLevel.ERROR)
        )
        is None
    )

    assert len(ack_commands) == 1
    assert ack_commands[0] == {
        "command": "driver.update_log_config",
        "config": {"level": "error"},
        "messageId": uuid4,
    }

    # Update all parameters
    ack_commands = mock_command(
        {
            "command": "driver.update_log_config",
            "config": {
                "enabled": True,
                "level": "error",
                "logToFile": True,
                "filename": "/test.txt",
                "forceConsole": True,
            },
        },
        {"success": True},
    )
    assert (
        await driver.async_update_log_config(
            log_config_pkg.LogConfig(
                enabled=True,
                level=LogLevel.ERROR,
                log_to_file=True,
                filename="/test.txt",
                force_console=True,
            )
        )
        is None
    )

    assert len(ack_commands) == 2
    assert ack_commands[1] == {
        "command": "driver.update_log_config",
        "config": {
            "enabled": True,
            "level": "error",
            "logToFile": True,
            "filename": "/test.txt",
            "forceConsole": True,
        },
        "messageId": uuid4,
    }


async def test_get_log_config(driver, uuid4, mock_command):
    """Test set value."""
    ack_commands = mock_command(
        {"command": "driver.get_log_config"},
        {
            "success": True,
            "config": {
                "enabled": True,
                "level": "error",
                "logToFile": False,
                "filename": "/test.txt",
                "forceConsole": False,
            },
        },
    )
    log_config = await driver.async_get_log_config()

    assert len(ack_commands) == 1
    assert ack_commands[0] == {"command": "driver.get_log_config", "messageId": uuid4}

    assert log_config.enabled
    assert log_config.level == LogLevel.ERROR
    assert log_config.log_to_file is False
    assert log_config.filename == "/test.txt"
    assert log_config.force_console is False


async def test_listening_logs(client, driver, uuid4, mock_command):
    """Test listening to logs helpers."""
    # Test that start listening to logs command is sent
    ack_commands = mock_command(
        {"command": "start_listening_logs"},
        {"success": True},
    )
    await client.async_start_listening_logs()

    assert len(ack_commands) == 1
    assert ack_commands[0] == {
        "command": "start_listening_logs",
        "messageId": uuid4,
    }

    # Test that stop listening to logs command is sent
    ack_commands = mock_command(
        {"command": "stop_listening_logs"},
        {"success": True},
    )
    await client.async_stop_listening_logs()

    assert len(ack_commands) == 2
    assert ack_commands[1] == {
        "command": "stop_listening_logs",
        "messageId": uuid4,
    }

    # Test receiving a log message event
    event = Event(
        type="logging",
        data={
            "source": "driver",
            "event": "logging",
            "formattedMessage": [
                "2021-04-18T18:03:34.051Z CNTRLR   [Node 005] [~] \n",
                "test",
            ],
            "level": "debug",
            "primaryTags": "[Node 005] [~] [Notification]",
            "secondaryTags": "[Endpoint 0]",
            "message": "Home Security[Motion sensor status]\n: 8 => 0",
            "direction": "  ",
            "label": "CNTRLR",
            "timestamp": "2021-04-18T18:03:34.051Z",
            "multiline": True,
            "secondaryTagPadding": -1,
            "context": {
                "source": "controller",
                "type": "node",
                "nodeId": 5,
                "header": "Notification",
                "direction": "none",
                "change": "notification",
                "endpoint": 0,
            },
        },
    )
    driver.receive_event(event)
    assert "log_message" in event.data
    assert isinstance(event.data["log_message"], log_message_pkg.LogMessage)
    log_message = event.data["log_message"]
    assert log_message.message == ["Home Security[Motion sensor status]", ": 8 => 0"]
    assert log_message.formatted_message == [
        "2021-04-18T18:03:34.051Z CNTRLR   [Node 005] [~] ",
        "test",
    ]
    assert log_message.direction == "  "
    assert log_message.primary_tags == "[Node 005] [~] [Notification]"
    assert log_message.secondary_tags == "[Endpoint 0]"
    assert log_message.level == "debug"
    assert log_message.label == "CNTRLR"
    assert log_message.multiline
    assert log_message.secondary_tag_padding == -1
    assert log_message.timestamp == "2021-04-18T18:03:34.051Z"

    context = log_message.context
    assert context.change == "notification"
    assert context.direction == "none"
    assert context.endpoint == 0
    assert context.header == "Notification"
    assert context.node_id == 5
    assert context.source == "controller"
    assert context.type == "node"
    assert context.internal is None
    assert context.property_ is None
    assert context.property_key is None
    assert context.command_class is None


@pytest.mark.parametrize(
    "source",
    ["config", "serial", "controller", "driver", "protocol", "rcp", "zniffer"],
)
def test_logging_event_context_source(
    driver: Driver, source: log_message_pkg.LogContextSource
) -> None:
    """Test a logging event from each zwave-js logger."""
    event = Event(
        type="logging",
        data={
            "source": "driver",
            "event": "logging",
            "formattedMessage": "test",
            "level": "debug",
            "message": "test",
            "direction": "  ",
            # The logger that produced the message
            "context": {"source": source},
        },
    )
    driver.receive_event(event)
    assert event.data["log_message"].context.source == source


@pytest.mark.parametrize(
    ("command_class_id", "command_class"),
    [
        (131, CommandClass.USER_CREDENTIAL),
        # A command class this library doesn't know about yet
        (250, None),
    ],
)
def test_logging_event_value_command_class(
    driver: Driver, command_class_id: int, command_class: CommandClass | None
) -> None:
    """Test a value logging event, including one with an unknown command class."""
    event = Event(
        type="logging",
        data={
            "source": "driver",
            "event": "logging",
            "formattedMessage": "test",
            "level": "debug",
            "message": "test",
            "direction": "  ",
            "context": {
                "source": "controller",
                "type": "value",
                "nodeId": 5,
                "endpoint": 0,
                "commandClass": command_class_id,
                "property": "test",
            },
        },
    )
    driver.receive_event(event)
    context = event.data["log_message"].context
    assert context.command_class == command_class
    # The raw command class ID is still available for unknown command classes
    assert context.data["commandClass"] == command_class_id


async def test_statistics(driver, uuid4, mock_command):
    """Test statistics commands."""
    # Test that enable_statistics command is sent
    ack_commands = mock_command(
        {
            "command": "driver.enable_statistics",
            "applicationName": "test_name",
            "applicationVersion": "test_version",
        },
        {"success": True},
    )
    await driver.async_enable_statistics("test_name", "test_version")

    assert len(ack_commands) == 1
    assert ack_commands[0] == {
        "command": "driver.enable_statistics",
        "applicationName": "test_name",
        "applicationVersion": "test_version",
        "messageId": uuid4,
    }

    # Test that disable_statistics command is sent
    ack_commands = mock_command(
        {"command": "driver.disable_statistics"},
        {"success": True},
    )
    await driver.async_disable_statistics()

    assert len(ack_commands) == 2
    assert ack_commands[1] == {
        "command": "driver.disable_statistics",
        "messageId": uuid4,
    }

    # Test that is statistics_enabled command is sent
    ack_commands = mock_command(
        {"command": "driver.is_statistics_enabled"},
        {"success": True, "statisticsEnabled": True},
    )
    assert await driver.async_is_statistics_enabled()

    assert len(ack_commands) == 3
    assert ack_commands[2] == {
        "command": "driver.is_statistics_enabled",
        "messageId": uuid4,
    }


def test_logging_event_without_optional_fields(driver: Driver) -> None:
    """Test a logging event that only contains the fields that are always present."""
    # primaryTags, secondaryTags, secondaryTagPadding, multiline, timestamp and
    # label are optional, and so is every context key except source
    event = Event(
        type="logging",
        data={
            "source": "driver",
            "event": "logging",
            "formattedMessage": "2021-04-18T18:03:34.051Z DRIVER   test",
            "level": "info",
            "message": "test",
            "direction": "  ",
            "context": {"source": "driver"},
        },
    )
    driver.receive_event(event)
    log_message = event.data["log_message"]
    assert log_message.message == ["test"]
    assert log_message.level == "info"
    assert log_message.primary_tags is None
    assert log_message.secondary_tags is None
    assert log_message.secondary_tag_padding is None
    assert log_message.multiline is None
    assert log_message.timestamp is None
    assert log_message.label is None

    context = log_message.context
    assert context.source == "driver"
    assert context.type is None
    assert context.node_id is None
    assert context.header is None
    assert context.direction is None
    assert context.change is None
    assert context.internal is None
    assert context.endpoint is None
    assert context.command_class is None
    assert context.property_ is None
    assert context.property_key is None


async def test_log_config_updated(driver):
    """Test the log_config_updated event."""
    # Modify current log config in an update and assert that it changed
    assert driver.log_config.level != LogLevel.SILLY
    log_config = driver.log_config.to_dict()
    log_config["level"] = "silly"
    event = Event(
        "log config updated",
        data={"source": "driver", "event": "log config updated", "config": log_config},
    )
    driver.receive_event(event)
    assert driver.log_config.level == LogLevel.SILLY


async def test_check_for_config_updates(driver, uuid4, mock_command):
    """Test driver.check_for_config_updates command."""
    ack_commands = mock_command(
        {"command": "driver.check_for_config_updates"},
        {"updateAvailable": False, "installedVersion": "1.0.0"},
    )

    check_config_updates = await driver.async_check_for_config_updates()
    assert check_config_updates.installed_version == "1.0.0"
    assert check_config_updates.update_available is False
    assert check_config_updates.new_version is None

    assert len(ack_commands) == 1
    assert ack_commands[0] == {
        "command": "driver.check_for_config_updates",
        "messageId": uuid4,
    }


async def test_install_config_update(driver, uuid4, mock_command):
    """Test driver.install_config_update command."""
    ack_commands = mock_command(
        {"command": "driver.install_config_update"},
        {"success": False},
    )

    assert not await driver.async_install_config_update()

    assert len(ack_commands) == 1
    assert ack_commands[0] == {
        "command": "driver.install_config_update",
        "messageId": uuid4,
    }


async def test_set_preferred_scales(driver, uuid4, mock_command):
    """Test driver.set_preferred_scales command."""
    ack_commands = mock_command({"command": "driver.set_preferred_scales"}, {})

    assert not await driver.async_set_preferred_scales({1: 1})

    assert len(ack_commands) == 1
    assert ack_commands[0] == {
        "command": "driver.set_preferred_scales",
        "scales": {1: 1},
        "messageId": uuid4,
    }


async def test_hard_reset(driver, uuid4, mock_command):
    """Test driver hard reset command."""
    ack_commands = mock_command({"command": "driver.hard_reset"}, {})

    assert not await driver.async_hard_reset()

    assert len(ack_commands) == 1
    assert ack_commands[0] == {
        "command": "driver.hard_reset",
        "messageId": uuid4,
    }


async def test_try_soft_reset(driver, uuid4, mock_command):
    """Test driver try soft reset command."""
    ack_commands = mock_command({"command": "driver.try_soft_reset"}, {})

    assert not await driver.async_try_soft_reset()

    assert len(ack_commands) == 1
    assert ack_commands[0] == {
        "command": "driver.try_soft_reset",
        "messageId": uuid4,
    }


async def test_soft_reset(driver, uuid4, mock_command):
    """Test driver soft reset command."""
    ack_commands = mock_command({"command": "driver.soft_reset"}, {})

    assert not await driver.async_soft_reset()

    assert len(ack_commands) == 1
    assert ack_commands[0] == {
        "command": "driver.soft_reset",
        "messageId": uuid4,
    }


async def test_shutdown(driver, uuid4, mock_command):
    """Test driver shutdown command."""
    ack_commands = mock_command({"command": "driver.shutdown"}, {"success": True})

    assert await driver.async_shutdown()

    assert len(ack_commands) == 1
    assert ack_commands[0] == {
        "command": "driver.shutdown",
        "messageId": uuid4,
    }


async def test_soft_reset_and_restart(
    driver: Driver, uuid4: str, mock_command: MockCommandProtocol
) -> None:
    """Test soft reset and restart command."""
    ack_commands = mock_command({"command": "driver.soft_reset_and_restart"}, {})
    await driver.async_soft_reset_and_restart()
    assert len(ack_commands) == 1
    assert ack_commands[0] == {
        "command": "driver.soft_reset_and_restart",
        "messageId": uuid4,
    }


async def test_enter_bootloader(
    driver: Driver, uuid4: str, mock_command: MockCommandProtocol
) -> None:
    """Test enter bootloader command."""
    ack_commands = mock_command({"command": "driver.enter_bootloader"}, {})
    await driver.async_enter_bootloader()
    assert len(ack_commands) == 1
    assert ack_commands[0] == {
        "command": "driver.enter_bootloader",
        "messageId": uuid4,
    }


async def test_leave_bootloader(
    driver: Driver, uuid4: str, mock_command: MockCommandProtocol
) -> None:
    """Test leave bootloader command."""
    ack_commands = mock_command({"command": "driver.leave_bootloader"}, {})
    await driver.async_leave_bootloader()
    assert len(ack_commands) == 1
    assert ack_commands[0] == {
        "command": "driver.leave_bootloader",
        "messageId": uuid4,
    }


async def test_get_supported_cc_version(
    driver: Driver, uuid4: str, mock_command: MockCommandProtocol
) -> None:
    """Test get supported CC version command."""
    ack_commands = mock_command(
        {"command": "driver.get_supported_cc_version"}, {"version": 3}
    )
    result = await driver.async_get_supported_cc_version(
        CommandClass.SWITCH_BINARY, node_id=52
    )
    assert result == 3
    assert len(ack_commands) == 1
    assert ack_commands[0] == {
        "command": "driver.get_supported_cc_version",
        "messageId": uuid4,
        "cc": CommandClass.SWITCH_BINARY.value,
        "nodeId": 52,
        "endpointIndex": 0,
    }


async def test_get_safe_cc_version(
    driver: Driver, uuid4: str, mock_command: MockCommandProtocol
) -> None:
    """Test get safe CC version command."""
    ack_commands = mock_command(
        {"command": "driver.get_safe_cc_version"}, {"version": 2}
    )
    result = await driver.async_get_safe_cc_version(
        CommandClass.SWITCH_BINARY, node_id=52, endpoint_index=1
    )
    assert result == 2
    assert len(ack_commands) == 1
    assert ack_commands[0] == {
        "command": "driver.get_safe_cc_version",
        "messageId": uuid4,
        "cc": CommandClass.SWITCH_BINARY.value,
        "nodeId": 52,
        "endpointIndex": 1,
    }


async def test_get_safe_cc_version_none(
    driver: Driver, uuid4: str, mock_command: MockCommandProtocol
) -> None:
    """Test get safe CC version returns None when version is absent."""
    ack_commands = mock_command({"command": "driver.get_safe_cc_version"}, {})
    result = await driver.async_get_safe_cc_version(
        CommandClass.SWITCH_BINARY, node_id=52
    )
    assert result is None
    assert len(ack_commands) == 1
    assert ack_commands[0] == {
        "command": "driver.get_safe_cc_version",
        "messageId": uuid4,
        "cc": CommandClass.SWITCH_BINARY.value,
        "nodeId": 52,
        "endpointIndex": 0,
    }


async def test_update_user_agent(
    driver: Driver, uuid4: str, mock_command: MockCommandProtocol
) -> None:
    """Test update user agent command."""
    ack_commands = mock_command({"command": "driver.update_user_agent"}, {})
    await driver.async_update_user_agent({"my-app": "1.0.0"})
    assert len(ack_commands) == 1
    assert ack_commands[0] == {
        "command": "driver.update_user_agent",
        "messageId": uuid4,
        "components": {"my-app": "1.0.0"},
    }


async def test_enable_frequent_rssi_monitoring(
    driver: Driver, uuid4: str, mock_command: MockCommandProtocol
) -> None:
    """Test enable frequent RSSI monitoring command."""
    ack_commands = mock_command(
        {"command": "driver.enable_frequent_rssi_monitoring"}, {}
    )
    await driver.async_enable_frequent_rssi_monitoring(duration_ms=60000)
    assert len(ack_commands) == 1
    assert ack_commands[0] == {
        "command": "driver.enable_frequent_rssi_monitoring",
        "messageId": uuid4,
        "durationMs": 60000,
    }


async def test_disable_frequent_rssi_monitoring(
    driver: Driver, uuid4: str, mock_command: MockCommandProtocol
) -> None:
    """Test disable frequent RSSI monitoring command."""
    ack_commands = mock_command(
        {"command": "driver.disable_frequent_rssi_monitoring"}, {}
    )
    await driver.async_disable_frequent_rssi_monitoring()
    assert len(ack_commands) == 1
    assert ack_commands[0] == {
        "command": "driver.disable_frequent_rssi_monitoring",
        "messageId": uuid4,
    }


async def test_unknown_event(driver, caplog):
    """Test that an unknown event type logs a message but does not raise."""
    caplog.set_level(logging.INFO)
    event = Event("unknown_event", {"source": "driver", "event": "unknown_event"})
    driver.receive_event(event)
    assert len(caplog.records) == 1
    assert "Unhandled driver event: unknown_event" in caplog.records[0].message
    assert caplog.records[0].levelno == logging.INFO


@pytest.mark.allow_invalid_event_data
@pytest.mark.parametrize(
    ("extra_data", "log_message"),
    [
        pytest.param(
            # error must be a string
            {"error": 123},
            "does not match the expected schema",
            id="invalid_error",
        ),
        pytest.param(
            # error is a required key
            {},
            "missing required key 'error'",
            id="missing_error",
        ),
    ],
)
async def test_invalid_event_data_does_not_raise(
    driver: Driver,
    caplog: pytest.LogCaptureFixture,
    extra_data: dict[str, Any],
    log_message: str,
) -> None:
    """Test that event data failing validation is logged and still processed."""
    events: list[dict] = []
    driver.on("error", events.append)
    event = Event("error", {"source": "driver", "event": "error", **extra_data})
    driver.receive_event(event)
    assert len(events) == 1
    assert "Received error event data" in caplog.text
    assert log_message in caplog.text


async def test_all_nodes_ready_event(driver: Driver) -> None:
    """`all nodes ready` event marks the driver as having all nodes ready."""
    assert driver.all_nodes_ready is False
    event = Event("all nodes ready", {"source": "driver", "event": "all nodes ready"})
    driver.receive_event(event)
    assert driver.all_nodes_ready is True


async def test_driver_ready_event(driver: Driver) -> None:
    """`driver ready` event marks the driver as ready and fires listeners."""
    event_type = "driver ready"
    event_data = {"source": "driver", "event": event_type}
    event = Event(event_type, event_data)

    def callback(data: dict) -> None:
        assert data == event_data

    driver.on(event_type, callback)
    driver.data["ready"] = False
    assert driver.ready is False
    driver.receive_event(event)
    assert driver.ready is True


async def test_schema_47_driver_state_properties(
    client: Client, controller_state: dict[str, Any], log_config: dict[str, Any]
) -> None:
    """Schema 47+ driver state properties read from state["driver"]."""

    state = {
        **controller_state,
        "driver": {
            "ready": True,
            "allNodesReady": False,
            "configVersion": "2026.3.0",
        },
    }
    driver = Driver(client, state, log_config)
    assert driver.ready is True
    assert driver.all_nodes_ready is False
    assert driver.config_version == "2026.3.0"

    # Properties default to None when state["driver"] is absent.
    bare = Driver(
        client,
        {
            "controller": controller_state["controller"],
            "nodes": controller_state["nodes"],
        },
        log_config,
    )
    assert bare.ready is None
    assert bare.all_nodes_ready is None
    assert bare.config_version is None


async def test_schema_53_driver_serial_port(
    client: Client, controller_state: dict[str, Any], log_config: dict[str, Any]
) -> None:
    """Schema 53+ serial port read from state["driver"]."""

    state = {
        **controller_state,
        "driver": {"serialPort": "/dev/serial/by-id/usb-0658_0200-if00"},
    }
    driver = Driver(client, state, log_config)
    assert driver.serial_port == "/dev/serial/by-id/usb-0658_0200-if00"

    # Missing with a custom serial port implementation.
    bare = Driver(client, controller_state, log_config)
    assert bare.serial_port is None


async def test_driver_update_replaces_data(driver: Driver) -> None:
    """`Driver.update()` replaces the data dict, mirroring Controller.update()."""
    driver.update({"ready": True, "allNodesReady": True, "configVersion": "2026.4.0"})
    assert driver.ready is True
    assert driver.all_nodes_ready is True
    assert driver.config_version == "2026.4.0"


async def test_error_event(driver: Driver) -> None:
    """`error` event fires listeners and exposes the error string."""
    received: list[str] = []
    driver.on("error", lambda data: received.append(data["error"]))
    driver.receive_event(
        Event(
            "error",
            {"source": "driver", "event": "error", "error": "boom"},
        )
    )
    assert received == ["boom"]


async def test_bootloader_ready_event(driver: Driver) -> None:
    """`bootloader ready` event fires listeners (observable only, no state)."""
    fired = False

    def cb(_data: dict) -> None:
        nonlocal fired
        fired = True

    driver.on("bootloader ready", cb)
    driver.receive_event(
        Event("bootloader ready", {"source": "driver", "event": "bootloader ready"})
    )
    assert fired


def test_config_manager(driver):
    """Test the driver has the config manager property."""
    assert driver.config_manager is not None
    assert driver.config_manager._client is driver.client


async def test_firmware_events(driver):
    """Test firmware events."""
    assert driver.firmware_update_progress is None
    event = Event(
        type="firmware update progress",
        data={
            "source": "driver",
            "event": "firmware update progress",
            "progress": {
                "sentFragments": 1,
                "totalFragments": 10,
                "progress": 10.0,
            },
        },
    )

    driver.receive_event(event)
    progress = event.data["firmware_update_progress"]
    assert progress.sent_fragments == 1
    assert progress.total_fragments == 10
    assert progress.progress == 10.0
    assert driver.firmware_update_progress
    assert driver.firmware_update_progress.sent_fragments == 1
    assert driver.firmware_update_progress.total_fragments == 10
    assert driver.firmware_update_progress.progress == 10.0

    event = Event(
        type="firmware update finished",
        data={
            "source": "driver",
            "event": "firmware update finished",
            "result": {"status": 255, "success": True},
        },
    )

    driver.receive_event(event)
    result = event.data["firmware_update_finished"]
    assert result.status == DriverFirmwareUpdateStatus.OK
    assert result.success
    assert driver.firmware_update_progress is None


@pytest.mark.parametrize("progress", [True, False])
async def test_is_otw_firmware_update_in_progress(
    driver: Driver,
    uuid4: str,
    mock_command: MockCommandProtocol,
    progress: bool,
) -> None:
    """Test is_otw_firmware_update_in_progress command."""
    ack_commands = mock_command(
        {"command": "driver.is_otw_firmware_update_in_progress"},
        {"progress": progress},
    )
    assert await driver.async_is_otw_firmware_update_in_progress() is progress

    assert len(ack_commands) == 1
    assert ack_commands[0] == {
        "command": "driver.is_otw_firmware_update_in_progress",
        "messageId": uuid4,
    }


@pytest.mark.parametrize(
    ("firmware_update_param", "expected_params"),
    [
        (
            {
                "update_data": FirmwareUpdateData(
                    filename="test-file", file=b"test", file_format=None
                )
            },
            FirmwareUpdateData(
                filename="test-file", file=b"test", file_format=None
            ).to_dict(),
        ),
        (
            {"update_info": FirmwareUpdateInfo.from_dict(FIRMWARE_UPDATE_INFO)},
            {"updateInfo": FIRMWARE_UPDATE_INFO},
        ),
    ],
)
@pytest.mark.parametrize(("status", "success"), [(1, True), (0, False)])
async def test_firmware_update_otw(
    driver: Driver,
    uuid4: str,
    mock_command: MockCommandProtocol,
    status: int,
    success: bool,
    firmware_update_param: dict[str, Any],
    expected_params: dict[str, Any],
) -> None:
    """Test firmware_update_otw command."""
    ack_commands = mock_command(
        {"command": "driver.firmware_update_otw", **expected_params},
        {"result": {"status": status, "success": success}},
    )
    result = await driver.async_firmware_update_otw(**firmware_update_param)

    assert result.status == status
    assert result.success is success

    assert len(ack_commands) == 1
    assert ack_commands[0] == {
        "command": "driver.firmware_update_otw",
        "messageId": uuid4,
        **expected_params,
    }


@pytest.mark.parametrize(
    "firmware_update_param",
    [
        {},  # No parameters
        {
            "update_data": FirmwareUpdateData(
                filename="test-file", file=b"test", file_format=None
            ),
            "update_info": FirmwareUpdateInfo.from_dict(FIRMWARE_UPDATE_INFO),
        },  # Invalid parameters
    ],
)
async def test_firmware_update_otw_invalid_params(
    driver: Driver,
    firmware_update_param: dict[str, FirmwareUpdateData | FirmwareUpdateInfo],
) -> None:
    """Test firmware_update_otw command invalid parameters."""
    with pytest.raises(ValueError):
        # Should raise ValueError if no parameters are provided or both are provided
        await driver.async_firmware_update_otw(**firmware_update_param)
