#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
File    : _base_mavproxy.py
Author  : FantasyWilly
Email   : bc697522h04@gmail.com
SPDX-License-Identifier: Apache-2.0

功能總覽:
    • 解析 serial 或 UDP 等 MAVLink 來源
    • 共用 FCU 與 UDP Client 的雙向封包轉發
    • 管理飛控心跳, 逾時重連與連線資源釋放

遵循:
    • Google Python Style Guide (含區段標題)
    • PEP 8 (行寬 ≤ 88, snake_case, 2 空行區段分隔)
"""

# ------------------------------------------------------------------------------------ #
# Import
# ------------------------------------------------------------------------------------ #
# 標準庫
import logging
import math
import time

# 第三方套件
from pymavlink import mavutil


# ------------------------------------------------------------------------------------ #
# logger 設定
# ------------------------------------------------------------------------------------ #
log = logging.getLogger("MAVProxy")

# ------------------------------------------------------------------------------------ #
# MAVLink 共用轉發基底
# ------------------------------------------------------------------------------------ #
class MavProxy:
    # ---------------------------- 初始化元件與狀態 ---------------------------- #
    def __init__(self, config: dict) -> None:

        # --- FCU 連線設定 --- #
        self.fcu_url, self.baudrate = self._parse_fcu_url(
            config.get("source", "/dev/ttyACM0:57600")
        )

        # --- 逾時與重連設定 --- #
        self.timeout = self._validate_interval(
            config.get("message_timeout", 5.0),
            "message_timeout",
        )
        self.retry_interval = self._validate_interval(
            config.get("reconnect_interval", 2.0),
            "reconnect_interval",
        )

        # --- 輸出端點設定 --- #
        self.output_urls = self._parse_outputs(config.get("outputs", []))

        # --- 連線物件 --- #
        self.fcu = None
        self.outputs = {}

        # --- 生命週期狀態 --- #
        self.connected = False
        self.last_message = 0.0
        self.next_retry = 0.0

    # ---------------------------- 建立雙向 UDP 輸出 ---------------------------- #
    def open_outputs(self):
        for url in self.output_urls:
            if url in self.outputs:
                continue
            self.outputs[url] = mavutil.mavlink_connection(url)

    # ---------------------------- 建立飛控連線 ---------------------------- #
    def connect_fcu(self):
        try:
            self.fcu = mavutil.mavlink_connection(
                self.fcu_url, baud=self.baudrate,
                source_system=250, source_component=190,
            )
            self.last_message = time.monotonic()
            log.info("等待飛控心跳: %s", self.fcu_url)
        except Exception as exc:
            self.disconnect_fcu(exc)

    # ---------------------------- 斷線與重試排程 ---------------------------- #
    def disconnect_fcu(self, reason):
        log.warning("FCU 未連線: %s, 稍後重試", reason)
        if self.fcu is not None:
            try:
                self.fcu.close()
            except Exception as exc:
                log.warning("關閉 FCU 失敗: %s", exc)
        self.fcu = None
        self.connected = False
        self.next_retry = time.monotonic() + self.retry_interval

    # ---------------------------- 廣播飛控封包 ---------------------------- #
    def broadcast(self, data):
        for url, link in self.outputs.items():
            try:
                link.write(data)
            except Exception as exc:
                log.warning("UDP output %s 發送失敗: %s", url, exc)

    # ---------------------------- 飛控訊息接收與逾時檢查 ---------------------------- #
    def poll_fcu(self):
        try:
            for _ in range(100):
                msg = self.fcu.recv_msg()
                if msg is None:
                    break
                if msg.get_type() == "BAD_DATA":
                    continue
                if not self.connected:
                    if (msg.get_type() != "HEARTBEAT" or
                            msg.autopilot == mavutil.mavlink.MAV_AUTOPILOT_INVALID):
                        continue
                    self.connected = True
                    log.info("FCU 已連線: %s", self.fcu_url)
                    for url in self.outputs:
                        log.info("UDP output: %s", url)
                self.last_message = time.monotonic()
                self.broadcast(msg.get_msgbuf())
            if time.monotonic() - self.last_message >= self.timeout:
                raise TimeoutError("等待心跳或飛控訊息逾時")
        except Exception as exc:
            self.disconnect_fcu(exc)

    # ---------------------------- 接收 Client 回傳指令 ---------------------------- #
    def poll_outputs(self):
        """從各 output 的同一個 socket 讀取回傳指令"""
        for url, link in self.outputs.items():
            for _ in range(100):
                try:
                    msg = link.recv_msg()
                except Exception as exc:
                    log.warning("UDP output %s 接收失敗: %s", url, exc)
                    break
                if msg is None:
                    break
                if msg.get_type() == "BAD_DATA" or not self.connected:
                    continue
                try:
                    self.fcu.write(msg.get_msgbuf())
                except Exception as exc:
                    self.disconnect_fcu(exc)
                    break

    # ---------------------------- 釋放連線資源 ---------------------------- #
    def close(self):
        for link in [self.fcu, *self.outputs.values()]:
            if link is not None:
                try:
                    link.close()
                except Exception as exc:
                    log.warning("關閉連線失敗: %s", exc)
        self.fcu = None
        self.connected = False
        self.outputs.clear()

    # ---------------------------- 單輪收發 ---------------------------- #
    def step(self):
        self.poll_outputs()
        if self.fcu is None and time.monotonic() >= self.next_retry:
            self.connect_fcu()
        if self.fcu is not None:
            self.poll_fcu()

    # ---------------------------- 獨立收發迴圈 ---------------------------- #
    def run(self):
        try:
            self.open_outputs()
            while True:
                self.step()
                time.sleep(0.01)
        finally:
            self.close()


    # ---------------------------- 解析 FCU 連線設定 ---------------------------- #
    @staticmethod
    def _parse_fcu_url(url: str) -> tuple[str, int]:
        """
        解析 Serial 裝置與傳輸速率, 或保留網路連線字串

        Args:
            url: MAVLink 連線字串

        Returns:
            FCU 連線字串與傳輸速率
        """
        if not isinstance(url, str) or not url.strip():
            raise ValueError("source 必須為非空字串")
        url = url.strip()
        baudrate = 57600

        if url.startswith("/dev/") and ":" in url:
            url, baudrate = url.rsplit(":", 1)

        try:
            baudrate = int(baudrate)
        except (TypeError, ValueError) as exc:
            raise ValueError("baudrate 必須為正整數") from exc

        if baudrate <= 0:
            raise ValueError("baudrate 必須為正整數")

        return url, baudrate


    # ---------------------------- 驗證時間間隔 ---------------------------- #
    @staticmethod
    def _validate_interval(value: float, name: str) -> float:
        """
        驗證時間間隔是否為有限正數

        Args:
            value: 時間間隔
            name: 參數名稱

        Returns:
            驗證後的時間間隔
        """
        value = float(value)

        if not math.isfinite(value) or value <= 0:
            raise ValueError(f"{name} 必須為有限正數")

        return value


    # ---------------------------- 解析輸出端點 ---------------------------- #
    @staticmethod
    def _parse_outputs(outputs: list[str]) -> list[str]:
        """
        去除重複輸出端點並驗證連線格式

        Args:
            outputs: MAVLink 輸出端點列表

        Returns:
            去除重複後的輸出端點列表
        """
        if not isinstance(outputs, (list, tuple)) or not all(
            isinstance(url, str) for url in outputs
        ):
            raise ValueError("outputs 必須為字串列表")
        urls = list(dict.fromkeys(outputs))

        if not urls or any(not url.startswith("udpout:") for url in urls):
            raise ValueError("outputs 必須包含至少一個 udpout:IP:port")

        return urls
