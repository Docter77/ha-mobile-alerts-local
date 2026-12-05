"""Stable device/measurement identities. SPDX-License-Identifier: GPL-2.0-only."""

from datetime import datetime, UTC

from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, MODELS


class MeasurementEntity(CoordinatorEntity):
    _attr_has_entity_name = True

    def __init__(self, runtime, device_id, key):
        super().__init__(runtime)
        self.device_id = device_id
        self._attr_unique_id = f"{runtime.settings.hub_mac}_{device_id}_{key}"
        self._attr_translation_key = key
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, f"{runtime.settings.hub_mac}_{device_id}")},
            name=f"Mobile Alerts {device_id.upper()}",
            manufacturer="Mobile Alerts",
            model=MODELS[device_id[:2]],
            via_device_id=runtime.hub_device_id,
        )

    @property
    def measurement(self):
        return self.coordinator.rows.get(self.device_id)

    @property
    def available(self):
        return not self.coordinator.closed and self.measurement is not None

    @property
    def extra_state_attributes(self):
        row = self.measurement
        return {
            "measurement_time": datetime.fromtimestamp(row.timestamp, UTC).isoformat() if row else None,
            "reporting": "event_driven" if self.device_id.startswith("08") else "periodic",
            "hub_connected": self.coordinator.online,
        }
