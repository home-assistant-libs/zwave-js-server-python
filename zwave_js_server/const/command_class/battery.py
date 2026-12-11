"""Constants for the Battery CC."""

from __future__ import annotations

from .. import UnknownValueIntEnum


class BatteryReplacementStatus(UnknownValueIntEnum):
    """Enum with all (known/used) Z-Wave Battery Replacement Statuses."""

    # https://github.com/zwave-js/zwave-js/blob/b3c5c21c8624b6e233115301c1c4e520ce5d7a0e/packages/cc/src/lib/_Types.ts#L328-L332
    NO = 0
    SOON = 1
    NOW = 2
