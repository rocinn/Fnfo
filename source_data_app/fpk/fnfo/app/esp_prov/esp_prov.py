#!/usr/bin/env python
#
# SPDX-FileCopyrightText: 2018-2025 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0
#
# Fnfo 内置精简版：仅保留 protocomm Security 1 会话建立（BLE fnfo-push
# 加密数据通道使用）。上游 tools/esp_prov.py 的 Wi-Fi 配网流程
# （扫描/下发/应用凭据/复位等）与命令行入口已移除，来源与窄补丁见 README.md。
# 本包路径由 ble_worker.py 在导入前加入 sys.path，prov/security/transport
# 才能作为顶层模块解析（上游依赖 IDF_PATH 环境变量，内置版已移除该兜底）。
import prov  # noqa: F401
import security  # noqa: F401
import transport  # noqa: F401

# Set this to true to allow exceptions to be thrown
config_throw_except = False


def on_except(err):
    if config_throw_except:
        raise RuntimeError(err)
    else:
        print(err)


async def establish_session(tp, sec):
    try:
        response = None
        while True:
            request = sec.security_session(response)
            if request is None:
                break
            response = await tp.send_data('prov-session', request)
            if (response is None):
                return False
        return True
    except RuntimeError as e:
        on_except(e)
        return None
