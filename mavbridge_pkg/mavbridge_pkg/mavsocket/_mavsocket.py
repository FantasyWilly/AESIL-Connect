#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
File    : _mavsocket.py
Author  : FantasyWilly
Email   : bc697522h04@gmail.com
SPDX-License-Identifier: Apache-2.0

功能總覽:
    • 使用單一 pymavlink 連線雙向轉發 MAVLink 與 WebSocket binary 資料
    • 管理來源逾時, 重連與 WebSocket Client 生命週期
    • 每個 Client 使用有限佇列, 慢速 Client 不阻塞其他連線
"""

# ------------------------------------------------------------------------------------ #
# Import
# ------------------------------------------------------------------------------------ #
# 標準庫
import asyncio
import logging
import math
import time

# 第三方套件
from pymavlink import mavutil
from websockets.exceptions import ConnectionClosed
from websockets.legacy.server import serve


# ------------------------------------------------------------------------------------ #
# logger 設定
# ------------------------------------------------------------------------------------ #
log = logging.getLogger("MAVBridge")


# ------------------------------------------------------------------------------------ #
# MAVLink / WebSocket Socket 轉發實作
# ------------------------------------------------------------------------------------ #
class MavSocket:
    # ---------------------------- 初始化元件與狀態 ---------------------------- #
    def __init__(self, config: dict):
        self.source = config.get("source", "udpin:127.0.0.1:14560")
        if not isinstance(self.source, str) or not self.source.strip():
            raise ValueError("source 必須為非空字串")
        self.source = self.source.strip()
        self.source_options = {}
        if self.source.startswith("/dev/"):
            device, separator, rate = self.source.rpartition(":")
            baud = int(rate) if separator else 57600
            if baud <= 0:
                raise ValueError("baudrate 必須為正整數")
            self.source = device if separator else self.source
            self.source_options = {"baud": baud}
        # TCP 不在 pymavlink 內反覆重試, 由主迴圈安排下一次連線
        elif self.source.startswith("tcp:"):
            self.source_options = {"retries": 1}

        self.ws_host = config.get("ws_host", "0.0.0.0")
        self.ws_port = int(config.get("ws_port", 8765))
        self.client_queue_size = int(config.get("client_queue_size", 100))
        self.timeout = float(config.get("message_timeout", 5.0))
        self.retry_interval = float(config.get("reconnect_interval", 2.0))
        if not 1 <= self.ws_port <= 65535 or self.client_queue_size <= 0:
            raise ValueError("ws_port 或 client_queue_size 無效")
        if any(not math.isfinite(x) or x <= 0
               for x in (self.timeout, self.retry_interval)):
            raise ValueError("逾時與重試間隔必須為有限正數")
        self.link = None
        self.connected = False
        self.last_message = 0.0
        self.next_retry = 0.0
        self.clients = {}

    # ---------------------------- 來源連線與重連 ---------------------------- #
    def connect_source(self):
        try:
            self.link = mavutil.mavlink_connection(self.source, **self.source_options)
            self.last_message = time.monotonic()
            log.info("等待來源資料: %s", self.source)
        except Exception as exc:
            self.disconnect_source(exc)

    def disconnect_source(self, reason):
        log.warning("來源斷線: %s 稍後重試", reason)
        self.close()
        self.next_retry = time.monotonic() + self.retry_interval

    def close(self):
        if self.link is not None:
            try:
                self.link.close()
            except Exception as exc:
                log.warning("關閉來源失敗: %s", exc)
        self.link = None
        self.connected = False

    # ---------------------------- 來源資料送至 Clients ---------------------------- #
    def step(self):
        if self.link is None:
            if time.monotonic() >= self.next_retry:
                self.connect_source()
            return
        try:
            for _ in range(100):
                data = self.link.recv(4096)
                if not data:
                    break
                self.last_message = time.monotonic()
                if not self.connected:
                    self.connected = True
                    log.info("來源已連線: %s", self.source)
                # 不解碼或重組 MAVLink, 保留原本的 binary 串流協定
                for client, queue in list(self.clients.items()):
                    if queue.full():
                        self.clients.pop(client, None)
                        queue.get_nowait()
                        queue.put_nowait(None)  # 通知 writer 關閉慢速 Client
                    else:
                        queue.put_nowait(bytes(data))
            if time.monotonic() - self.last_message >= self.timeout:
                raise TimeoutError("來源資料逾時")
        except Exception as exc:
            self.disconnect_source(exc)

    # ---------------------------- Client 指令回傳來源 ---------------------------- #
    def write_source(self, data):
        # 斷線期間丟棄指令, 不排隊等待重新連線
        if not isinstance(data, bytes) or not data or not self.connected:
            return
        try:
            self.link.write(data)
        except Exception as exc:
            self.disconnect_source(exc)

    # ---------------------------- WebSocket Client 生命週期 ---------------------------- #
    async def send_client(self, client, queue):
        try:
            while True:
                data = await queue.get()
                if data is None:
                    await client.close(code=1013, reason="Client too slow")
                    return
                await asyncio.wait_for(client.send(data), timeout=1.0)
        except asyncio.TimeoutError:
            await client.close(code=1013, reason="Send timeout")
        except ConnectionClosed:
            pass

    async def handle_client(self, client):
        queue = asyncio.Queue(maxsize=self.client_queue_size)
        self.clients[client] = queue
        sender = asyncio.create_task(self.send_client(client, queue))
        log.info("WebSocket Client 已連線: %s", client.remote_address)
        try:
            async for data in client:
                self.write_source(data)
        except ConnectionClosed:
            pass
        finally:
            self.clients.pop(client, None)
            sender.cancel()
            await asyncio.gather(sender, return_exceptions=True)

    # ---------------------------- WebSocket Server 主迴圈 ---------------------------- #
    async def run(self, keep_running=lambda: True, spin_once=None):
        try:
            async with serve(
                self.handle_client, self.ws_host, self.ws_port,
                max_size=65536, max_queue=16, close_timeout=1,
            ):
                log.info("WebSocket Server: ws://%s:%s", self.ws_host, self.ws_port)
                while keep_running():
                    if spin_once is not None:
                        spin_once()
                    self.step()
                    await asyncio.sleep(0.01)
        finally:
            self.close()
