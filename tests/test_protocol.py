import unittest

from .fixtures import MAC, RAIN_ID, TEMP_ID, packet, settings
from .loader import load

p = load("protocol")
Settings = load("settings").Settings


class ProtocolTests(unittest.TestCase):
    def decode(self, data, now=200000):
        return p.decode(data, now, {TEMP_ID, RAIN_ID})

    def test_temperature_and_humidity(self):
        row = self.decode(packet(stamp=199999))
        self.assertEqual((row.temperature, row.humidity, row.sequence, row.low_battery), (23.5, 45, 1, False))

    def test_negative_temperature(self):
        self.assertEqual(self.decode(packet(stamp=199999, temp=0x800 - 145)).temperature, -14.5)

    def test_rain_is_hardware_counter(self):
        row = self.decode(packet(RAIN_ID, stamp=199999, value=911))
        self.assertEqual(row.rain_tips, 911)
        self.assertAlmostEqual(row.rain_tips * 0.258, 235.038)
        self.assertIsNone(row.humidity)

    def test_counter_and_low_battery(self):
        row = self.decode(packet(stamp=199999, counter=0xC03F))
        self.assertTrue(row.low_battery)
        self.assertEqual(row.sequence, 63)

    def test_invalid_channels_are_unknown_not_zero(self):
        row = self.decode(packet(stamp=199999, temp=0x3000, value=0x80))
        self.assertIsNone(row.temperature)
        self.assertIsNone(row.humidity)

    def test_bad_humidity(self):
        self.assertIsNone(self.decode(packet(stamp=199999, value=101)).humidity)

    def test_corruption_and_lengths(self):
        valid = packet(stamp=199999)
        for data in (b"", valid[:63], valid + b"x", bytes([0]) + valid[1:]):
            with self.subTest(length=len(data)):
                self.assertIsNone(self.decode(data))

    def test_unlisted_sensor(self):
        self.assertIsNone(self.decode(packet("030000000099", stamp=199999)))

    def test_wrong_model_layout(self):
        block = bytearray(packet(stamp=199999))
        block[5] = 0x25
        block[63] = sum(block[:63]) & 0x7F
        self.assertIsNone(self.decode(block))

    def test_future_and_old_upload_rejected(self):
        for stamp in (200001, 100000):
            self.assertIsNone(self.decode(packet(stamp=stamp)))

    def test_old_rain_cache_retained(self):
        row = self.decode(packet(RAIN_ID, stamp=199999, value=911))
        self.assertEqual(p.validate_cached(row.as_dict(), {RAIN_ID}, 99999999), row)

    def test_invalid_cache_fields_rejected(self):
        row = self.decode(packet(stamp=199999)).as_dict()
        for key, value in (
            ("timestamp", True),
            ("timestamp", 200001),
            ("temperature", float("nan")),
            ("humidity", 101),
            ("low_battery", "false"),
            ("sequence", -1),
            ("rain_tips", 1),
            ("extra", "secret"),
        ):
            with self.subTest(key=key, value=value):
                self.assertIsNone(p.validate_cached({**row, key: value}, {TEMP_ID}, 200000))

    def test_header_identity(self):
        self.assertEqual(p.identify_action(f"80000001:{MAC.upper()}:C0", MAC), "C0")
        self.assertIsNone(p.identify_action(f"80000001:{MAC}:C1", MAC))
        self.assertIsNone(p.identify_action(f"80000001:{MAC}:C0", "020000000002"))

    def test_ack_size(self):
        self.assertEqual(len(p.acknowledgement(200000)), 24)


class SettingsTests(unittest.TestCase):
    def test_normalization_and_roundtrip(self):
        data = settings()
        data["hub_mac"] = "02:00:00:00:00:01"
        data["device_ids"] += f";{TEMP_ID}"
        parsed = Settings.from_input(data)
        self.assertEqual(parsed.device_ids, (TEMP_ID, RAIN_ID))
        self.assertEqual(Settings.from_input(parsed.as_input()), parsed)
        self.assertFalse(parsed.forward_to_cloud)

    def test_reject_bad_config(self):
        for key, value in (
            ("hub_ip", "bad"),
            ("hub_mac", "a"),
            ("device_ids", ""),
            ("device_ids", "090000000001"),
            ("port", 80),
            ("port", 99999),
            ("rain_mm_per_tip", float("nan")),
            ("rain_mm_per_tip", 0),
            ("forward_to_cloud", "yes"),
        ):
            with self.subTest(key=key):
                with self.assertRaises((ValueError, KeyError, TypeError)):
                    Settings.from_input({**settings(), key: value})
