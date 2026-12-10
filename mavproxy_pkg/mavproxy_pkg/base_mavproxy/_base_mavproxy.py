#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
File    : _base_mavproxy.py
Author  : FantasyWilly
Email   : bc697522h04@gmail.com
SPDX-License-Identifier: Apache-2.0

功能總覽:
    • 解析 serial 或 UDP 等 MAVLink 來源
    • 驗證 UDP 輸出端點與逾時重連設定

遵循:
    • Google Python Style Guide (含區段標題)
    • PEP 8 (行寬 ≤ 88, snake_case, 2 空行區段分隔)
"""

# ------------------------------------------------------------------------------------ #
# Import
# ------------------------------------------------------------------------------------ #
# 標準庫
import math


# ------------------------------------------------------------------------------------ #
# MAVLink 設定解析與驗證基底
# ------------------------------------------------------------------------------------ #
class BaseMavProxy:
    # ---------------------------- 初始化元件與狀態 ---------------------------- #
    def __init__(self, config: dict) -> None:

        # --- FCU 連線設定 --- #
        self.fcu_url, self.baudrate = self._parse_fcu_url(
            config.get("mav_source", "/dev/ttyACM0:57600")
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
        self.output_urls = self._parse_outputs(config.get("mav_outputs", []))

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
            raise ValueError("mav_source 必須為非空字串")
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
            raise ValueError("mav_outputs 必須為字串列表")
        urls = list(dict.fromkeys(outputs))

        if not urls or any(not url.startswith("udpout:") for url in urls):
            raise ValueError("mav_outputs 必須包含至少一個 udpout:IP:port")

        return urls
