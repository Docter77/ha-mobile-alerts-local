"""Per-entry push state and persistence. SPDX-License-Identifier: GPL-2.0-only."""

import logging
import time

from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.event import async_call_later
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator

from .const import DOMAIN, HUB_TIMEOUT
from .protocol import validate_cached
from .receiver import Receiver

_LOGGER = logging.getLogger(__name__)


class Runtime(DataUpdateCoordinator):
    def __init__(self, hass, entry, settings):
        super().__init__(hass, _LOGGER, name=DOMAIN, config_entry=entry)
        self.settings = settings
        self.rows = {}
        self.last_upload = None
        self.online = False
        self.closed = False
        self.expiry_cancel = None
        self.cache_problem = False
        self.hub_device_id = None
        self.store = Store(hass, 1, f"{DOMAIN}.{entry.entry_id}", private=True)
        self.receiver = Receiver(settings, self.accept, async_get_clientsession(hass))

    async def start(self):
        try:
            saved = await self.store.async_load()
        except Exception:  # A damaged cache must not prevent new real measurements.
            _LOGGER.warning("Cannot load local measurement cache; waiting for fresh telegrams")
            saved = None
            self.cache_problem = True
        if isinstance(saved, dict) and isinstance(saved.get("measurements"), list):
            for raw in saved["measurements"]:
                row = validate_cached(raw, set(self.settings.device_ids), time.time())
                if row is not None:
                    self.rows[row.device_id] = row
                else:
                    self.cache_problem = True
        elif saved is not None:
            self.cache_problem = True
        self.publish()
        await self.receiver.start()

    @callback
    def cache_data(self):
        return {"measurements": [row.as_dict() for row in self.rows.values()]}

    @callback
    def accept(self, rows, received_at):
        if self.closed:
            return
        changed = False
        for row in rows:
            old = self.rows.get(row.device_id)
            if old is None or row.timestamp > old.timestamp:
                self.rows[row.device_id] = row
                changed = True
        self.last_upload = received_at
        self.online = True
        if self.expiry_cancel:
            self.expiry_cancel()
        # One expiring deadline, not a periodic per-sensor check.
        self.expiry_cancel = async_call_later(self.hass, HUB_TIMEOUT, self.expire)
        if changed:
            self.store.async_delay_save(self.cache_data, 10)
        self.publish()

    @callback
    def expire(self, _now):
        self.expiry_cancel = None
        self.online = False
        self.publish()

    @callback
    def publish(self):
        self.async_set_updated_data(
            {
                "measurements": dict(self.rows),
                "hub_online": self.online,
                "last_upload": self.last_upload,
            }
        )

    async def _async_update_data(self):
        """A manual HA refresh reads memory; it never polls or wakes the hub."""
        return {"measurements": dict(self.rows), "hub_online": self.online, "last_upload": self.last_upload}

    async def close(self):
        self.closed = True
        if self.expiry_cancel:
            self.expiry_cancel()
            self.expiry_cancel = None
        await self.receiver.close()
        # Flush a delayed write on unload/stop; never invent an initial zero.
        if self.rows:
            await self.store.async_save(self.cache_data())
