"""Battery and hub connectivity. SPDX-License-Identifier: GPL-2.0-only."""

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.const import EntityCategory
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .entity import MeasurementEntity


async def async_setup_entry(hass, entry, async_add_entities):
    runtime = entry.runtime_data
    async_add_entities(
        [HubConnectivity(runtime)] + [LowBattery(runtime, device) for device in runtime.settings.device_ids]
    )


class LowBattery(MeasurementEntity, BinarySensorEntity):
    _attr_device_class = BinarySensorDeviceClass.BATTERY
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, runtime, device):
        super().__init__(runtime, device, "low_battery")

    @property
    def is_on(self):
        return self.measurement.low_battery if self.measurement else None


class HubConnectivity(CoordinatorEntity, BinarySensorEntity):
    _attr_has_entity_name = True
    _attr_translation_key = "hub_connected"
    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, runtime):
        super().__init__(runtime)
        self._attr_unique_id = f"{runtime.settings.hub_mac}_connected"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, runtime.settings.hub_mac)},
            name="Mobile Alerts Hub",
            manufacturer="Mobile Alerts",
            model="Local gateway",
        )

    @property
    def is_on(self):
        return self.coordinator.online
