"""Provide a model for the Z-Wave JS value."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import IntEnum, StrEnum
from functools import cached_property
from typing import TYPE_CHECKING, Any, NotRequired, Self, TypedDict, cast

from ..const import (
    VALUE_UNKNOWN,
    CommandStatus,
    ConfigurationValueType,
    SetValueStatus,
    SupervisionStatus,
)
from ..event import Event
from ..util.helpers import parse_buffer
from .duration import Duration, DurationDataType

if TYPE_CHECKING:
    from .node import Node


class ValueType(StrEnum):
    """Enum with all value types."""

    ANY = "any"
    BOOLEAN = "boolean"
    NUMBER = "number"
    STRING = "string"


class AllowedSingleValueDataType(TypedDict):
    """Represent a single allowed value entry (`{value: number}`)."""

    value: int


# `from` is a Python keyword, so the functional TypedDict form is required.
AllowedRangeValueDataType = TypedDict(
    "AllowedRangeValueDataType",
    {"from": int, "to": int, "step": NotRequired[int]},
)


# AllowedValue is a discriminated union: either a single value or an inclusive range.
# The TypeScript type is `{ value: number } | { from: number; to: number; step?: number }`.
AllowedValueDataType = AllowedSingleValueDataType | AllowedRangeValueDataType


@dataclass(frozen=True)
class AllowedSingleValue:
    """A single allowed value for a numeric metadata field (schema 46+)."""

    value: int

    @classmethod
    def from_dict(cls, data: AllowedSingleValueDataType) -> AllowedSingleValue:
        """Initialize from dict."""
        return cls(value=data["value"])


@dataclass(frozen=True)
class AllowedRangeValue:
    """An inclusive allowed value range for a numeric metadata field (schema 46+)."""

    from_: int
    to: int
    step: int | None = None

    @classmethod
    def from_dict(cls, data: AllowedRangeValueDataType) -> Self:
        """Initialize from dict."""
        return cls(from_=data["from"], to=data["to"], step=data.get("step"))


# Discriminated union — use isinstance() to differentiate.
AllowedValue = AllowedSingleValue | AllowedRangeValue


class MetaDataType(TypedDict):
    """Represent a metadata data dict type."""

    type: str
    readable: bool
    writeable: bool
    description: NotRequired[str]
    label: NotRequired[str]
    min: NotRequired[int | float | None]
    max: NotRequired[int | float | None]
    unit: NotRequired[str | None]
    states: NotRequired[dict[str, str]]
    ccSpecific: NotRequired[dict[str, Any]]
    valueChangeOptions: NotRequired[list[str]]
    allowManualEntry: NotRequired[bool]
    stateful: NotRequired[bool]
    secret: NotRequired[bool]
    default: NotRequired[int | float]
    allowed: NotRequired[list[AllowedValueDataType]]  # schema 46+
    # Configuration Value specific attributes
    valueSize: NotRequired[int]
    format: NotRequired[int]
    noBulkSupport: NotRequired[bool]  # deprecated
    isAdvanced: NotRequired[bool]
    requiresReInclusion: NotRequired[bool]
    isFromConfig: NotRequired[bool]
    purpose: NotRequired[str]  # schema 46+, configuration metadata only


class ValueDataType(TypedDict):
    """Represent a value data dict type.

    This covers both values in a node dump and the args of value events, since a
    Value can be created from either. Only the translated value ID keys are
    common to all of them: ccVersion and metadata are only in node dumps (and
    metadata in `metadata updated` events), and each value event carries a
    different subset of value, newValue and prevValue.
    """

    commandClass: int
    commandClassName: str
    property: int | str
    endpoint: NotRequired[int]
    propertyName: NotRequired[str]
    propertyKey: NotRequired[int | str]
    propertyKeyName: NotRequired[str]
    value: NotRequired[Any]
    newValue: NotRequired[Any]
    prevValue: NotRequired[Any]
    metadata: NotRequired[MetaDataType]
    ccVersion: NotRequired[int]


def _get_value_id_str_from_dict(node: Node, val: ValueDataType) -> str:
    """Return string ID of value from ValueDataType dict."""
    return get_value_id_str(
        node,
        val["commandClass"],
        val["property"],
        val.get("endpoint"),
        val.get("propertyKey"),
    )


def get_value_id_str(
    node: Node,
    command_class: int,
    property_: int | str,
    endpoint: int | None = None,
    property_key: int | str | None = None,
) -> str:
    """Return string ID of value."""
    # If endpoint is not provided, assume root endpoint
    endpoint_ = endpoint or 0
    value_id = f"{node.node_id}-{command_class}-{endpoint_}-{property_}"
    # Property key is only included when it has a value
    if property_key is not None:
        value_id += f"-{property_key}"
    return value_id


class ValueMetadata:
    """Represent metadata on a value instance."""

    def __init__(self, data: MetaDataType) -> None:
        """Initialize metadata."""
        self.data = data

    @property
    def type(self) -> str:
        """Return type."""
        return self.data["type"]

    @property
    def readable(self) -> bool | None:
        """Return readable."""
        return self.data.get("readable")

    @property
    def writeable(self) -> bool | None:
        """Return writeable."""
        return self.data.get("writeable")

    @property
    def label(self) -> str | None:
        """Return label."""
        return self.data.get("label")

    @property
    def description(self) -> str | None:
        """Return description."""
        return self.data.get("description")

    @property
    def min(self) -> int | float | None:
        """Return min."""
        return self.data.get("min")

    @property
    def max(self) -> int | float | None:
        """Return max."""
        return self.data.get("max")

    @property
    def unit(self) -> str | None:
        """Return unit."""
        return self.data.get("unit")

    @property
    def states(self) -> dict:
        """Return (optional) states."""
        return self.data.get("states", {})

    @property
    def cc_specific(self) -> dict[str, Any]:
        """Return ccSpecific."""
        return self.data.get("ccSpecific", {})

    @property
    def value_change_options(self) -> list[str]:
        """Return valueChangeOptions."""
        return self.data.get("valueChangeOptions", [])

    @property
    def allow_manual_entry(self) -> bool | None:
        """Return allowManualEntry."""
        return self.data.get("allowManualEntry")

    @property
    def value_size(self) -> int | None:
        """Return valueSize."""
        return self.data.get("valueSize")

    @property
    def stateful(self) -> bool | None:
        """Return stateful."""
        return self.data.get("stateful")

    @property
    def secret(self) -> bool | None:
        """Return secret."""
        return self.data.get("secret")

    @cached_property
    def allowed(self) -> list[AllowedValue] | None:
        """Return allowed values.

        Each entry is either an `AllowedSingleValue` or an `AllowedRangeValue`;
        use ``isinstance`` to discriminate. Cached because parsing allocates
        new dataclass instances; the cache is invalidated by `update()` and `replace()`.
        """
        if (raw := self.data.get("allowed")) is None:
            return None
        return [
            (
                AllowedSingleValue.from_dict(cast("AllowedSingleValueDataType", entry))
                if "value" in entry
                else AllowedRangeValue.from_dict(entry)
            )
            for entry in raw
        ]

    @property
    def default(self) -> int | float | None:
        """Return default."""
        return self.data.get("default")

    @property
    def format(self) -> ConfigurationValueFormat | None:
        """Return format."""
        if (format_ := self.data.get("format")) is None:
            return None
        return ConfigurationValueFormat(format_)

    @property
    def no_bulk_support(self) -> bool | None:
        """Return noBulkSupport."""
        return self.data.get("noBulkSupport")

    @property
    def is_advanced(self) -> bool | None:
        """Return isAdvanced."""
        return self.data.get("isAdvanced")

    @property
    def requires_re_inclusion(self) -> bool | None:
        """Return requiresReInclusion."""
        return self.data.get("requiresReInclusion")

    @property
    def is_from_config(self) -> bool | None:
        """Return isFromConfig."""
        return self.data.get("isFromConfig")

    @property
    def purpose(self) -> str | None:
        """Return purpose."""
        return self.data.get("purpose")

    def update(self, data: MetaDataType) -> None:
        """Update data."""
        self.data.update(data)
        # Invalidate cached_property entries when their backing key changed.
        if "allowed" in data:
            self.__dict__.pop("allowed", None)

    def replace(self, data: MetaDataType) -> None:
        """Replace data."""
        self.data = cast(MetaDataType, dict(data))
        self.__dict__.pop("allowed", None)


class Value:
    """Represent a Z-Wave JS value."""

    def __init__(self, node: Node, data: ValueDataType) -> None:
        """Initialize value."""
        self.node = node
        self.data: ValueDataType = data.copy()
        # The value ID is the identity of the value. It never changes after
        # creation: the node only updates a value that it found by this ID.
        self._value_id = _get_value_id_str_from_dict(node, data)
        self._value: Any = None
        # Placeholder until metadata is received. readable and writeable are left
        # out on purpose so they read as unknown (None) rather than a real value.
        self._metadata = ValueMetadata(cast(MetaDataType, {"type": "unknown"}))
        self.update(data)

    def __repr__(self) -> str:
        """Return the representation."""
        return f"{type(self).__name__}(value_id={self.value_id!r})"

    def __hash__(self) -> int:
        """Return the hash."""
        return hash((self.node, self.value_id))

    def __eq__(self, other: object) -> bool:
        """Return whether this instance equals another."""
        if not isinstance(other, Value):
            return False
        return self.node == other.node and self.value_id == other.value_id

    @property
    def value_id(self) -> str:
        """Return value ID.

        The value ID is computed once at creation and update does not change it.
        """
        return self._value_id

    @property
    def metadata(self) -> ValueMetadata:
        """Return value metadata."""
        return self._metadata

    @property
    def value(self) -> Any | None:
        """Return value."""
        # Treat unknown values like they are None
        if self._value == VALUE_UNKNOWN:
            return None
        return self._value

    @property
    def command_class_name(self) -> str:
        """Return commandClassName."""
        return self.data["commandClassName"]

    @property
    def command_class(self) -> int:
        """Return commandClass."""
        return self.data["commandClass"]

    @property
    def cc_version(self) -> int | None:
        """Return commandClass version."""
        # Not known for values that were created from a value event
        return self.data.get("ccVersion")

    @property
    def endpoint(self) -> int | None:
        """Return endpoint."""
        return self.data.get("endpoint")

    @property
    def property_(self) -> int | str:
        """Return property.

        Note the underscore in the end of this property name.
        That's there to not confuse Python to think it's a property
        decorator.
        """
        return self.data["property"]

    @property
    def property_key(self) -> int | str | None:
        """Return propertyKey."""
        return self.data.get("propertyKey")

    @property
    def property_name(self) -> str | None:
        """Return propertyName."""
        return self.data.get("propertyName")

    @property
    def property_key_name(self) -> str | None:
        """Return propertyKeyName."""
        return self.data.get("propertyKeyName")

    def receive_event(self, event: Event) -> None:
        """Receive an event."""
        self.update(event.data["args"])

    def update(self, data: ValueDataType) -> None:
        """Update data."""
        self.data.update(data)
        self.data.pop("prevValue", None)
        if "newValue" in self.data:
            self.data["value"] = self.data.pop("newValue")

        if "metadata" in data:
            self._metadata.update(data["metadata"])

        self._update_value()

    def replace_metadata(self, metadata: MetaDataType) -> None:
        """Replace metadata."""
        self._metadata.replace(metadata)
        self._update_value()

    def _update_value(self) -> None:
        """Update value from data."""
        self._value = self.data.get("value")

        # Handle buffer dict and json string in value.
        if self._value is not None and self.metadata.type == "buffer":
            self._value = parse_buffer(self._value)


class ValueNotification(Value):
    """
    Model for a Value Notification message.

    https://zwave-js.github.io/zwave-js/#/api/node?id=quotvalue-notificationquot
    """

    # format is the same as a Value message, subclassed for easier identifying and
    # future use


class ConfigurationValueFormat(IntEnum):
    """Enum of all known configuration value formats."""

    # https://github.com/zwave-js/zwave-js/blob/b3c5c21c8624b6e233115301c1c4e520ce5d7a0e/packages/core/src/values/Metadata.ts#L177-L182
    SIGNED_INTEGER = 0
    UNSIGNED_INTEGER = 1
    ENUMERATED = 2
    BIT_FIELD = 3


class SupervisionResultDataType(TypedDict):
    """Represent a Supervision result data dict type."""

    # https://github.com/zwave-js/zwave-js/blob/b3c5c21c8624b6e233115301c1c4e520ce5d7a0e/packages/core/src/definitions/Supervision.ts#L12-L33
    status: int
    # Only included when status is 1 (working)
    remainingDuration: NotRequired[DurationDataType]


@dataclass(frozen=True)
class SupervisionResult:
    """Represent a Supervision result type."""

    data: SupervisionResultDataType = field(repr=False)
    status: SupervisionStatus = field(init=False)
    remaining_duration: Duration | None = field(init=False, default=None)

    def __post_init__(self) -> None:
        """Post initialization."""
        object.__setattr__(self, "status", SupervisionStatus(self.data["status"]))
        if remaining_duration := self.data.get("remainingDuration"):
            object.__setattr__(self, "remaining_duration", Duration(remaining_duration))

        if self.status == SupervisionStatus.WORKING ^ bool(
            self.remaining_duration is not None
        ):
            raise ValueError(
                "SupervisionStatus of WORKING requires a remaining duration, all "
                "other statuses don't include it"
            )


def parse_supervision_result(
    data: dict[str, Any] | None,
) -> SupervisionResult | None:
    """Return a parsed supervision result from a command response."""
    if not data or (result := data.get("result")) is None:
        return None
    return SupervisionResult(result)


class ConfigurationValue(Value):
    """Model for a Configuration Value."""

    @property
    def configuration_value_type(self) -> ConfigurationValueType:
        """Return configuration value type."""
        min_ = self.metadata.min
        max_ = self.metadata.max
        states = self.metadata.states
        allow_manual_entry = self.metadata.allow_manual_entry
        type_ = self.metadata.type

        if (max_ == 1 and min_ == 0 or type_ == ValueType.BOOLEAN) and not states:
            return ConfigurationValueType.BOOLEAN

        if (
            allow_manual_entry
            and not max_ == min_ == 0
            and not (max_ is None and min_ is None)
        ):
            return ConfigurationValueType.MANUAL_ENTRY

        if states:
            return ConfigurationValueType.ENUMERATED

        if (max_ is not None or min_ is not None) and not max_ == min_ == 0:
            return ConfigurationValueType.RANGE

        return ConfigurationValueType.UNDEFINED


class SetValueResultDataType(TypedDict):
    """Represent a setValue result data dict type."""

    # https://github.com/zwave-js/zwave-js/blob/b3c5c21c8624b6e233115301c1c4e520ce5d7a0e/packages/cc/src/lib/SetValueResult.ts#L27-L59
    status: int
    remainingDuration: NotRequired[DurationDataType]
    message: NotRequired[str]


@dataclass(frozen=True)
class SetValueResult:
    """Result from setValue command."""

    data: SetValueResultDataType = field(repr=False)
    status: SetValueStatus = field(init=False)
    remaining_duration: Duration | None = field(init=False)
    message: str | None = field(init=False)

    def __post_init__(self) -> None:
        """Post init."""
        object.__setattr__(self, "status", SetValueStatus(self.data["status"]))
        object.__setattr__(
            self,
            "remaining_duration",
            (
                Duration(duration_data)
                if (duration_data := self.data.get("remainingDuration"))
                else None
            ),
        )
        object.__setattr__(self, "message", self.data.get("message"))

    def __repr__(self) -> str:
        """Return the representation."""
        status = self.status.name.replace("_", " ").title()
        if self.status == SetValueStatus.WORKING:
            assert self.remaining_duration
            return f"{status} ({self.remaining_duration})"
        if self.status in (
            SetValueStatus.ENDPOINT_NOT_FOUND,
            SetValueStatus.INVALID_VALUE,
            SetValueStatus.NOT_IMPLEMENTED,
        ):
            assert self.message
            return f"{status}: {self.message}"
        return status


@dataclass
class SetConfigParameterResult:
    """Result of a set config parameter command."""

    status: CommandStatus
    result: SupervisionResult | SetValueResult | None = None
