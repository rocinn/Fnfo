# SPDX-FileCopyrightText: 2018-2022 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0
#
# 与上游 tools/esp_prov/proto/__init__.py 的唯一差异：不再依赖 IDF_PATH 环境变量，
# 改为从本目录加载随包内置的 *_pb2.py（来源与固定提交见 ../README.md）。
import importlib
import os
import sys

_here = os.path.dirname(os.path.abspath(__file__))
if _here not in sys.path:
    sys.path.append(_here)

constants_pb2      = importlib.import_module('constants_pb2')
sec0_pb2           = importlib.import_module('sec0_pb2')
sec1_pb2           = importlib.import_module('sec1_pb2')
sec2_pb2           = importlib.import_module('sec2_pb2')
session_pb2        = importlib.import_module('session_pb2')
