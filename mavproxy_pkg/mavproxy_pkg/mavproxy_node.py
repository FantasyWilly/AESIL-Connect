#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
File    : mavproxy_node.py
Author  : FantasyWilly
Email   : bc697522h04@gmail.com
SPDX-License-Identifier: Apache-2.0

功能總覽:
    • 統一讀取 MAVLink 來源, UDP 輸出與重連參數
    • 透過 ROS2 timer 驅動共用轉發基底
    • 統一管理節點與連線資源

遵循:
    • Google Python Style Guide (含區段標題)
    • PEP 8 (行寬 ≤ 88, snake_case, 2 空行區段分隔)
"""

# ------------------------------------------------------------------------------------ #
# Import
# ------------------------------------------------------------------------------------ #
# 標準庫
import logging

# ROS2 Python API
import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node

# 專案模組
from mavproxy_pkg.base_mavproxy._base_mavproxy import MavProxy


# ------------------------------------------------------------------------------------ #
# MAVLink ROS2 節點
# ------------------------------------------------------------------------------------ #
class MavProxyNode(Node):
    """讀取 ROS2 參數, 透過 timer 驅動共用轉發基底"""

    # ---------------------------- 初始化元件與狀態 ---------------------------- #
    def __init__(self):
        super().__init__('mavproxy_node')
        self.proxy = None
        try:
            # --- 宣告來源, 輸出與重連參數 --- #
            defaults = {
                'source': '/dev/ttyACM0:57600',
                'outputs': ['udpout:127.0.0.1:14560'],
                'message_timeout': 5.0,
                'reconnect_interval': 2.0,
            }
            config = {
                name: self.declare_parameter(name, value).value
                for name, value in defaults.items()
            }
            
            # --- 建立轉發基底與週期收發 timer --- #
            self.proxy = MavProxy(config)
            self.proxy.open_outputs()
            self.create_timer(0.01, self.proxy.step)
        except Exception:
            self.destroy_node()
            raise

    # ---------------------------- 釋放節點與連線資源 ---------------------------- #
    def destroy_node(self):
        if self.proxy is not None:
            self.proxy.close()
        return super().destroy_node()


# ------------------------------------------------------------------------------------ #
# Entry Point
# ------------------------------------------------------------------------------------ #
def main(args=None):
    logging.basicConfig(
        level=logging.INFO, format='[%(levelname)s] %(message)s',
    )
    rclpy.init(args=args)
    node = None
    try:
        node = MavProxyNode()
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        if node is not None:
            node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()
