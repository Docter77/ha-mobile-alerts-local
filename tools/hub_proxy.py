"""Explicit, backed-up proxy configuration; no scan or reboot command.

Default invocation is read-only. SPDX-License-Identifier: GPL-2.0-only.
"""

import argparse
import ipaddress
import json
from pathlib import Path
import re
import socket
import struct
import time


def mac_bytes(value):
    value = re.sub(r"[:-]", "", value).lower()
    if not re.fullmatch(r"[0-9a-f]{12}", value):
        raise ValueError("Invalid MAC address")
    return bytes.fromhex(value)


def validate_reply(data, mac):
    if len(data) != 186 or data[:2] != b"\x00\x03" or data[2:8] != mac or data[8:10] != b"\x00\xba":
        raise ValueError("Unexpected gateway configuration reply")
    if data[15] not in (0, 1) or data[114] not in (0, 1):
        raise ValueError("Unsupported configuration flags")
    return data


def proxy_settings(data):
    return (data[114], data[115:180].split(b"\0", 1)[0].decode("ascii"), int.from_bytes(data[180:182], "big"))


def build_proxy(current, mac, proxy=None, port=8090, restore=None):
    validate_reply(current, mac)
    result = bytearray(struct.pack(">H6sH", 4, mac, 181) + current[15:])
    if restore is not None:
        validate_reply(restore, mac)
        result[109:177] = restore[114:182]
    else:
        address = str(ipaddress.IPv4Address(proxy)).encode("ascii")
        if not 1024 <= port <= 65535:
            raise ValueError("Receiver port must be 1024–65535")
        result[109] = 1
        result[110:175] = address.ljust(65, b"\0")
        struct.pack_into(">H", result, 175, port)
    return bytes(result)


def read_config(sock, host, mac):
    sock.sendto(struct.pack(">H6sH", 2, mac, 10), (host, 8003))
    deadline = time.monotonic() + 3
    while time.monotonic() < deadline:
        sock.settimeout(max(0.01, deadline - time.monotonic()))
        data, source = sock.recvfrom(1024)
        if source[0] == host:
            return validate_reply(data, mac)
    raise TimeoutError("Gateway did not reply")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hub", required=True, help="Current hub IPv4 address")
    parser.add_argument("--mac", required=True, help="Hub MAC from its label/router")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--proxy", help="Home Assistant LAN IPv4 address")
    group.add_argument("--restore", type=Path, help="Restore only proxy fields from this backup")
    parser.add_argument("--port", type=int, default=8090)
    parser.add_argument("--apply", action="store_true", help="Explicitly write the displayed change")
    parser.add_argument("--backup", type=Path, help="New private backup file (required with --apply)")
    args = parser.parse_args(argv)
    if args.apply and (not args.backup or not (args.proxy or args.restore)):
        parser.error("--apply requires --backup and either --proxy or --restore")
    host = str(ipaddress.IPv4Address(args.hub))
    mac = mac_bytes(args.mac)
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        current = read_config(sock, host, mac)
        print(json.dumps({"current_proxy": proxy_settings(current), "dhcp": bool(current[15])}))
        if not (args.proxy or args.restore):
            return
        proposed = build_proxy(current, mac, args.proxy, args.port, args.restore.read_bytes() if args.restore else None)
        expected = proposed[109:177]
        print(
            json.dumps(
                {
                    "proposed_proxy_enabled": bool(proposed[109]),
                    "proposed_proxy": proposed[110:175].split(b"\0", 1)[0].decode("ascii"),
                    "port": int.from_bytes(proposed[175:177], "big"),
                    "apply": args.apply,
                }
            )
        )
        if not args.apply:
            return
        # A new backup must be written successfully before any device write.
        with args.backup.open("xb") as backup:
            backup.write(current)
        args.backup.chmod(0o600)
        # Re-read immediately before writing; never overwrite a concurrent change.
        if read_config(sock, host, mac) != current:
            raise RuntimeError("Gateway configuration changed; nothing written")
        sock.sendto(proposed, (host, 8003))
        time.sleep(2)
        verified = read_config(sock, host, mac)
        if verified[114:182] != expected:
            raise RuntimeError("Proxy not confirmed. Inspect hub; do not blindly repeat the write")
        print("Proxy saved and read back. No hub reboot was sent. Verify real uploads.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, RuntimeError) as err:
        raise SystemExit(str(err)) from err
