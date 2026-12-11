"""
Model for a Zwave Node's device config.

https://zwave-js.github.io/zwave-js/#/api/node?id=deviceconfig
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Literal, NotRequired, TypedDict, cast


class DeviceDeviceDataType(TypedDict):
    """Represent a device device data dict type."""

    productType: str | int
    productId: str | int


class DeviceDevice:
    """Model for a Zwave Node's device config's device."""

    def __init__(self, data: DeviceDeviceDataType) -> None:
        """Initialize."""
        self.data = data

    @property
    def product_type(self) -> str | int | None:
        """Return product type."""
        return self.data.get("productType")

    @property
    def product_id(self) -> str | int | None:
        """Return product id."""
        return self.data.get("productId")


class DeviceFirmwareVersionRangeDataType(TypedDict):
    """Represent a device firmware version range data dict type."""

    # https://github.com/zwave-js/zwave-js/blob/b3c5c21c8624b6e233115301c1c4e520ce5d7a0e/packages/config/src/devices/shared.ts#L1-L4
    min: str
    max: str


class DeviceFirmwareVersionRange:
    """Model for a Zwave Node's device config's firmware version range."""

    def __init__(self, data: DeviceFirmwareVersionRangeDataType) -> None:
        """Initialize."""
        self.data = data

    @property
    def min(self) -> str | None:
        """Return min version."""
        return self.data.get("min")

    @property
    def max(self) -> str | None:
        """Return max version."""
        return self.data.get("max")


class CommentDataType(TypedDict):
    """Represent a device config's comment data dict type."""

    # See PR for suggested meanings of each level:
    # https://github.com/zwave-js/zwave-js/pull/3947
    level: Literal["info", "warning", "error"]
    text: str


class DeviceMetadataDataType(TypedDict):
    """Represent a device metadata data dict type."""

    # https://github.com/zwave-js/zwave-js/blob/b3c5c21c8624b6e233115301c1c4e520ce5d7a0e/packages/config/src/devices/DeviceMetadata.ts#L104-L111
    wakeup: NotRequired[str]
    inclusion: NotRequired[str]
    exclusion: NotRequired[str]
    reset: NotRequired[str]
    manual: NotRequired[str]
    comments: NotRequired[CommentDataType | list[CommentDataType]]


class DeviceMetadata:
    """Model for a Zwave Node's device config's metadata."""

    def __init__(self, data: DeviceMetadataDataType) -> None:
        """Initialize."""
        self.data = data

    @property
    def wakeup(self) -> str | None:
        """Return wakeup instructions."""
        return self.data.get("wakeup")

    @property
    def inclusion(self) -> str | None:
        """Return inclusion instructions."""
        return self.data.get("inclusion")

    @property
    def exclusion(self) -> str | None:
        """Return exclusion instructions."""
        return self.data.get("exclusion")

    @property
    def reset(self) -> str | None:
        """Return reset instructions."""
        return self.data.get("reset")

    @property
    def manual(self) -> str | None:
        """Return manual instructions."""
        return self.data.get("manual")

    @property
    def comments(self) -> list[CommentDataType]:
        """Return list of comments about device."""
        comments = self.data.get("comments", [])
        if isinstance(comments, dict):
            return [comments]
        return comments


class DeviceConfigDataType(TypedDict):
    """Represent a device config data dict type."""

    # https://github.com/zwave-js/zwave-js/blob/b3c5c21c8624b6e233115301c1c4e520ce5d7a0e/packages/config/src/devices/DeviceConfig.ts#L884-L911
    filename: str
    isEmbedded: bool
    manufacturer: str
    manufacturerId: int
    label: str
    description: str
    devices: list[DeviceDeviceDataType]
    firmwareVersion: DeviceFirmwareVersionRangeDataType
    associations: NotRequired[dict[str, dict]]
    paramInformation: NotRequired[dict[str, dict]]
    # Not in current zwave-js device configs
    supportsZWavePlus: NotRequired[bool]
    proprietary: NotRequired[dict]
    compat: NotRequired[dict[str, Any]]
    metadata: NotRequired[DeviceMetadataDataType]


class DeviceConfig:
    """Model for a Zwave Node's device config."""

    def __init__(self, data: Mapping[str, Any]) -> None:
        """Initialize."""
        # A node without a device config file gives an empty dict, and every
        # property then reads as None or empty
        self.data = cast(DeviceConfigDataType, data)
        self._devices = [
            DeviceDevice(device) for device in self.data.get("devices", [])
        ]
        self._firmware_version = DeviceFirmwareVersionRange(
            self.data.get("firmwareVersion", {})
        )
        self._metadata = DeviceMetadata(self.data.get("metadata", {}))

    @property
    def filename(self) -> str | None:
        """Return config filename."""
        return self.data.get("filename")

    @property
    def manufacturer(self) -> str | None:
        """Return name of the manufacturer."""
        return self.data.get("manufacturer")

    @property
    def manufacturer_id(self) -> int | None:
        """Return manufacturer id (as defined in specs)."""
        return self.data.get("manufacturerId")

    @property
    def label(self) -> str | None:
        """Return short label for the device."""
        return self.data.get("label")

    @property
    def description(self) -> str | None:
        """Return longer description of the device, usually the full name."""
        return self.data.get("description")

    @property
    def devices(self) -> list[DeviceDevice]:
        """Return list of product type and product ID combinations."""
        return self._devices

    @property
    def firmware_version(self) -> DeviceFirmwareVersionRange:
        """Return firmware version range this config is valid for."""
        return self._firmware_version

    @property
    def associations(self) -> dict[str, dict]:
        """Return dict of association groups the device supports."""
        return self.data.get("associations", {})

    @property
    def param_information(self) -> dict[str, dict]:
        """Return dictionary of configuration parameters the device supports."""
        return self.data.get("paramInformation", {})

    @property
    def supports_zwave_plus(self) -> bool | None:
        """Return if the device complies with the Z-Wave+ standard."""
        return self.data.get("supportsZWavePlus")

    @property
    def proprietary(self) -> dict:
        """Return dictionary of settings for the proprietary CC."""
        return self.data.get("proprietary", {})

    @property
    def compat(self) -> dict[str, dict]:
        """Return compatibility flags."""
        return self.data.get("compat", {})

    @property
    def metadata(self) -> DeviceMetadata:
        """Return metadata."""
        return self._metadata

    @property
    def is_embedded(self) -> bool | None:
        """Return whether device config is embedded in zwave-js-server."""
        return self.data.get("isEmbedded")

    def to_dict(self) -> DeviceConfigDataType:
        """Return dict representation of device config."""
        return self.data.copy()
