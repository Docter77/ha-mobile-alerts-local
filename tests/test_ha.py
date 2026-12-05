"""Run against real Home Assistant in an isolated temporary config directory.

No live config entries, hub traffic, device commands or production listeners.
"""

import importlib.util
import json
from pathlib import Path
import shutil
import tempfile
import time
import unittest
from unittest.mock import AsyncMock, patch

from .fixtures import HEADER, MAC, RAIN_ID, TEMP_ID, packet, settings
from .loader import ROOT

HAS_HA = importlib.util.find_spec("homeassistant") is not None


@unittest.skipUnless(HAS_HA, "Requires the Home Assistant test environment")
class HomeAssistantTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        from homeassistant import loader
        from homeassistant.config_entries import ConfigEntries
        from homeassistant.core import HomeAssistant

        self.tmp = tempfile.TemporaryDirectory(prefix="ma-test-config-")
        target = Path(self.tmp.name) / "custom_components" / "mobile_alerts_local"
        shutil.copytree(
            ROOT / "custom_components" / "mobile_alerts_local", target, ignore=shutil.ignore_patterns("__pycache__")
        )
        self.hass = HomeAssistant(self.tmp.name)
        self.hass.config.time_zone = "UTC"
        self.hass.config.skip_pip = True
        loader.async_setup(self.hass)
        from homeassistant.helpers import (
            area_registry,
            device_registry,
            entity_registry,
            floor_registry,
            label_registry,
            issue_registry,
            frame,
        )

        frame.async_setup(self.hass)
        device_registry.async_setup(self.hass)
        self.hass.config_entries = ConfigEntries(self.hass, {})
        await self.hass.config_entries.async_initialize()
        for registry in (
            floor_registry,
            area_registry,
            label_registry,
            device_registry,
            entity_registry,
            issue_registry,
        ):
            await registry.async_load(self.hass)
        from custom_components.mobile_alerts_local import receiver

        original_start = receiver.Receiver.start

        async def loopback_start(obj, *args, **kwargs):
            return await original_start(obj, "127.0.0.1", 0)

        self.receiver_patch = patch.object(receiver.Receiver, "start", loopback_start)
        self.receiver_patch.start()
        import aiohttp

        self.session = aiohttp.ClientSession()
        self.session_patch = patch(
            "custom_components.mobile_alerts_local.runtime.async_get_clientsession", return_value=self.session
        )
        self.session_patch.start()

    async def asyncTearDown(self):
        await self.hass.async_stop(force=True)
        self.receiver_patch.stop()
        self.session_patch.stop()
        await self.session.close()
        self.tmp.cleanup()

    async def create(self):
        from custom_components.mobile_alerts_local.const import DOMAIN

        result = await self.hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"}, data=settings())
        self.assertEqual(result["type"], "create_entry", result)
        await self.hass.async_block_till_done()
        entry = result["result"]
        self.assertEqual(entry.state.value, "loaded")
        return entry

    async def send(self, runtime, body):
        async with self.session.put(
            f"http://127.0.0.1:{runtime.receiver.bound_port}/gateway/put", data=body, headers={"HTTP_IDENTIFY": HEADER}
        ) as response:
            self.assertEqual(response.status, 200)
            await response.read()
        await self.hass.async_block_till_done()

    async def test_setup_push_real_entities_and_unload(self):
        entry = await self.create()
        runtime = entry.runtime_data
        self.assertIsNone(runtime.update_interval)
        await self.send(runtime, packet() + packet(RAIN_ID, value=911))
        states = self.hass.states.async_all()
        self.assertEqual(len(states), 10)
        self.assertTrue(any(x.state == "23.5" for x in states))
        self.assertTrue(any(x.state == "235.038" for x in states))
        self.assertTrue(any(x.state == "45" for x in states))
        self.assertTrue(await self.hass.config_entries.async_unload(entry.entry_id))
        self.assertIsNone(runtime.receiver.runner)

    async def test_duplicate_and_older_telegram_do_not_advance_measurement(self):
        entry = await self.create()
        runtime = entry.runtime_data
        stamp = int(time.time()) - 10
        await self.send(runtime, packet(stamp=stamp, temp=230))
        await self.send(runtime, packet(stamp=stamp, temp=250))
        await self.send(runtime, packet(stamp=stamp - 1, temp=270))
        self.assertEqual(runtime.rows[TEMP_ID].temperature, 23)
        self.assertEqual(runtime.rows[TEMP_ID].timestamp, stamp)

    async def test_unload_reload_retains_rain_and_timestamp(self):
        entry = await self.create()
        stamp = int(time.time()) - 100
        await self.send(entry.runtime_data, packet(RAIN_ID, stamp=stamp, value=911))
        self.assertTrue(await self.hass.config_entries.async_reload(entry.entry_id))
        await self.hass.async_block_till_done()
        self.assertEqual(entry.runtime_data.rows[RAIN_ID].rain_tips, 911)
        self.assertEqual(entry.runtime_data.rows[RAIN_ID].timestamp, stamp)
        self.assertFalse(entry.runtime_data.online)

    async def test_dry_spell_and_hub_timeout_keep_rain(self):
        from custom_components.mobile_alerts_local.protocol import Measurement
        from custom_components.mobile_alerts_local.sensor import LocalSensor

        entry = await self.create()
        runtime = entry.runtime_data
        old = int(time.time()) - 30 * 86400
        runtime.rows[RAIN_ID] = Measurement(RAIN_ID, old, 1, False, 4.3, None, 911)
        runtime.expire(None)
        sensor = LocalSensor(runtime, RAIN_ID, "rain_total")
        self.assertTrue(sensor.available)
        self.assertEqual(sensor.native_value, 235.038)
        self.assertEqual(runtime.rows[RAIN_ID].timestamp, old)
        await self.hass.config_entries.async_reload(entry.entry_id)
        self.assertEqual(entry.runtime_data.rows[RAIN_ID].timestamp, old)

    async def test_corrupt_cache_does_not_prevent_reception(self):
        from custom_components.mobile_alerts_local.runtime import Runtime
        from homeassistant.config_entries import ConfigEntry
        from custom_components.mobile_alerts_local.settings import Settings

        entry = ConfigEntry(
            domain="mobile_alerts_local",
            title="Test",
            data=settings(),
            options={},
            version=1,
            minor_version=1,
            source="user",
            unique_id=MAC,
            discovery_keys={},
            subentries_data=[],
        )
        runtime = Runtime(self.hass, entry, Settings.from_input(settings()))
        with patch.object(runtime.store, "async_load", AsyncMock(side_effect=ValueError("corrupt"))):
            await runtime.start()
        try:
            self.assertTrue(runtime.cache_problem)
            await self.send(runtime, packet())
            self.assertIn(TEMP_ID, runtime.rows)
        finally:
            await runtime.close()

    async def test_options_change_ip_and_reload(self):
        entry = await self.create()
        old = entry.runtime_data
        result = await self.hass.config_entries.options.async_init(entry.entry_id)
        self.assertEqual(result["type"], "form")
        result = await self.hass.config_entries.options.async_configure(
            result["flow_id"], user_input={**settings(), "hub_ip": "127.0.0.2"}
        )
        self.assertEqual(result["type"], "create_entry")
        await self.hass.async_block_till_done()
        self.assertTrue(old.closed)
        self.assertEqual(entry.runtime_data.settings.hub_ip, "127.0.0.2")

    async def test_flow_invalid_duplicate_and_conflicting_port(self):
        from custom_components.mobile_alerts_local.const import DOMAIN

        entry = await self.create()
        for data, kind, error in (
            (settings(), "abort", "already_configured"),
            ({**settings(), "hub_mac": "020000000099"}, "form", "port_in_use"),
            ({**settings(), "device_ids": "bad"}, "form", "invalid_settings"),
        ):
            result = await self.hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"}, data=data)
            self.assertEqual(result["type"], kind)
            self.assertEqual(result.get("reason", result.get("errors", {}).get("base")), error)
        flow = await self.hass.config_entries.options.async_init(entry.entry_id)
        result = await self.hass.config_entries.options.async_configure(
            flow["flow_id"], user_input={**settings(), "hub_mac": "020000000099"}
        )
        self.assertEqual(result["errors"]["base"], "hub_identity_changed")

    async def test_diagnostics_contain_no_identifiers_or_measurements(self):
        from custom_components.mobile_alerts_local.diagnostics import async_get_config_entry_diagnostics

        entry = await self.create()
        await self.send(entry.runtime_data, packet())
        output = json.dumps(await async_get_config_entry_diagnostics(self.hass, entry))
        for private in (MAC, TEMP_ID, RAIN_ID, "127.0.0.1", "23.5", "timestamp"):
            self.assertNotIn(private, output)

    async def test_manual_refresh_is_cache_only(self):
        entry = await self.create()
        await self.send(entry.runtime_data, packet())
        before = dict(entry.runtime_data.rows)
        uploads = entry.runtime_data.receiver.counters["uploads"]
        await entry.runtime_data.async_request_refresh()
        self.assertEqual(entry.runtime_data.rows, before)
        self.assertEqual(entry.runtime_data.receiver.counters["uploads"], uploads)

    async def test_two_hubs_are_independent(self):
        from custom_components.mobile_alerts_local.const import DOMAIN

        first = await self.create()
        second = await self.hass.config_entries.flow.async_init(
            DOMAIN,
            context={"source": "user"},
            data={**settings(), "hub_mac": "020000000099", "port": 8091},
        )
        self.assertEqual(second["type"], "create_entry")
        await self.hass.async_block_till_done()
        other = second["result"]
        self.assertEqual(other.state.value, "loaded")
        await self.send(first.runtime_data, packet())
        self.assertIn(TEMP_ID, first.runtime_data.rows)
        self.assertEqual(other.runtime_data.rows, {})
        self.assertNotEqual(first.runtime_data.receiver.bound_port, other.runtime_data.receiver.bound_port)
        await self.hass.config_entries.async_unload(first.entry_id)
        self.assertIsNotNone(other.runtime_data.receiver.runner)
