# SPDX-FileCopyrightText: 2018-2022 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0
#

# Fnfo 内置精简版：仅保留 custom_prov（BLE fnfo-push 加密数据通道），
# Wi-Fi 配网相关模块（wifi_prov / wifi_scan / wifi_ctrl）已移除。
from .custom_prov import *  # noqa F403
