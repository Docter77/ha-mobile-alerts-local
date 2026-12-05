"""UI setup and options; no hub writes. SPDX-License-Identifier: GPL-2.0-only."""

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.core import callback

from .const import DEFAULT_PORT, DEFAULT_RAIN_STEP, DOMAIN
from .settings import Settings


def schema(defaults):
    return vol.Schema(
        {
            vol.Required("hub_ip", default=defaults.get("hub_ip", "")): str,
            vol.Required("hub_mac", default=defaults.get("hub_mac", "")): str,
            vol.Required("device_ids", default=defaults.get("device_ids", "")): str,
            vol.Required("port", default=defaults.get("port", DEFAULT_PORT)): vol.All(
                vol.Coerce(int), vol.Range(min=1024, max=65535)
            ),
            vol.Required("rain_mm_per_tip", default=defaults.get("rain_mm_per_tip", DEFAULT_RAIN_STEP)): vol.All(
                vol.Coerce(float), vol.Range(min=0.001, max=10)
            ),
            vol.Required("forward_to_cloud", default=defaults.get("forward_to_cloud", False)): bool,
        }
    )


def conflict(hass, settings, exclude=None):
    for entry in hass.config_entries.async_entries(DOMAIN):
        if entry.entry_id == exclude:
            continue
        other = Settings.from_input({**entry.data, **entry.options})
        if other.hub_mac == settings.hub_mac:
            return "already_configured"
        if other.port == settings.port:
            return "port_in_use"
    return None


class MobileAlertsLocalConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input=None):
        errors = {}
        if user_input is not None:
            try:
                settings = Settings.from_input(user_input)
                await self.async_set_unique_id(settings.hub_mac)
                self._abort_if_unique_id_configured()
                if error := conflict(self.hass, settings):
                    errors["base"] = error
                else:
                    return self.async_create_entry(
                        title=f"Mobile Alerts {settings.hub_mac[-6:].upper()}",
                        data=settings.as_input(),
                    )
            except (ValueError, KeyError, TypeError, OverflowError):
                errors["base"] = "invalid_settings"
        return self.async_show_form(step_id="user", data_schema=schema(user_input or {}), errors=errors)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return OptionsFlow()


class OptionsFlow(config_entries.OptionsFlow):
    async def async_step_init(self, user_input=None):
        errors = {}
        defaults = {**self.config_entry.data, **self.config_entry.options}
        if user_input is not None:
            try:
                settings = Settings.from_input(user_input)
                # Identity changes require a separate entry, never reuse another hub's cache.
                if settings.hub_mac != self.config_entry.unique_id:
                    errors["base"] = "hub_identity_changed"
                elif error := conflict(self.hass, settings, self.config_entry.entry_id):
                    errors["base"] = error
                else:
                    return self.async_create_entry(title="", data=settings.as_input())
            except (ValueError, KeyError, TypeError, OverflowError):
                errors["base"] = "invalid_settings"
            defaults.update(user_input)
        return self.async_show_form(step_id="init", data_schema=schema(defaults), errors=errors)
