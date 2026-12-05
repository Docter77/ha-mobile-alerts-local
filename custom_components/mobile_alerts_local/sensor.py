"""Measurement sensors. SPDX-License-Identifier: GPL-2.0-only."""

from datetime import UTC, datetime

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.const import EntityCategory, PERCENTAGE, UnitOfPrecipitationDepth, UnitOfTemperature

from .entity import MeasurementEntity

DESCRIPTIONS = {
    "temperature": (SensorDeviceClass.TEMPERATURE, UnitOfTemperature.CELSIUS, SensorStateClass.MEASUREMENT),
    "humidity": (SensorDeviceClass.HUMIDITY, PERCENTAGE, SensorStateClass.MEASUREMENT),
    "rain_total": (
        SensorDeviceClass.PRECIPITATION,
        UnitOfPrecipitationDepth.MILLIMETERS,
        SensorStateClass.TOTAL_INCREASING,
    ),
    "rain_tips": (None, None, SensorStateClass.TOTAL_INCREASING),
    "last_measurement": (SensorDeviceClass.TIMESTAMP, None, None),
}


async def async_setup_entry(hass, entry, async_add_entities):
    runtime = entry.runtime_data
    entities = []
    for device in runtime.settings.device_ids:
        keys = ["temperature", "last_measurement"]
        keys += ["humidity"] if device.startswith("03") else ["rain_total", "rain_tips"]
        entities.extend(LocalSensor(runtime, device, key) for key in keys)
    async_add_entities(entities)


class LocalSensor(MeasurementEntity, SensorEntity):
    def __init__(self, runtime, device, key):
        super().__init__(runtime, device, key)
        self.key = key
        self._attr_device_class, self._attr_native_unit_of_measurement, self._attr_state_class = DESCRIPTIONS[key]
        if key in ("last_measurement", "rain_tips"):
            self._attr_entity_category = EntityCategory.DIAGNOSTIC

    @property
    def native_value(self):
        row = self.measurement
        if row is None:
            return None
        if self.key == "last_measurement":
            return datetime.fromtimestamp(row.timestamp, UTC)
        if self.key == "rain_total":
            return (
                round(row.rain_tips * self.coordinator.settings.rain_mm_per_tip, 6)
                if row.rain_tips is not None
                else None
            )
        return getattr(row, self.key)
