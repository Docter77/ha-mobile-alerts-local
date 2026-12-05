"""Diagnostics without addresses, IDs, raw packets or household values."""


async def async_get_config_entry_diagnostics(hass, entry):
    runtime = entry.runtime_data
    return {
        "configured_sensors": len(runtime.settings.device_ids),
        "received_sensors": len(runtime.rows),
        "hub_connected": runtime.online,
        "forwarding_enabled": runtime.settings.forward_to_cloud,
        "cache_problem": runtime.cache_problem,
        "models": {prefix: sum(d.startswith(prefix) for d in runtime.settings.device_ids) for prefix in ("03", "08")},
        "counters": dict(runtime.receiver.counters),
    }
