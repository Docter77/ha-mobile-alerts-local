"""Mobile Alerts Local. SPDX-License-Identifier: GPL-2.0-only."""

from homeassistant.const import EVENT_HOMEASSISTANT_STOP, Platform
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers import device_registry

from .const import DOMAIN
from .runtime import Runtime
from .settings import Settings

PLATFORMS = [Platform.SENSOR, Platform.BINARY_SENSOR]


async def async_setup_entry(hass, entry):
    settings = Settings.from_input({**entry.data, **entry.options})
    runtime = Runtime(hass, entry, settings)
    try:
        await runtime.start()
    except OSError as err:
        await runtime.close()
        raise ConfigEntryNotReady("Local receiver port unavailable") from err
    entry.runtime_data = runtime
    hub = device_registry.async_get(hass).async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={(DOMAIN, settings.hub_mac)},
        name="Mobile Alerts Hub",
        manufacturer="Mobile Alerts",
        model="Local gateway",
    )
    runtime.hub_device_id = hub.id
    try:
        await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    except Exception:
        await runtime.close()
        raise

    async def on_stop(_event):
        await runtime.close()

    entry.async_on_unload(hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STOP, on_stop))
    entry.async_on_unload(entry.add_update_listener(async_update_options))
    return True


async def async_unload_entry(hass, entry):
    if not await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        return False
    await entry.runtime_data.close()
    return True


async def async_update_options(hass, entry):
    await hass.config_entries.async_reload(entry.entry_id)


async def async_remove_entry(hass, entry):
    from homeassistant.helpers.storage import Store

    await Store(hass, 1, f"{DOMAIN}.{entry.entry_id}", private=True).async_remove()
