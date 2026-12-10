"""Data model for a Z-Wave JS node."""

from __future__ import annotations

from typing import NotRequired, TypedDict

from ..device_class import DeviceClassDataType
from ..device_config import DeviceConfigDataType
from ..endpoint import EndpointDataType
from ..value import ValueDataType
from .endpoint_group import EndpointGroupDataType
from .statistics import NodeStatisticsDataType


class FoundNodeDataType(TypedDict):
    """Represent a found node data dict type."""

    nodeId: int
    deviceClass: DeviceClassDataType | None
    supportedCCs: NotRequired[list[int]]
    controlledCCs: NotRequired[list[int]]


class NodeBaseDataType(TypedDict):
    """Represent node data without the values and endpoints.

    This is the shape of `Node.data`: the node keeps its values and endpoints as
    objects instead of in its data dict.
    """

    nodeId: int
    index: int
    deviceClass: DeviceClassDataType | None
    status: int  # 0-4
    keepAwake: bool
    ready: bool
    interviewAttempts: int
    interviewStage: int | str | None
    statistics: NodeStatisticsDataType
    isControllerNode: bool
    protocol: int
    hasSUCReturnRoute: bool  # Schema 47+
    installerIcon: NotRequired[int]
    userIcon: NotRequired[int]
    name: NotRequired[str]
    location: NotRequired[str]
    zwavePlusVersion: NotRequired[int]
    zwavePlusNodeType: NotRequired[int]
    zwavePlusRoleType: NotRequired[int]
    isListening: NotRequired[bool]
    isFrequentListening: NotRequired[bool | str]
    isRouting: NotRequired[bool]
    maxDataRate: NotRequired[int]
    supportedDataRates: NotRequired[list[int]]
    isSecure: NotRequired[bool]
    supportsBeaming: NotRequired[bool]
    supportsSecurity: NotRequired[bool]
    protocolVersion: NotRequired[int]
    firmwareVersion: NotRequired[str]
    manufacturerId: NotRequired[int]
    productId: NotRequired[int]
    productType: NotRequired[int]
    deviceConfig: NotRequired[DeviceConfigDataType]
    deviceDatabaseUrl: NotRequired[str]
    label: NotRequired[str]
    endpointCountIsDynamic: NotRequired[bool]
    endpointsHaveIdenticalCapabilities: NotRequired[bool]
    individualEndpointCount: NotRequired[int]
    aggregatedEndpointCount: NotRequired[int]
    highestSecurityClass: NotRequired[int]
    lastSeen: NotRequired[str]
    defaultVolume: NotRequired[int | float | None]
    defaultTransitionDuration: NotRequired[int | float | None]
    sdkVersion: NotRequired[str | None]
    # Schema 47+ properties
    canSleep: NotRequired[bool]
    supportsWakeUpOnDemand: NotRequired[bool]
    hardwareVersion: NotRequired[int]
    manufacturer: NotRequired[str]
    dsk: NotRequired[str]
    # Schema 51+ properties
    endpointGroups: NotRequired[list[EndpointGroupDataType]]


class NodeDataType(NodeBaseDataType):
    """Represent a node data dict type."""

    endpoints: list[EndpointDataType]
    values: list[ValueDataType]
