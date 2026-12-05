"""Bounded MA binary decoder, independent of Home Assistant.

Wire-format references and provenance are documented in NOTICE.md.
SPDX-License-Identifier: GPL-2.0-only
"""

from dataclasses import asdict, dataclass
import math
import re
import struct


@dataclass(frozen=True)
class Measurement:
    device_id: str
    timestamp: int
    sequence: int
    low_battery: bool
    temperature: float | None = None
    humidity: int | None = None
    rain_tips: int | None = None

    def as_dict(self):
        return asdict(self)


def decode_temperature(raw: int) -> float | None:
    """11-bit signed temperature; upper status bits can invalidate the value."""
    if raw & 0x3000:
        return None
    value = raw & 0x7FF
    value = (value - 0x800 if value > 1100 else value) / 10
    return value if -80 <= value <= 100 else None


def valid_block(block: bytes) -> bool:
    return len(block) == 64 and sum(block[:63]) & 0x7F == block[63]


def decode(block: bytes, now: float, allowed: set[str]) -> Measurement | None:
    """Only configured, supported, checksum-valid telegrams from the last day."""
    if not valid_block(block):
        return None
    device = block[6:12].hex()
    if device not in allowed:
        return None
    if (block[6], block[0], block[5]) not in ((3, 0xD2, 0x16), (8, 0xE1, 0x25)):
        return None
    stamp = int.from_bytes(block[1:5], "big")
    if not 0 <= now - stamp <= 86400:
        return None
    counter, raw_temp, raw_value = struct.unpack_from(">HHH", block, 12)
    humidity = None
    if block[6] == 3 and not raw_value & 0x80 and raw_value & 0x7F <= 100:
        humidity = raw_value & 0x7F
    return Measurement(
        device,
        stamp,
        counter & 0x3FFF,
        bool(counter & 0x8000),
        decode_temperature(raw_temp),
        humidity,
        raw_value if block[6] == 8 else None,
    )


def validate_cached(raw: object, allowed: set[str], now: float) -> Measurement | None:
    """Old rain readings are valid; cache age is never a dry-weather failure."""
    if not isinstance(raw, dict):
        return None
    try:
        row = Measurement(**raw)
    except (TypeError, ValueError):
        return None
    if not isinstance(row.device_id, str) or row.device_id not in allowed:
        return None
    if type(row.timestamp) is not int or not 0 < row.timestamp <= now:
        return None
    if type(row.sequence) is not int or not 0 <= row.sequence <= 0x3FFF:
        return None
    if type(row.low_battery) is not bool:
        return None
    if row.temperature is not None and (
        type(row.temperature) not in (int, float)
        or not math.isfinite(row.temperature)
        or not -80 <= row.temperature <= 100
    ):
        return None
    if row.humidity is not None and (type(row.humidity) is not int or not 0 <= row.humidity <= 100):
        return None
    if row.rain_tips is not None and (type(row.rain_tips) is not int or not 0 <= row.rain_tips <= 65535):
        return None
    if row.device_id.startswith("03") and row.rain_tips is not None:
        return None
    if row.device_id.startswith("08") and row.humidity is not None:
        return None
    return row


def identify_action(header: str, expected_mac: str) -> str | None:
    match = re.fullmatch(r"[0-9a-fA-F]{8}:([0-9a-fA-F]{12}):(00|C0)", header)
    return match[2] if match and match[1].lower() == expected_mac else None


def acknowledgement(now: int) -> bytes:
    return struct.pack(">I4xI4xII", 420, now, 0x1761D480, 15)
