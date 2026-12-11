"""Constants for the Barrier Operator CC."""

from __future__ import annotations

from enum import IntEnum

SIGNALING_STATE_PROPERTY = "signalingState"


class BarrierEventSignalingSubsystemState(IntEnum):
    """Enum with all (known/used) Z-Wave Barrier Event Signaling Subsystem States."""

    # https://github.com/zwave-js/zwave-js/blob/b3c5c21c8624b6e233115301c1c4e520ce5d7a0e/packages/cc/src/lib/_Types.ts#L306-L309
    OFF = 0
    ON = 255


class BarrierState(IntEnum):
    """Enum with all (known/used) Z-Wave Barrier States."""

    # https://github.com/zwave-js/zwave-js/blob/b3c5c21c8624b6e233115301c1c4e520ce5d7a0e/packages/cc/src/lib/_Types.ts#L293-L299
    CLOSED = 0
    CLOSING = 252
    STOPPED = 253
    OPENING = 254
    OPEN = 255
