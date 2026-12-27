"""Provide a model for the Z-Wave JS controller's events."""

from __future__ import annotations

from typing import Literal, NotRequired, TypedDict

from ...const import InclusionState, InclusionStrategy, RemoveNodeReason
from ...event import BaseEventModel
from ..node.data_model import FoundNodeDataType, NodeDataType
from .inclusion_and_provisioning import InclusionGrantDataType
from .statistics import ControllerStatisticsDataType


class InclusionResultDataType(TypedDict):
    """Represent an inclusion result data dict type."""

    # https://github.com/zwave-js/zwave-js/blob/b3c5c21c8624b6e233115301c1c4e520ce5d7a0e/packages/zwave-js/src/lib/controller/Inclusion.ts#L6-L15
    lowSecurity: NotRequired[bool]
    # Only included when lowSecurity is true
    lowSecurityReason: NotRequired[int]


class BaseControllerEventModel(BaseEventModel):
    """Base model for a controller event."""

    source: Literal["controller"]


class ExclusionFailedEventModel(BaseControllerEventModel):
    """Model for `exclusion failed` event data."""

    event: Literal["exclusion failed"]


class ExclusionStartedEventModel(BaseControllerEventModel):
    """Model for `exclusion started` event data."""

    event: Literal["exclusion started"]


class ExclusionStoppedEventModel(BaseControllerEventModel):
    """Model for `exclusion stopped` event data."""

    event: Literal["exclusion stopped"]


class GrantSecurityClassesEventModel(BaseControllerEventModel):
    """Model for `grant security classes` event data."""

    event: Literal["grant security classes"]
    requested: InclusionGrantDataType


class RebuildRoutesDoneEventModel(BaseControllerEventModel):
    """Model for `rebuild routes done` event data."""

    event: Literal["rebuild routes done"]
    result: dict[str, str]


class RebuildRoutesProgressEventModel(BaseControllerEventModel):
    """Model for `rebuild routes progress` event data."""

    event: Literal["rebuild routes progress"]
    progress: dict[str, str]


class InclusionAbortedEventModel(BaseControllerEventModel):
    """Model for `inclusion aborted` event data."""

    event: Literal["inclusion aborted"]


class InclusionFailedEventModel(BaseControllerEventModel):
    """Model for `inclusion failed` event data."""

    event: Literal["inclusion failed"]


class InclusionStartedEventModel(BaseControllerEventModel):
    """Model for `inclusion started` event data."""

    event: Literal["inclusion started"]
    strategy: InclusionStrategy


class InclusionStateChangedEventModel(BaseControllerEventModel):
    """Model for `inclusion state changed` event data."""

    event: Literal["inclusion state changed"]
    state: InclusionState


class InclusionStoppedEventModel(BaseControllerEventModel):
    """Model for `inclusion stopped` event data."""

    event: Literal["inclusion stopped"]


class NodeAddedEventModel(BaseControllerEventModel):
    """Model for `node added` event data."""

    event: Literal["node added"]
    node: NodeDataType
    result: InclusionResultDataType


class NodeFoundEventModel(BaseControllerEventModel):
    """Model for `node found` event data."""

    event: Literal["node found"]
    node: FoundNodeDataType


class NodeRemovedEventModel(BaseControllerEventModel):
    """Model for `node removed` event data."""

    event: Literal["node removed"]
    node: NodeDataType
    reason: RemoveNodeReason


class NVMBackupAndConvertProgressEventModel(BaseControllerEventModel):
    """Base model for `nvm backup progress` and `nvm convert progress` event data."""

    bytesRead: int
    total: int


class NVMBackupProgressEventModel(NVMBackupAndConvertProgressEventModel):
    """Model for `nvm backup progress` event data."""

    event: Literal["nvm backup progress"]


class NVMConvertProgressEventModel(NVMBackupAndConvertProgressEventModel):
    """Model for `nvm convert progress` event data."""

    event: Literal["nvm convert progress"]


class NVMRestoreProgressEventModel(BaseControllerEventModel):
    """Model for `nvm restore progress` event data."""

    event: Literal["nvm restore progress"]
    bytesWritten: int
    total: int


class StatisticsUpdatedEventModel(BaseControllerEventModel):
    """Model for `statistics updated` event data."""

    event: Literal["statistics updated"]
    statistics: ControllerStatisticsDataType


class ValidateDSKAndEnterPINEventModel(BaseControllerEventModel):
    """Model for `validate dsk and enter pin` event data."""

    event: Literal["validate dsk and enter pin"]
    dsk: str


class IdentifyEventModel(BaseControllerEventModel):
    """Model for `identify` event data."""

    event: Literal["identify"]
    nodeId: int


class StatusChangedEventModel(BaseControllerEventModel):
    """Model for `status changed` event data."""

    event: Literal["status changed"]
    status: int


class NetworkFoundEventModel(BaseControllerEventModel):
    """Model for `network found` event data (schema 47+)."""

    event: Literal["network found"]
    homeId: int
    ownNodeId: int


class NetworkJoinedEventModel(BaseControllerEventModel):
    """Model for `network joined` event data (schema 47+)."""

    event: Literal["network joined"]


class NetworkLeftEventModel(BaseControllerEventModel):
    """Model for `network left` event data (schema 47+)."""

    event: Literal["network left"]


class JoiningNetworkFailedEventModel(BaseControllerEventModel):
    """Model for `joining network failed` event data (schema 47+)."""

    event: Literal["joining network failed"]


class LeavingNetworkFailedEventModel(BaseControllerEventModel):
    """Model for `leaving network failed` event data (schema 47+)."""

    event: Literal["leaving network failed"]


class JoiningNetworkShowDSKEventModel(BaseControllerEventModel):
    """Model for `joining network show dsk` event data (schema 47+)."""

    event: Literal["joining network show dsk"]
    dsk: str


class JoiningNetworkDoneEventModel(BaseControllerEventModel):
    """Model for `joining network done` event data (schema 47+)."""

    event: Literal["joining network done"]


CONTROLLER_EVENT_MODEL_MAP: dict[str, type[BaseControllerEventModel]] = {
    "exclusion failed": ExclusionFailedEventModel,
    "exclusion started": ExclusionStartedEventModel,
    "exclusion stopped": ExclusionStoppedEventModel,
    "grant security classes": GrantSecurityClassesEventModel,
    "joining network done": JoiningNetworkDoneEventModel,
    "joining network failed": JoiningNetworkFailedEventModel,
    "joining network show dsk": JoiningNetworkShowDSKEventModel,
    "leaving network failed": LeavingNetworkFailedEventModel,
    "network found": NetworkFoundEventModel,
    "network joined": NetworkJoinedEventModel,
    "network left": NetworkLeftEventModel,
    "rebuild routes done": RebuildRoutesDoneEventModel,
    "rebuild routes progress": RebuildRoutesProgressEventModel,
    "identify": IdentifyEventModel,
    "inclusion aborted": InclusionAbortedEventModel,
    "inclusion failed": InclusionFailedEventModel,
    "inclusion started": InclusionStartedEventModel,
    "inclusion state changed": InclusionStateChangedEventModel,
    "inclusion stopped": InclusionStoppedEventModel,
    "node added": NodeAddedEventModel,
    "node found": NodeFoundEventModel,
    "node removed": NodeRemovedEventModel,
    "nvm backup progress": NVMBackupProgressEventModel,
    "nvm convert progress": NVMConvertProgressEventModel,
    "nvm restore progress": NVMRestoreProgressEventModel,
    "statistics updated": StatisticsUpdatedEventModel,
    "status changed": StatusChangedEventModel,
    "validate dsk and enter pin": ValidateDSKAndEnterPINEventModel,
}
