"""Test the client."""

import asyncio
from collections import deque
from collections.abc import Generator
from copy import deepcopy
from dataclasses import dataclass, field
from datetime import datetime
import logging
import threading
from typing import Any
from unittest.mock import AsyncMock, Mock, patch

from aiohttp.client_exceptions import ClientError, WSServerHandshakeError
from aiohttp.client_reqrep import ClientResponse, RequestInfo
from aiohttp.http_websocket import WSMessage, WSMsgType
import pytest

from test.common import MockCommandProtocol
from test.conftest import create_ws_message
from zwave_js_server.client import LOGGER, Client
from zwave_js_server.const import (
    MAX_SERVER_SCHEMA_VERSION,
    ControllerStatus,
    LogLevel,
    __version__,
)
from zwave_js_server.event import Event
from zwave_js_server.exceptions import (
    CannotConnect,
    ConnectionFailed,
    FailedCommand,
    FailedZWaveCommand,
    InvalidMessage,
    InvalidServerVersion,
    InvalidState,
    NotConnected,
)
from zwave_js_server.model.driver import Driver
from zwave_js_server.model.log_config import LogConfig


@dataclass
class DriverBuild:
    """Control the creation of the driver in the executor."""

    started: threading.Event = field(default_factory=threading.Event)
    release: threading.Event = field(default_factory=threading.Event)

    async def wait_started(self) -> None:
        """Wait until the creation of the driver has started."""
        await asyncio.get_running_loop().run_in_executor(None, self.started.wait)


@pytest.fixture(name="driver_build")
def driver_build_fixture() -> Generator[DriverBuild, None, None]:
    """Block the creation of the driver until it is released."""
    driver_build = DriverBuild()

    def create_driver(*args: Any) -> Driver:
        """Create the driver when it is released."""
        driver_build.started.set()
        driver_build.release.wait()
        return Driver(*args)

    with patch("zwave_js_server.client.Driver", side_effect=create_driver):
        yield driver_build
        # Don't leave a blocked executor thread after a failed test.
        driver_build.started.set()
        driver_build.release.set()


@pytest.fixture(name="ws_closed")
def ws_closed_fixture(ws_client: AsyncMock) -> asyncio.Event:
    """Return an event that is set when the websocket is closed."""
    ws_closed = asyncio.Event()

    async def close() -> None:
        """Close the websocket."""
        ws_client.closed = True
        ws_closed.set()

    ws_client.close.side_effect = close
    return ws_closed


def block_receive_after(
    ws_client: AsyncMock, ws_closed: asyncio.Event, count: int
) -> asyncio.Event:
    """Block the websocket receive after a number of messages.

    Return an event that is set when the receive call is blocked.
    """
    receive = ws_client.receive.side_effect
    receive_blocked = asyncio.Event()

    async def receive_closed() -> WSMessage:
        """Wait until the websocket is closed."""
        receive_blocked.set()
        await ws_closed.wait()
        return WSMessage(WSMsgType.CLOSED, None, None)

    receivers = iter([*[receive] * count, receive_closed])

    async def receive_next() -> Mock | WSMessage:
        """Receive with the next receiver."""
        return await next(receivers)()

    ws_client.receive.side_effect = receive_next
    return receive_blocked


async def test_connect_disconnect(client_session, url):
    """Test client connect and disconnect."""
    async with Client(url, client_session) as client:
        assert client.connected

    assert not client.connected


@pytest.mark.parametrize(
    "error",
    [ClientError, WSServerHandshakeError(Mock(RequestInfo), (Mock(ClientResponse),))],
)
async def test_cannot_connect(client_session, url, error):
    """Test cannot connect."""
    client_session.ws_connect.side_effect = error
    client = Client(url, client_session)

    with pytest.raises(CannotConnect):
        await client.connect()

    assert not client.connected


async def test_send_command_schema(
    client_session: AsyncMock,
    url: str,
    ws_client: AsyncMock,
    driver_ready: asyncio.Event,
) -> None:
    """Test sending unsupported command."""
    client = Client(url, client_session)
    await client.connect()
    assert client.connected
    await client.listen(driver_ready)
    ws_client.receive.assert_awaited()

    # test schema version is at server maximum
    if client.version.max_schema_version < MAX_SERVER_SCHEMA_VERSION:
        assert client.schema_version == client.version.max_schema_version

    # send command of current schema version should not fail
    with pytest.raises(NotConnected):
        await client.async_send_command(
            {"command": "test"}, require_schema=client.schema_version
        )
    # send command of unsupported schema version should fail
    with pytest.raises(InvalidServerVersion):
        await client.async_send_command(
            {"command": "test"}, require_schema=client.schema_version + 2
        )
    with pytest.raises(InvalidServerVersion):
        await client.async_send_command_no_wait(
            {"command": "test"}, require_schema=client.schema_version + 2
        )


async def test_min_schema_version(client_session, url, version_data):
    """Test client connect with invalid schema version."""
    version_data["minSchemaVersion"] = 100
    client = Client(url, client_session)

    with pytest.raises(InvalidServerVersion):
        await client.connect()

    assert not client.connected


async def test_max_schema_version(client_session, url, version_data):
    """Test client connect with invalid schema version."""
    version_data["maxSchemaVersion"] = 0
    client = Client(url, client_session)

    with pytest.raises(InvalidServerVersion):
        await client.connect()

    assert not client.connected


async def test_send_json_when_disconnected(client_session, url):
    """Test send json message when disconnected."""
    client = Client(url, client_session)

    assert not client.connected

    with pytest.raises(NotConnected):
        await client.async_send_command({"test": None})


async def test_listen(client_session, url, driver_ready):
    """Test client listen."""
    client = Client(url, client_session)

    assert not client.driver

    await client.connect()

    assert client.connected

    asyncio.create_task(client.listen(driver_ready))
    await driver_ready.wait()
    assert client.driver

    await client.disconnect()
    assert not client.connected


async def test_listen_client_error(
    client_session, url, ws_client, messages, ws_message, driver_ready
):
    """Test websocket error on listen."""
    client = Client(url, client_session)
    await client.connect()
    assert client.connected

    messages.append(ws_message)

    ws_client.receive.side_effect = asyncio.CancelledError()

    # This should break out of the listen loop before any message is received.
    with pytest.raises(asyncio.CancelledError):
        await client.listen(driver_ready)

    assert not ws_message.json.called


@pytest.mark.parametrize(
    "message_type, exception",
    [
        (WSMsgType.ERROR, ConnectionFailed),
        (WSMsgType.BINARY, InvalidMessage),
    ],
)
async def test_listen_error_message_types(
    client_session, url, messages, ws_message, message_type, exception, driver_ready
):
    """Test different websocket message types that should raise on listen."""
    client = Client(url, client_session)
    await client.connect()
    assert client.connected

    ws_message.type = message_type
    messages.append(ws_message)

    with pytest.raises(exception):
        await client.listen(driver_ready)


@pytest.mark.parametrize(
    "message_type", [WSMsgType.CLOSE, WSMsgType.CLOSED, WSMsgType.CLOSING]
)
async def test_listen_disconnect_message_types(
    client_session, url, ws_client, messages, ws_message, message_type, driver_ready
):
    """Test different websocket message types that stop listen."""
    async with Client(url, client_session) as client:
        assert client.connected
        ws_message.type = message_type
        messages.append(ws_message)

        # This should break out of the listen loop before handling the received message.
        # Otherwise there will be an error.
        await client.listen(driver_ready)

    # Assert that we received a message.
    ws_client.receive.assert_awaited()


async def test_listen_invalid_message_data(
    client_session, url, messages, ws_message, driver_ready
):
    """Test websocket message data that should raise on listen."""
    client = Client(url, client_session)
    await client.connect()
    assert client.connected

    ws_message.json.side_effect = ValueError("Boom")
    messages.append(ws_message)

    with pytest.raises(InvalidMessage):
        await client.listen(driver_ready)


async def test_listen_not_success(client_session, url, result, driver_ready):
    """Test receive result message with success False on listen."""
    result["success"] = False
    result["errorCode"] = "error_code"
    result["message"] = "test"
    client = Client(url, client_session)
    await client.connect()

    with pytest.raises(FailedCommand):
        await client.listen(driver_ready)

    assert not client.connected


async def test_initialize_not_success(
    client_session, url, initialize_data, driver_ready
):
    """Test receive result message with success False on listen."""
    initialize_data["success"] = False
    initialize_data["errorCode"] = "error_code"
    initialize_data["message"] = "test"
    client = Client(url, client_session)
    await client.connect()

    with pytest.raises(FailedCommand):
        await client.listen(driver_ready)

    assert not client.connected


async def test_get_log_config_not_success(
    client_session, url, get_log_config_data, driver_ready
):
    """Test receive log config message with success False on listen."""
    get_log_config_data["success"] = False
    get_log_config_data["errorCode"] = "error_code"
    get_log_config_data["message"] = "test"
    client = Client(url, client_session)
    await client.connect()

    with pytest.raises(FailedCommand):
        await client.listen(driver_ready)

    assert not client.connected


async def test_listen_without_connect(client_session, url, driver_ready):
    """Test listen without first being connected."""
    client = Client(url, client_session)
    assert not client.connected

    with pytest.raises(InvalidState):
        await client.listen(driver_ready)


async def test_listen_event(
    client_session, url, ws_client, messages, ws_message, result, driver_ready
):
    """Test receiving event result type on listen."""
    client = Client(url, client_session)
    await client.connect()

    assert client.connected

    result["type"] = "event"
    result["event"] = {
        "source": "node",
        "event": "value updated",
        "nodeId": 52,
        "args": {
            "commandClassName": "Basic",
            "commandClass": 32,
            "endpoint": 0,
            "property": "currentValue",
            "newValue": 255,
            "prevValue": 255,
            "propertyName": "currentValue",
        },
    }
    messages.append(ws_message)

    await client.listen(driver_ready)
    ws_client.receive.assert_awaited()


async def test_listen_unknown_result_type(
    client_session: AsyncMock,
    url: str,
    ws_client: AsyncMock,
    result: dict[str, Any],
    driver_ready: asyncio.Event,
) -> None:
    """Test websocket message with unknown type on listen."""
    client = Client(url, client_session)
    await client.connect()

    assert client.connected

    result["type"] = "unknown"

    # Receiving an unknown message type should not error.
    await client.listen(driver_ready)

    ws_client.receive.assert_awaited()


async def test_command_error_handling(client, mock_command):
    """Test error handling."""
    mock_command(
        {"command": "some_command"},
        {"errorCode": "unknown_command", "message": "test"},
        False,
    )

    with pytest.raises(FailedCommand) as raised:
        await client.async_send_command({"command": "some_command"})

    assert raised.value.error_code == "unknown_command"
    assert str(raised.value) == "unknown_command: test"

    mock_command(
        {"command": "some_zjs_command"},
        {
            "errorCode": "zwave_error",
            "zwaveErrorCode": 3,
            "zwaveErrorMessage": "Node 5 is dead",
        },
        False,
    )

    with pytest.raises(FailedZWaveCommand) as raised:
        await client.async_send_command({"command": "some_zjs_command"})

    assert raised.value.error_code == "zwave_error"
    assert raised.value.zwave_error_code == 3
    assert raised.value.zwave_error_message == "Node 5 is dead"


async def test_record_messages(client, wallmote_central_scene, mock_command, uuid4):
    """Test recording messages."""
    # pylint: disable=protected-access
    assert not client.recording_messages
    assert not client._recorded_commands
    assert not client._recorded_events
    client.begin_recording_messages()
    mock_command(
        {"command": "some_command"},
        {},
    )

    with pytest.raises(InvalidState):
        client.begin_recording_messages()

    with patch("zwave_js_server.client.datetime") as mock_dt:
        mock_dt.utcnow.return_value = datetime(2022, 1, 7, 1)

        await client.async_send_command({"command": "some_command"})

    assert len(client._recorded_commands) == 1
    assert len(client._recorded_events) == 0
    assert uuid4 in client._recorded_commands
    assert client._recorded_commands[uuid4]["record_type"] == "command"
    assert client._recorded_commands[uuid4]["command"] == "some_command"
    assert client._recorded_commands[uuid4]["command_msg"] == {
        "command": "some_command",
        "messageId": uuid4,
    }
    assert client._recorded_commands[uuid4]["result_msg"] == {
        "messageId": "1234",
        "result": {},
        "success": True,
        "type": "result",
    }
    assert "ts" in client._recorded_commands[uuid4]
    assert "result_ts" in client._recorded_commands[uuid4]

    with patch("zwave_js_server.client.datetime") as mock_dt:
        mock_dt.utcnow.return_value = datetime(2022, 1, 7, 0)
        client._handle_incoming_message(
            {
                "type": "event",
                "event": {
                    "source": "node",
                    "event": "value updated",
                    "nodeId": wallmote_central_scene.node_id,
                    "args": {
                        "commandClassName": "Binary Switch",
                        "commandClass": 39,
                        "endpoint": 0,
                        "property": "currentValue",
                        "newValue": False,
                        "prevValue": True,
                        "propertyName": "currentValue",
                    },
                },
            }
        )
    assert len(client._recorded_commands) == 1
    assert len(client._recorded_events) == 1
    logging.getLogger(__name__).error(client._recorded_events)
    event = client._recorded_events[0]
    assert event["record_type"] == "event"
    assert event["type"] == "value updated"
    assert event["event_msg"] == {
        "type": "event",
        "event": {
            "source": "node",
            "event": "value updated",
            "nodeId": wallmote_central_scene.node_id,
            "args": {
                "commandClassName": "Binary Switch",
                "commandClass": 39,
                "endpoint": 0,
                "property": "currentValue",
                "newValue": False,
                "prevValue": True,
                "propertyName": "currentValue",
            },
        },
    }
    assert "ts" in event

    replay_dump = client.end_recording_messages()

    assert len(replay_dump) == 2
    assert len(client._recorded_commands) == 0
    assert len(client._recorded_events) == 0

    # Testing that events are properly sorted by timestamp. Even though the event
    # comes after the command in the code, the patch should make the event appear first
    assert replay_dump[0]["record_type"] == "event"

    with pytest.raises(InvalidState):
        client.end_recording_messages()


async def test_additional_user_agent_components(client_session, url):
    """Test additionalUserAgentComponents parameter."""
    # pylint: disable=protected-access
    client = Client(
        url, client_session, additional_user_agent_components={"foo": "bar"}
    )
    client._client = True
    with (
        patch(
            "zwave_js_server.client.Client._send_json_message", return_value=None
        ) as send_json_mock,
        patch(
            "zwave_js_server.client.Client._receive_json_or_raise",
            return_value={"success": True},
        ),
    ):
        await client.initialize()
        send_json_mock.assert_called_once_with(
            {
                "command": "initialize",
                "messageId": "initialize",
                "schemaVersion": 53,
                "additionalUserAgentComponents": {
                    "zwave-js-server-python": __version__,
                    "foo": "bar",
                },
            }
        )


async def test_pop_future_none(client_session, url, driver_ready):
    """Test when a future has been cleared from futures dict, popping still works."""
    # pylint: disable=protected-access
    client = Client(url, client_session)
    await client.connect()

    assert client.connected

    asyncio.create_task(client.listen(driver_ready))

    await driver_ready.wait()

    with pytest.raises(NotConnected):
        await client.async_send_command({"command": "some_command"})

    # The caller's task was not cancelled, only the connection was closed.
    current_task = asyncio.current_task()
    assert current_task is not None
    assert current_task.cancelling() == 0
    assert not client._result_futures


async def test_send_command_not_connected_pops_future(client_session, url):
    """Test the result future is removed when sending the command fails."""
    # pylint: disable=protected-access
    client = Client(url, client_session)

    assert not client.connected

    with pytest.raises(NotConnected):
        await client.async_send_command({"command": "some_command"})

    assert not client._result_futures


async def test_log_server(
    client: Client,
    driver: Driver,
    caplog: pytest.LogCaptureFixture,
    mock_command: MockCommandProtocol,
) -> None:
    """Test logging from server."""
    # pylint: disable=protected-access
    assert client.connected
    mock_command(
        {"command": "start_listening_logs"},
        {},
    )
    mock_command(
        {"command": "stop_listening_logs"},
        {},
    )
    # Set log levels to force the lib to change log levels
    LOGGER.setLevel(logging.INFO)
    client.driver.log_config = LogConfig(True, LogLevel.DEBUG, False, None, None)
    await client.enable_server_logging()
    assert client.server_logging_enabled
    assert len(caplog.records) == 2
    assert "logging is currently more verbose" in caplog.records[0].message
    assert caplog.records[0].name == "zwave_js_server"

    # Test that enabling again is a no-op
    await client.enable_server_logging()
    assert client.server_logging_enabled
    assert len(caplog.records) == 2

    LOGGER.setLevel(logging.INFO)
    event = Event(
        "log config updated",
        data={
            "source": "driver",
            "event": "log config updated",
            "config": {"level": "silly"},
        },
    )
    driver.receive_event(event)

    assert len(caplog.records) == 3
    assert "logging is currently more verbose" in caplog.records[2].message
    assert caplog.records[2].name == "zwave_js_server"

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
    assert len(caplog.records) == 4
    assert "Node 005" in caplog.records[3].message
    assert caplog.records[3].levelno == logging.DEBUG
    assert caplog.records[3].name == "zwave_js_server.server"

    # First time we disable should be clean
    client.disable_server_logging()
    assert not client.server_logging_enabled
    assert len(caplog.records) == 4

    # Test that disabling again is a no-op
    client.disable_server_logging()
    assert not client.server_logging_enabled

    # Test that enabling server logging raises an error when client is not connected
    client.driver = None
    client._client = None

    with pytest.raises(InvalidState):
        await client.enable_server_logging()

    client.disable_server_logging()


@pytest.mark.parametrize(
    ("server_level", "expected_level", "expected_warnings"),
    [
        (LogLevel.DEBUG, logging.DEBUG, 1),
        (LogLevel.ERROR, logging.INFO, 0),
        (LogLevel.INFO, logging.INFO, 0),
        (None, logging.INFO, 0),
    ],
    ids=["more_verbose", "less_verbose", "equal", "no_level"],
)
async def test_enable_server_logging_log_level(
    client: Client,
    driver: Driver,
    caplog: pytest.LogCaptureFixture,
    mock_command: MockCommandProtocol,
    server_level: LogLevel | None,
    expected_level: int,
    expected_warnings: int,
) -> None:
    """Test library log level when server logging is enabled."""
    mock_command({"command": "start_listening_logs"}, {})
    caplog.set_level(logging.INFO, logger=LOGGER.name)
    driver.log_config = LogConfig(level=server_level)

    await client.enable_server_logging()

    assert client.server_logging_enabled
    assert LOGGER.level == expected_level
    assert caplog.text.count("more verbose than library logging") == expected_warnings


@pytest.mark.parametrize(
    ("config", "expected_level", "expected_warnings"),
    [
        ({"level": "silly"}, logging.DEBUG, 1),
        ({"level": "error"}, logging.INFO, 0),
        ({"level": "info"}, logging.INFO, 0),
        ({}, logging.INFO, 0),
    ],
    ids=["more_verbose", "less_verbose", "equal", "no_level"],
)
async def test_log_config_updated_log_level(
    client: Client,
    driver: Driver,
    caplog: pytest.LogCaptureFixture,
    mock_command: MockCommandProtocol,
    config: dict[str, Any],
    expected_level: int,
    expected_warnings: int,
) -> None:
    """Test library log level on a log config updated event."""
    mock_command({"command": "start_listening_logs"}, {})
    caplog.set_level(logging.INFO, logger=LOGGER.name)
    await client.enable_server_logging()
    assert "more verbose than library logging" not in caplog.text

    driver.receive_event(
        Event(
            type="log config updated",
            data={
                "source": "driver",
                "event": "log config updated",
                "config": config,
            },
        )
    )

    assert LOGGER.level == expected_level
    assert caplog.text.count("more verbose than library logging") == expected_warnings
    assert "Error handling event" not in caplog.text


@pytest.fixture(name="multisensor_6_in_state")
def multisensor_6_in_state_fixture(
    result: dict[str, Any], multisensor_6_state: dict[str, Any]
) -> None:
    """Add the multisensor 6 node to the initial state."""
    result["result"] = {
        "state": {
            **result["result"]["state"],
            "nodes": [deepcopy(multisensor_6_state)],
        }
    }


@pytest.mark.parametrize(
    ("handler", "event", "log_message"),
    [
        (
            "zwave_js_server.model.controller.Controller.handle_inclusion_aborted",
            {"source": "controller", "event": "inclusion aborted"},
            "Error handling event, skipping it "
            "(source: controller, event: inclusion aborted, node ID: None)",
        ),
        (
            "zwave_js_server.model.node.Node.handle_dead",
            {"source": "node", "event": "dead", "nodeId": 52, "oldStatus": 4},
            "Error handling event, skipping it "
            "(source: node, event: dead, node ID: 52)",
        ),
    ],
)
@pytest.mark.usefixtures("multisensor_6_in_state")
async def test_listen_event_handler_error(
    client_session: AsyncMock,
    url: str,
    messages: deque[Mock],
    caplog: pytest.LogCaptureFixture,
    handler: str,
    event: dict[str, Any],
    log_message: str,
) -> None:
    """Test an event handler error doesn't stop listen."""
    client = Client(ws_server_url=url, aiohttp_session=client_session)
    await client.connect()

    messages.append(create_ws_message(result={"type": "event", "event": event}))
    messages.append(
        create_ws_message(
            result={
                "type": "event",
                "event": {
                    "source": "controller",
                    "event": "status changed",
                    "status": ControllerStatus.JAMMED,
                },
            }
        )
    )

    with patch(handler, side_effect=ValueError("Unexpected data")) as mock_handler:
        await client.listen(driver_ready=asyncio.Event())

    mock_handler.assert_called_once()
    assert not messages
    assert client.driver is not None
    assert client.driver.controller.status is ControllerStatus.JAMMED
    assert ("zwave_js_server", logging.ERROR, log_message) in caplog.record_tuples
    assert "ValueError: Unexpected data" in caplog.text


async def test_connect_existing_driver(
    client: Client, driver: Driver, client_session: AsyncMock
) -> None:
    """Test that connect refuses an existing driver."""
    with pytest.raises(InvalidState, match="Re-connected with existing driver"):
        await client.connect()

    client_session.ws_connect.assert_not_called()
    assert client.driver is driver


@pytest.mark.parametrize(
    "received_messages",
    [
        pytest.param(0, id="initialize"),
        pytest.param(1, id="get_log_config"),
        pytest.param(2, id="state"),
    ],
)
async def test_disconnect_during_listen_handshake(
    client_session: AsyncMock,
    url: str,
    ws_client: AsyncMock,
    ws_closed: asyncio.Event,
    driver_ready: asyncio.Event,
    received_messages: int,
) -> None:
    """Test that disconnect waits for listen during the handshake."""
    client = Client(url, client_session)
    await client.connect()
    receive_blocked = block_receive_after(ws_client, ws_closed, count=received_messages)
    listen_task = asyncio.create_task(client.listen(driver_ready))
    await receive_blocked.wait()

    await client.disconnect()

    assert listen_task.done()
    assert listen_task.exception() is None
    assert not client.connected
    assert client.driver is None
    assert not driver_ready.is_set()
    ws_client.close.assert_awaited_once_with()


async def test_disconnect_during_driver_build(
    client_session: AsyncMock,
    url: str,
    ws_client: AsyncMock,
    driver_ready: asyncio.Event,
    driver_build: DriverBuild,
) -> None:
    """Test that disconnect waits for listen while the driver is created."""
    client = Client(url, client_session)
    await client.connect()
    listen_task = asyncio.create_task(client.listen(driver_ready))
    await driver_build.wait_started()

    # Listen can only continue when disconnect waits for it.
    driver_build.release.set()
    await client.disconnect()

    assert listen_task.done()
    assert listen_task.exception() is None
    assert not client.connected
    assert client.driver is None
    assert not driver_ready.is_set()
    ws_client.close.assert_awaited_once_with()


async def test_disconnect_twice_during_driver_build(
    client_session: AsyncMock,
    url: str,
    ws_closed: asyncio.Event,
    driver_ready: asyncio.Event,
    driver_build: DriverBuild,
) -> None:
    """Test that a second disconnect also waits for listen."""
    client = Client(url, client_session)
    await client.connect()
    listen_task = asyncio.create_task(client.listen(driver_ready))
    await driver_build.wait_started()
    disconnect_task = asyncio.create_task(client.disconnect())
    await ws_closed.wait()

    driver_build.release.set()
    await client.disconnect()

    assert listen_task.done()
    assert listen_task.exception() is None
    assert client.driver is None

    await disconnect_task

    assert client.driver is None


async def test_listen_twice(
    client_session: AsyncMock,
    url: str,
    driver_ready: asyncio.Event,
    driver_build: DriverBuild,
) -> None:
    """Test that a second listen is refused and the first one continues."""
    client = Client(url, client_session)
    await client.connect()
    listen_task = asyncio.create_task(client.listen(driver_ready))
    await driver_build.wait_started()

    with pytest.raises(InvalidState, match="Already listening"):
        await client.listen(driver_ready=asyncio.Event())

    assert client.connected
    assert not listen_task.done()

    driver_build.release.set()
    await driver_ready.wait()

    assert client.driver is not None

    await client.disconnect()

    assert listen_task.done()
    assert client.driver is None


async def test_disconnect_after_listen_cancelled(
    client_session: AsyncMock,
    url: str,
    ws_client: AsyncMock,
    ws_closed: asyncio.Event,
    driver_ready: asyncio.Event,
) -> None:
    """Test that disconnect does not wait for a cancelled listen."""
    client = Client(url, client_session)
    await client.connect()
    receive_blocked = block_receive_after(ws_client, ws_closed, count=0)
    listen_task = asyncio.create_task(client.listen(driver_ready))
    await receive_blocked.wait()
    listen_task.cancel()

    with pytest.raises(asyncio.CancelledError):
        await listen_task

    assert not client.connected

    await client.disconnect()

    assert client.driver is None


async def test_connect_after_cancelled_disconnect(
    client_session: AsyncMock,
    url: str,
    ws_closed: asyncio.Event,
    driver_ready: asyncio.Event,
    driver_build: DriverBuild,
) -> None:
    """Test that connect is refused while listen still creates the driver."""
    client = Client(url, client_session)
    await client.connect()
    listen_task = asyncio.create_task(client.listen(driver_ready))
    await driver_build.wait_started()
    disconnect_task = asyncio.create_task(client.disconnect())
    await ws_closed.wait()
    disconnect_task.cancel()

    with pytest.raises(asyncio.CancelledError):
        await disconnect_task

    with pytest.raises(InvalidState, match="Re-connected while listening"):
        await client.connect()

    client_session.ws_connect.assert_called_once()

    driver_build.release.set()
    await listen_task

    assert client.driver is None
    assert not driver_ready.is_set()


async def test_slow_disconnect_keeps_new_driver(
    client_session: AsyncMock,
    url: str,
    ws_client: AsyncMock,
    messages: deque[Mock],
    driver_ready: asyncio.Event,
) -> None:
    """Test that a slow disconnect keeps the driver of a new connection."""
    all_messages = list(messages)
    closed = asyncio.Event()
    release_close = asyncio.Event()

    async def close() -> None:
        """Mark the websocket as closed and wait for the server."""
        ws_client.closed = True
        closed.set()
        await release_close.wait()

    ws_client.close.side_effect = close
    client = Client(url, client_session)
    await client.connect()
    disconnect_task = asyncio.create_task(client.disconnect())
    await closed.wait()

    # Connect again while the first disconnect waits for the server.
    messages.clear()
    messages.extend(all_messages)
    ws_client.closed = False
    await client.connect()
    await client.listen(driver_ready)
    driver = client.driver

    assert driver is not None

    release_close.set()
    await disconnect_task

    assert client.driver is driver


async def test_disconnect_after_listen_close_error(
    client_session: AsyncMock,
    url: str,
    ws_client: AsyncMock,
    ws_closed: asyncio.Event,
    driver_ready: asyncio.Event,
) -> None:
    """Test that disconnect does not wait for a listen that failed to close."""
    client = Client(url, client_session)
    await client.connect()
    receive_blocked = block_receive_after(ws_client, ws_closed, count=0)

    async def close() -> None:
        """Close the websocket with an error."""
        ws_client.closed = True
        raise ClientError("Close failed")

    ws_client.close.side_effect = close
    listen_task = asyncio.create_task(client.listen(driver_ready))
    await receive_blocked.wait()
    listen_task.cancel()

    with pytest.raises(ClientError, match="Close failed"):
        await listen_task

    await client.disconnect()

    assert not client.connected
    assert client.driver is None
