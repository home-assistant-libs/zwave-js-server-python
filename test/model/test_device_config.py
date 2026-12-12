"""Test the device config model."""

from zwave_js_server.model.device_config import DeviceConfig, DeviceConfigDataType


def test_device_config_without_optional_fields() -> None:
    """Test a device config that only contains the fields that are always present."""
    # Every key here is required in DeviceConfigDataType; associations,
    # paramInformation, supportsZWavePlus, proprietary, compat and metadata are
    # optional and left out
    data: DeviceConfigDataType = {
        "filename": "/usr/src/app/node_modules/@zwave-js/config/config/devices/0x0086/zw100.json",
        "isEmbedded": True,
        "manufacturer": "AEON Labs",
        "manufacturerId": 134,
        "label": "ZW100",
        "description": "Multisensor 6",
        "devices": [{"productType": 2, "productId": 100}],
        "firmwareVersion": {"min": "0.0", "max": "255.255"},
    }
    device_config = DeviceConfig(data=data)

    assert device_config.label == "ZW100"
    assert device_config.devices[0].product_id == 100
    assert device_config.firmware_version.max == "255.255"
    assert device_config.associations == {}
    assert device_config.param_information == {}
    assert device_config.supports_zwave_plus is None
    assert device_config.proprietary == {}
    assert device_config.compat == {}
    assert device_config.metadata.wakeup is None
    assert device_config.metadata.inclusion is None
    assert device_config.metadata.exclusion is None
    assert device_config.metadata.reset is None
    assert device_config.metadata.manual is None
    assert device_config.metadata.comments == []
