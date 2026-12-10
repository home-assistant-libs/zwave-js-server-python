"""
Model for a Zwave Node's Notification Event.

https://zwave-js.github.io/node-zwave-js/#/api/node?id=quotnotificationquot
"""

from __future__ import annotations

from dataclasses import dataclass, field
import logging
from typing import TYPE_CHECKING, Any, Literal, TypedDict

from ..const.command_class.battery import BatteryReplacementStatus
from ..const.command_class.multilevel_switch import MultilevelSwitchCommand
from ..const.command_class.power_level import PowerLevelTestStatus
from ..exceptions import UnparseableValue
from ..util.helpers import parse_buffer

if TYPE_CHECKING:
    from .node import Node

_LOGGER = logging.getLogger(__package__)


class BaseNotificationDataType(TypedDict):
    """Represent a base notification event data dict type."""

    source: Literal["node"]  # required
    event: Literal["notification"]  # required
    nodeId: int  # required
    endpointIndex: int  # required
    ccId: int  # required


@dataclass(frozen=True)
class BaseNotification:
    """Model for a Zwave Node's notification event."""

    node: Node
    data: BaseNotificationDataType = field(repr=False)
    node_id: int = field(init=False, repr=False)
    endpoint_idx: int = field(init=False)
    command_class: int = field(init=False)

    def __post_init__(self) -> None:
        """Post initialization."""
        object.__setattr__(self, "node_id", self.data["nodeId"])
        object.__setattr__(self, "endpoint_idx", self.data["endpointIndex"])
        object.__setattr__(self, "command_class", self.data["ccId"])


class BatteryNotificationArgsDataType(TypedDict):
    """Represent args for a Battery CC notification event data dict type."""

    eventType: Literal["battery low"]  # required
    urgency: int  # required


class BatteryNotificationDataType(BaseNotificationDataType):
    """Represent a Battery CC notification event data dict type."""

    args: BatteryNotificationArgsDataType  # required


@dataclass(frozen=True)
class BatteryNotification(BaseNotification):
    """Model for a Zwave Node's Battery CC notification event."""

    data: BatteryNotificationDataType = field(repr=False)
    event_type: str = field(init=False)
    urgency: BatteryReplacementStatus = field(init=False)

    def __post_init__(self) -> None:
        """Post initialize."""
        super().__post_init__()
        object.__setattr__(self, "event_type", self.data["args"]["eventType"])
        object.__setattr__(
            self, "urgency", BatteryReplacementStatus(self.data["args"]["urgency"])
        )


class EntryControlNotificationArgsDataType(TypedDict, total=False):
    """Represent args for a Entry Control CC notification event data dict type."""

    eventType: int  # required
    eventTypeLabel: str
    dataType: int  # required
    dataTypeLabel: str
    eventData: str | dict[str, Any]


class EntryControlNotificationDataType(BaseNotificationDataType):
    """Represent an Entry Control CC notification event data dict type."""

    args: EntryControlNotificationArgsDataType  # required


@dataclass(frozen=True)
class EntryControlNotification(BaseNotification):
    """Model for a Zwave Node's Entry Control CC notification event."""

    data: EntryControlNotificationDataType = field(repr=False)
    event_type: int = field(init=False)
    event_type_label: str | None = field(init=False)
    data_type: int = field(init=False)
    data_type_label: str | None = field(init=False)
    event_data: str | dict[str, Any] | None = field(init=False, default=None)

    def __post_init__(self) -> None:
        """Post initialize."""
        super().__post_init__()
        object.__setattr__(self, "event_type", self.data["args"]["eventType"])
        # Z-Wave JS omits eventTypeLabel for event types it has no name for
        # (e.g. 255 from a Ring Keypad v2); dataTypeLabel is read the same way
        # for consistency.
        object.__setattr__(
            self, "event_type_label", self.data["args"].get("eventTypeLabel")
        )
        object.__setattr__(self, "data_type", self.data["args"]["dataType"])
        object.__setattr__(
            self, "data_type_label", self.data["args"].get("dataTypeLabel")
        )
        if event_data := self.data["args"].get("eventData"):
            try:
                object.__setattr__(self, "event_data", parse_buffer(event_data))
            except UnparseableValue:
                # A device can report a malformed buffer. Leave event_data unset
                # rather than letting the error escape the listen loop, the same
                # way Node._update_values skips unparseable value payloads.
                #
                # The payload is deliberately not logged: for ENTER and RFID
                # events it carries keypad input or credential data, so only
                # non-secret diagnostics go to the log.
                _LOGGER.warning(
                    "Unparseable event data in Entry Control notification from "
                    "node %s (event type %s, data type %s)",
                    self.node_id,
                    self.event_type,
                    self.data_type,
                )


class NotificationNotificationArgsDataType(TypedDict, total=False):
    """Represent args for a Notification CC notification event data dict type."""

    type: int  # required
    label: str  # required
    event: int  # required
    eventLabel: str  # required
    parameters: dict[str, Any]


class NotificationNotificationDataType(BaseNotificationDataType):
    """Represent a Notification CC notification event data dict type."""

    args: NotificationNotificationArgsDataType  # required


@dataclass(frozen=True)
class NotificationNotification(BaseNotification):
    """Model for a Zwave Node's Notification CC notification event."""

    data: NotificationNotificationDataType = field(repr=False)
    type_: int = field(init=False)
    label: str = field(init=False)
    event: int = field(init=False)
    event_label: str = field(init=False)
    parameters: dict[str, Any] = field(init=False)

    def __post_init__(self) -> None:
        """Post initialize."""
        super().__post_init__()
        object.__setattr__(self, "type_", self.data["args"]["type"])
        object.__setattr__(self, "label", self.data["args"]["label"])
        object.__setattr__(self, "event", self.data["args"]["event"])
        object.__setattr__(self, "event_label", self.data["args"]["eventLabel"])
        object.__setattr__(self, "parameters", self.data["args"].get("parameters", {}))


class PowerLevelNotificationArgsDataType(TypedDict):
    """Represent args for a Power Level CC notification event data dict type."""

    testNodeId: int
    status: int
    acknowledgedFrames: int


class PowerLevelNotificationDataType(BaseNotificationDataType):
    """Represent a Power Level CC notification event data dict type."""

    args: PowerLevelNotificationArgsDataType  # required


@dataclass(frozen=True)
class PowerLevelNotification(BaseNotification):
    """Model for a Zwave Node's Power Level CC notification event."""

    data: PowerLevelNotificationDataType = field(repr=False)
    test_node_id: int = field(init=False)
    status: PowerLevelTestStatus = field(init=False)
    acknowledged_frames: int = field(init=False)

    def __post_init__(self) -> None:
        """Post initialize."""
        super().__post_init__()
        object.__setattr__(self, "test_node_id", self.data["args"]["testNodeId"])
        object.__setattr__(
            self, "status", PowerLevelTestStatus(self.data["args"]["status"])
        )
        object.__setattr__(
            self, "acknowledged_frames", self.data["args"]["acknowledgedFrames"]
        )


class MultilevelSwitchNotificationArgsDataType(TypedDict, total=False):
    """Represent args for a Multi Level Switch CC notification event data dict type."""

    eventType: int  # required
    eventTypeLabel: str  # required
    direction: str


class MultilevelSwitchNotificationDataType(BaseNotificationDataType):
    """Represent a Multi Level Switch CC notification event data dict type."""

    args: MultilevelSwitchNotificationArgsDataType  # required


@dataclass(frozen=True)
class MultilevelSwitchNotification(BaseNotification):
    """Model for a Zwave Node's Multi Level CC notification event."""

    data: MultilevelSwitchNotificationDataType = field(repr=False)
    event_type: MultilevelSwitchCommand = field(init=False)
    event_type_label: str = field(init=False)
    direction: str | None = field(init=False)

    def __post_init__(self) -> None:
        """Post initialize."""
        super().__post_init__()
        object.__setattr__(
            self, "event_type", MultilevelSwitchCommand(self.data["args"]["eventType"])
        )
        object.__setattr__(
            self, "event_type_label", self.data["args"]["eventTypeLabel"]
        )
        object.__setattr__(self, "direction", self.data["args"].get("direction"))
