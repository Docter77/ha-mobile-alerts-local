import unittest

from tools.hub_proxy import build_proxy, mac_bytes, proxy_settings, validate_reply
from .fixtures import MAC


def config():
    data = bytearray(186)
    data[:2] = b"\0\3"
    data[2:8] = bytes.fromhex(MAC)
    data[8:10] = b"\0\xba"
    data[11:15] = bytes([192, 0, 2, 10])
    data[15] = 1
    data[28:49] = b"Example gateway".ljust(21, b"\0")
    data[49:114] = b"www.data199.com".ljust(65, b"\0")
    return bytes(data)


class GatewayTests(unittest.TestCase):
    def test_only_proxy_fields_change(self):
        before = config()
        after = build_proxy(before, bytes.fromhex(MAC), "192.0.2.20", 8090)
        self.assertEqual(len(after), 181)
        self.assertEqual(after[:2], b"\0\4")
        self.assertEqual(after[10:109], before[15:114])
        self.assertEqual(after[177:], before[182:])
        self.assertEqual(after[110:175].split(b"\0")[0], b"192.0.2.20")
        self.assertEqual(int.from_bytes(after[175:177], "big"), 8090)

    def test_restore_keeps_current_network_config(self):
        backup = config()
        current = bytearray(backup)
        current[15] = 0
        current[16:20] = bytes([192, 0, 2, 30])
        current[114] = 1
        result = build_proxy(current, bytes.fromhex(MAC), restore=backup)
        self.assertEqual(result[10:109], current[15:114])
        self.assertEqual(result[109:177], backup[114:182])

    def test_foreign_or_invalid_reply_rejected(self):
        for data, mac in ((b"", bytes.fromhex(MAC)), (config(), b"\0" * 6), (config()[:-1], bytes.fromhex(MAC))):
            with self.assertRaises(ValueError):
                validate_reply(data, mac)

    def test_invalid_proxy_and_port(self):
        for proxy, port in (("example.org", 8090), ("192.0.2.20", 80)):
            with self.assertRaises(ValueError):
                build_proxy(config(), bytes.fromhex(MAC), proxy, port)

    def test_mac_and_read_proxy(self):
        self.assertEqual(mac_bytes("02:00:00:00:00:01"), bytes.fromhex(MAC))
        self.assertEqual(proxy_settings(config()), (0, "", 0))
        with self.assertRaises(ValueError):
            mac_bytes("bad")
