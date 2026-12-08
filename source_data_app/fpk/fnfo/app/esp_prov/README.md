# app/esp_prov —— 乐鑫 ESP-IDF protocomm 客户端（随包内置，精简版）

来源：ESP-IDF 官方仓库 `release/v5.5` 分支固定提交
`a45de8ccca14543ede6e6342f1e16931a9c601ac`（2026-11-15），复制以下内容：

- `tools/esp_prov/{esp_prov.py,prov,security,transport,proto,utils}`
- `components/protocomm/python/{constants,sec0,sec1,sec2,session}_pb2.py`
- 仓库根目录 `LICENSE`（Apache-2.0，原文保留）

用途：仅作为 BLE 数据推送通道的加密客户端 —— Security 1 会话建立
（`esp_prov.establish_session`）+ 自定义端点加解密（`prov.custom_prov`），
配合 `transport.Transport_BLE` 连接固件的 `fnfo-push` protocomm 端点。
Fnfo 2.1.0 起移除 Wi-Fi 配网，上游的 Wi-Fi 配网流程与以下模块已删除：
`esp_prov.py` 配网 CLI、`prov/{wifi_prov,wifi_scan,wifi_ctrl}.py`、
`proto/wifi_*_pb2.py`、`transport/{transport_http,transport_console}.py`。

保留的窄补丁（不影响 Security 1 算法 / protobuf / 消息结构）：

1. `proto/__init__.py`：pb2 模块改为从本目录加载（上游依赖 `IDF_PATH` 环境变量）。
2. `transport/transport_ble.py`：`Transport_BLE.connect(devname, iface='hci0')`
   支持指定蓝牙适配器并透传给 Bleak。
3. `transport/ble_cli.py`：
   - 扫描与连接显式使用所选适配器（`adapter=self.iface`）；
   - 设备匹配同时接受 MAC 地址或广播名；
   - 广播缓存无服务 UUID 时不再 KeyError，回退 fallback 服务查找；
   - Windows 配对改为尽力而为：protocomm（ble_bonding=0）不维护配对键，
     配对被拒时继续裸连接访问（端点特征值无需链路加密）；
   - 2901 描述符读取失败不终止连接：跳出后由 `Transport_BLE` 使用调用方提供的
     nu_lookup 兜底并校验各端点特征值存在性；
   - `get_client()` 在缺少 bleak 时直接报错，不提供交互式兜底。

Security 1（X25519 + PoP + AES-CTR）算法代码保持原样。
