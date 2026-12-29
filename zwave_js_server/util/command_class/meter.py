"""Meter Command Class specific utility functions for values."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, cast

from ...const import SET_VALUE_SUCCESS, CommandClass, SupervisionStatus
from ...const.command_class.meter import (
    CC_SPECIFIC_METER_TYPE,
    CC_SPECIFIC_SCALE,
    METER_TYPE_TO_SCALE_ENUM_MAP,
    RESET_METER_CC_API,
    RESET_METER_OPTION_RATE_TYPE,
    RESET_METER_OPTION_SCALE,
    RESET_METER_OPTION_TARGET_VALUE,
    RESET_METER_OPTION_TYPE,
    RESET_PROPERTY,
    MeterScaleType,
    MeterType,
)
from ...exceptions import (
    InvalidCommandClass,
    NotFoundError,
    SetValueFailed,
    UnknownValueData,
)
from ...model.endpoint import Endpoint
from ...model.value import SupervisionResult, Value


def get_meter_type(value: Value) -> MeterType:
    """Get the MeterType for a given value."""
    if value.command_class != CommandClass.METER:
        raise InvalidCommandClass(value, CommandClass.METER)
    try:
        return MeterType(value.metadata.cc_specific[CC_SPECIFIC_METER_TYPE])
    except ValueError:
        raise UnknownValueData(
            value, f"metadata.cc_specific.{CC_SPECIFIC_METER_TYPE}"
        ) from None


def get_meter_scale_type(value: Value) -> MeterScaleType:
    """Get the ScaleType for a given value."""
    meter_type = get_meter_type(value)
    scale_enum = METER_TYPE_TO_SCALE_ENUM_MAP[meter_type]
    try:
        return scale_enum(value.metadata.cc_specific[CC_SPECIFIC_SCALE])
    except ValueError:
        raise UnknownValueData(
            value, f"metadata.cc_specific.{CC_SPECIFIC_SCALE}"
        ) from None


@dataclass(frozen=True)
class MeterPropertyKey:
    """The parts of a Meter CC value's property key."""

    meter_type: int
    scale: int
    rate_type: int


def split_meter_property_key(property_key: int) -> MeterPropertyKey:
    """Split a Meter CC value's property key into its parts."""
    # https://github.com/zwave-js/zwave-js/blob/b3c5c21c8624b6e233115301c1c4e520ce5d7a0e/packages/cc/src/cc/MeterCC.ts#L150-L160
    return MeterPropertyKey(
        meter_type=property_key >> 16,
        scale=(property_key >> 8) & 0xFF,
        rate_type=property_key & 0xFF,
    )


def get_meter_reset_values(
    endpoint: Endpoint, meter_type: int | None = None
) -> list[Value]:
    """Return the values that reset a single meter on an endpoint.

    Only Meter CC version 6 has a reset value per meter. Pass a meter type to only
    get the reset values of that meter type.
    """
    reset_values: list[Value] = []
    for value in endpoint.get_command_class_values(CommandClass.METER).values():
        if value.property_ != RESET_PROPERTY or not isinstance(value.property_key, int):
            continue
        key_meter_type = split_meter_property_key(value.property_key).meter_type
        # Older drivers used other property keys for reset values, which don't
        # encode the meter type.
        if key_meter_type != value.metadata.cc_specific.get(CC_SPECIFIC_METER_TYPE):
            continue
        if meter_type is None or key_meter_type == meter_type:
            reset_values.append(value)
    return reset_values


async def async_reset_meters(
    endpoint: Endpoint,
    meter_type: int | None = None,
    target_value: int | None = None,
) -> None:
    """Reset the meters on an endpoint.

    With neither a meter type nor a target value, write the value that resets all
    meters of the endpoint, or else every single meter reset value. The driver
    refreshes the meter readings after such a write. When the endpoint has no reset
    values, call the Meter CC API reset method.

    With a meter type, reset only the meters of that type by writing their reset
    values. With a target value, call the Meter CC API reset method for each meter
    with the target value instead. The driver doesn't refresh the readings after a
    CC API call. Both need single meter reset values (Meter CC version 6): raise
    NotFoundError before sending anything when the endpoint has none (of the meter
    type).

    Raise SetValueFailed when writing a reset value fails or the device rejects a
    supervised reset, and NotFoundError when the endpoint doesn't support the
    Meter CC.
    """
    if meter_type is None and target_value is None:
        reset_all_value = next(
            (
                value
                for value in endpoint.get_command_class_values(
                    CommandClass.METER
                ).values()
                if value.property_ == RESET_PROPERTY and value.property_key is None
            ),
            None,
        )
        if reset_all_value is not None:
            await _async_write_reset_value(endpoint, reset_all_value)
            return
        if not (reset_values := get_meter_reset_values(endpoint)):
            await _async_invoke_reset(endpoint)
            return
    elif not (reset_values := get_meter_reset_values(endpoint, meter_type)):
        meter_type_text = "" if meter_type is None else f" of meter type {meter_type}"
        raise NotFoundError(
            f"No single meter reset value{meter_type_text} found on endpoint {endpoint}"
        )

    for value in reset_values:
        if target_value is None:
            await _async_write_reset_value(endpoint, value)
            continue
        key = split_meter_property_key(cast(int, value.property_key))
        await _async_invoke_reset(
            endpoint,
            {
                RESET_METER_OPTION_TYPE: key.meter_type,
                RESET_METER_OPTION_SCALE: key.scale,
                RESET_METER_OPTION_RATE_TYPE: key.rate_type,
                RESET_METER_OPTION_TARGET_VALUE: target_value,
            },
        )


async def _async_write_reset_value(endpoint: Endpoint, value: Value) -> None:
    """Write a Meter CC reset value and raise SetValueFailed on failure."""
    result = await endpoint.node.async_set_value(value, True)
    if result is not None and result.status not in SET_VALUE_SUCCESS:
        raise SetValueFailed(str(result))


async def _async_invoke_reset(endpoint: Endpoint, *args: dict[str, Any]) -> None:
    """Call the Meter CC API reset method and raise SetValueFailed on failure."""
    response = await endpoint.async_invoke_cc_api(
        CommandClass.METER, RESET_METER_CC_API, *args
    )
    # The driver returns a supervision result only when the reset is supervised
    if (
        response is not None
        and SupervisionResult(response).status == SupervisionStatus.FAIL
    ):
        raise SetValueFailed(f"The device rejected the meter reset on {endpoint}")
