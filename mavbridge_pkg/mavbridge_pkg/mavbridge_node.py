#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
File    : mavbridge_node.py
Author  : FantasyWilly
Email   : bc697522h04@gmail.com
SPDX-License-Identifier: Apache-2.0

功能總覽:
    • 依 bridge_type 選擇轉發實作並讀取 ROS2 參數
    • 在同一個 asyncio 迴圈處理 ROS2 與雙向轉發
    • 管理節點與連線資源
"""

# ------------------------------------------------------------------------------------ #
# Import
# ------------------------------------------------------------------------------------ #
import asyncio
import logging

import rclpy
from rclpy.node import Node
from rclpy.executors import ExternalShutdownException

# ---------------------------- 選擇轉發類型 ---------------------------- #
def bridge_class(bridge_type: str):
    """依 bridge_type 載入對應實作；新增類型時在此擴充。"""
    if bridge_type == 'socket':
        from mavbridge_pkg.mavsocket._mavsocket import MavSocket
        return MavSocket
    raise ValueError(f"不支援的 bridge_type: {bridge_type!r}，目前支援 socket")


# ------------------------------------------------------------------------------------ #
# MAVBridge ROS2 節點
# ------------------------------------------------------------------------------------ #
class MavBridgeNode(Node):
    def __init__(self):
        super().__init__('mavbridge_node')
        self.bridge = None
        try:
            bridge_type = self.declare_parameter('bridge_type', 'socket').value
            implementation = bridge_class(bridge_type)
            defaults = {
                'source': 'udpin:127.0.0.1:14560',
                'ws_host': '0.0.0.0',
                'ws_port': 8765,
                'client_queue_size': 100,
                'message_timeout': 5.0,
                'reconnect_interval': 2.0,
            }
            config = {
                name: self.declare_parameter(name, value).value
                for name, value in defaults.items()
            }
            self.bridge = implementation(config)
        except Exception:
            self.destroy_node()
            raise

    def destroy_node(self):
        if self.bridge is not None:
            self.bridge.close()
        return super().destroy_node()


# ------------------------------------------------------------------------------------ #
# Entry Point
# ------------------------------------------------------------------------------------ #
def main(args=None):
    logging.basicConfig(level=logging.INFO, format='[%(levelname)s] %(message)s')
    rclpy.init(args=args)
    node = None
    try:
        node = MavBridgeNode()
        asyncio.run(node.bridge.run(
            keep_running=rclpy.ok,
            spin_once=lambda: rclpy.spin_once(node, timeout_sec=0),
        ))
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        if node is not None:
            node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()
