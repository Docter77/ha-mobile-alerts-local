"""Validate settings without network calls. SPDX-License-Identifier: GPL-2.0-only."""

from dataclasses import dataclass
import ipaddress
import math
import re

from .const import DEFAULT_PORT, DEFAULT_RAIN_STEP, MODELS


@dataclass(frozen=True)
class Settings:
    hub_ip: str
    hub_mac: str
    device_ids: tuple[str, ...]
    port: int = DEFAULT_PORT
    rain_mm_per_tip: float = DEFAULT_RAIN_STEP
    forward_to_cloud: bool = False

    @classmethod
    def from_input(cls, data):
        host = str(ipaddress.IPv4Address(str(data["hub_ip"]).strip()))
        mac = re.sub(r"[:-]", "", str(data["hub_mac"]).strip()).lower()
        if not re.fullmatch(r"[0-9a-f]{12}", mac):
            raise ValueError("Invalid MAC")
        raw_ids = data["device_ids"]
        if not isinstance(raw_ids, str):
            raise ValueError("Expected comma-separated sensor IDs")
        ids = tuple(dict.fromkeys(x.lower() for x in re.split(r"[,;\s]+", raw_ids.strip()) if x))
        if not ids or len(ids) > 100 or any(not re.fullmatch(r"[0-9a-f]{12}", x) or x[:2] not in MODELS for x in ids):
            raise ValueError("Expected supported sensor IDs")
        raw_port = data.get("port", DEFAULT_PORT)
        if isinstance(raw_port, bool) or str(raw_port) != str(int(raw_port)):
            raise ValueError("Invalid port")
        port = int(raw_port)
        step = float(data.get("rain_mm_per_tip", DEFAULT_RAIN_STEP))
        cloud = data.get("forward_to_cloud", False)
        if not 1024 <= port <= 65535 or not math.isfinite(step) or not 0.001 <= step <= 10 or type(cloud) is not bool:
            raise ValueError("Invalid settings")
        return cls(host, mac, ids, port, step, cloud)

    def as_input(self):
        return {
            "hub_ip": self.hub_ip,
            "hub_mac": self.hub_mac,
            "device_ids": ", ".join(self.device_ids),
            "port": self.port,
            "rain_mm_per_tip": self.rain_mm_per_tip,
            "forward_to_cloud": self.forward_to_cloud,
        }
