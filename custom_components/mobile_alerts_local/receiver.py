"""Local HTTP receiver; no scanning or polling. SPDX-License-Identifier: GPL-2.0-only."""

import asyncio
from collections.abc import Callable
import time

import aiohttp
from aiohttp import web

from .const import CLOUD_URL, MAX_BODY
from .protocol import acknowledgement, decode, identify_action, valid_block
from .settings import Settings


class Receiver:
    def __init__(self, settings: Settings, on_upload: Callable, session: aiohttp.ClientSession):
        self.settings = settings
        self.on_upload = on_upload
        self.session = session
        self.allowed = set(settings.device_ids)
        self.runner = None
        self.worker = None
        self.queue = asyncio.Queue(maxsize=8)
        self.counters = dict(uploads=0, rejected_blocks=0, forward_failures=0, forward_dropped=0)
        self.bound_port = None

    async def start(self, host="0.0.0.0", port=None):
        app = web.Application(client_max_size=MAX_BODY)
        app.router.add_put("/gateway/put", self.upload)
        self.runner = web.AppRunner(app, access_log=None, shutdown_timeout=2)
        try:
            await self.runner.setup()
            site = web.TCPSite(self.runner, host, self.settings.port if port is None else port)
            await site.start()
            self.bound_port = self.runner.addresses[0][1]
            if self.settings.forward_to_cloud:
                self.worker = asyncio.create_task(self.forward(), name="ma-local-forward")
        except Exception:
            await self.close()
            raise

    async def close(self):
        if self.runner:
            await self.runner.cleanup()
            self.runner = None
        if self.worker:
            self.worker.cancel()
            try:
                await self.worker
            except asyncio.CancelledError:
                pass
            self.worker = None

    async def upload(self, request):
        # IP/MAC filtering is not cryptographic authentication. LAN only.
        if request.remote != self.settings.hub_ip:
            raise web.HTTPForbidden()
        header = request.headers.get("HTTP_IDENTIFY", "")
        action = identify_action(header, self.settings.hub_mac)
        if action is None:
            raise web.HTTPForbidden()
        body = await request.read()
        if action == "00":
            if len(body) != 15 or body[0] != 15 or body[5:11].hex() != self.settings.hub_mac:
                raise web.HTTPBadRequest()
        elif not body or len(body) % 64:
            raise web.HTTPBadRequest()
        now = time.time()
        rows = []
        has_valid_packet = action == "00"
        if action == "C0":
            for offset in range(0, len(body), 64):
                block = body[offset : offset + 64]
                has_valid_packet |= valid_block(block)
                row = decode(block, now, self.allowed)
                if row is None:
                    self.counters["rejected_blocks"] += 1
                else:
                    rows.append(row)
        if not has_valid_packet:
            raise web.HTTPBadRequest()
        self.counters["uploads"] += 1
        self.on_upload(rows, now)
        if self.settings.forward_to_cloud:
            try:
                self.queue.put_nowait((header, body))
            except asyncio.QueueFull:
                self.counters["forward_dropped"] += 1
        return web.Response(body=acknowledgement(int(now)), content_type="application/octet-stream")

    async def forward(self):
        while True:
            header, body = await self.queue.get()
            try:
                # Fixed opt-in destination; never use an incoming absolute proxy URL.
                async with self.session.put(
                    CLOUD_URL,
                    data=body,
                    headers={"HTTP_IDENTIFY": header, "Content-Type": "application/octet-stream"},
                    timeout=aiohttp.ClientTimeout(total=10),
                    allow_redirects=False,
                ) as response:
                    if response.status != 200:
                        self.counters["forward_failures"] += 1
            except (aiohttp.ClientError, TimeoutError):
                self.counters["forward_failures"] += 1
            finally:
                self.queue.task_done()
