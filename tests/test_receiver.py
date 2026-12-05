import asyncio
import unittest
from unittest.mock import patch

import aiohttp
from aiohttp import web

from .fixtures import HEADER, MAC, packet, settings
from .loader import load

r = load("receiver")
Settings = load("settings").Settings


class ReceiverTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.uploads = []
        self.session = aiohttp.ClientSession()
        self.receiver = r.Receiver(
            Settings.from_input(settings()), lambda rows, ts: self.uploads.append((rows, ts)), self.session
        )
        await self.receiver.start("127.0.0.1", 0)
        self.url = f"http://127.0.0.1:{self.receiver.bound_port}/gateway/put"

    async def asyncTearDown(self):
        await self.receiver.close()
        await self.session.close()

    async def send(self, body, header=HEADER):
        async with self.session.put(self.url, data=body, headers={"HTTP_IDENTIFY": header}) as response:
            return response.status, await response.read()

    async def test_real_http_receive(self):
        status, body = await self.send(packet())
        self.assertEqual((status, len(body)), (200, 24))
        self.assertEqual(self.uploads[0][0][0].temperature, 23.5)
        self.assertIsNone(self.receiver.worker)

    async def test_boot_packet(self):
        body = bytearray(15)
        body[0] = 15
        body[5:11] = bytes.fromhex(MAC)
        self.assertEqual((await self.send(body, HEADER[:-2] + "00"))[0], 200)
        self.assertEqual(self.uploads[0][0], [])

    async def test_bad_identity_and_body(self):
        for body, header, status in (
            (packet(), "bad", 403),
            (b"x", HEADER, 400),
            (b"", HEADER, 400),
            (b"x" * 64, HEADER, 400),
            (b"x" * 15, HEADER[:-2] + "00", 400),
        ):
            self.assertEqual((await self.send(body, header))[0], status)
        self.assertEqual(self.uploads, [])

    async def test_wrong_source_ip(self):
        self.receiver.settings = Settings.from_input({**settings(), "hub_ip": "192.0.2.1"})
        self.assertEqual((await self.send(packet()))[0], 403)

    async def test_body_limit(self):
        self.assertEqual((await self.send(b"x" * 65537))[0], 413)

    async def test_mixed_good_bad_packets(self):
        status, _ = await self.send(b"x" * 64 + packet())
        self.assertEqual(status, 200)
        self.assertEqual(len(self.uploads[0][0]), 1)
        self.assertEqual(self.receiver.counters["rejected_blocks"], 1)

    async def test_absolute_proxy_target_cannot_change_destination(self):
        reader, writer = await asyncio.open_connection("127.0.0.1", self.receiver.bound_port)
        body = packet()
        writer.write(
            (
                f"PUT http://example.invalid/gateway/put HTTP/1.1\r\nHost: example.invalid\r\nHTTP_IDENTIFY: {HEADER}\r\nContent-Length: 64\r\nConnection: close\r\n\r\n"
            ).encode()
            + body
        )
        await writer.drain()
        reply = await reader.read()
        writer.close()
        await writer.wait_closed()
        self.assertIn(b"200 OK", reply)
        self.assertEqual(len(self.uploads), 1)

    async def test_port_released_on_close(self):
        port = self.receiver.bound_port
        await self.receiver.close()
        await self.receiver.start("127.0.0.1", port)

    async def test_port_conflict_cleanup(self):
        other = r.Receiver(self.receiver.settings, lambda *_: None, self.session)
        with self.assertRaises(OSError):
            await other.start("127.0.0.1", self.receiver.bound_port)
        self.assertIsNone(other.runner)

    async def test_optional_forward_and_failure_do_not_block(self):
        received = []

        async def handler(request):
            received.append(await request.read())
            return web.Response(status=500)

        app = web.Application()
        app.router.add_put("/gateway/put", handler)
        runner = web.AppRunner(app)
        await runner.setup()
        await web.TCPSite(runner, "127.0.0.1", 0).start()
        await self.receiver.close()
        self.receiver.settings = Settings.from_input(settings(forward_to_cloud=True))
        with patch.object(r, "CLOUD_URL", f"http://127.0.0.1:{runner.addresses[0][1]}/gateway/put"):
            try:
                await self.receiver.start("127.0.0.1", 0)
                self.url = f"http://127.0.0.1:{self.receiver.bound_port}/gateway/put"
                body = packet()
                self.assertEqual((await self.send(body))[0], 200)
                await asyncio.wait_for(self.receiver.queue.join(), 3)
                self.assertEqual(received, [body])
                self.assertEqual(self.receiver.counters["forward_failures"], 1)
            finally:
                await self.receiver.close()
                await runner.cleanup()
