"""Generated packets; no production captures or third-party fixtures."""

import struct
import time

TEMP_ID = "030000000001"
RAIN_ID = "080000000002"
MAC = "020000000001"
HEADER = f"80000001:{MAC}:C0"


def packet(device=TEMP_ID, stamp=None, temp=235, value=45, counter=1):
    block = bytearray(64)
    block[0] = 0xD2 if device.startswith("03") else 0xE1
    struct.pack_into(">I", block, 1, int(time.time()) - 1 if stamp is None else stamp)
    block[5] = 0x16 if device.startswith("03") else 0x25
    block[6:12] = bytes.fromhex(device)
    struct.pack_into(">HHH", block, 12, counter, temp, value)
    block[63] = sum(block[:63]) & 0x7F
    return bytes(block)


def settings(**overrides):
    return dict(hub_ip="127.0.0.1", hub_mac=MAC, device_ids=f"{TEMP_ID}, {RAIN_ID}", **overrides)
