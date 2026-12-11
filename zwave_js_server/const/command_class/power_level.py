"""Constants for the Power Level Command Class."""

from __future__ import annotations

from .. import UnknownValueIntEnum


class PowerLevelTestStatus(UnknownValueIntEnum):
    """Enum with all known power level test statuses."""

    # https://github.com/zwave-js/zwave-js/blob/b3c5c21c8624b6e233115301c1c4e520ce5d7a0e/packages/cc/src/lib/_Types.ts#L1215-L1219
    FAILED = 0
    SUCCESS = 1
    IN_PROGRESS = 2
