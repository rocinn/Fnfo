#!/usr/bin/env python3
"""UI_COLORS 归一化 / 保存 / 推送负载冒烟测试：python source_data_app/fpk/tools/test_ui_colors.py"""
import json, os, sys, tempfile

os.environ["BRIDGE_CONF"] = os.path.join(tempfile.gettempdir(), "fnfo-test-ui-colors.conf")
os.environ["UI_TYPE"] = "card"
os.environ["UI_COLORS"] = json.dumps({
    "card": {"head": "#FF8800"},
    "dash": {"bad": "#123456", "accent": "#22D3EE"},   # bad 键应被清洗
    "nope": {"bg": "#000000"},                          # 未知布局应被清洗
})

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "fnfo", "app"))
import bridge  # noqa: E402

# 启动加载：非法键/未知布局被清洗，合法项保留
assert bridge.UI_COLORS_CFG == {"card": {"head": "#FF8800"}, "dash": {"accent": "#22D3EE"}}, bridge.UI_COLORS_CFG

ok, err = bridge.set_ui_colors({"ui_type": "card", "colors": {"head": "#FF8800", "cpu": "#00AA44"}})
assert ok, err
# 全量替换仅作用于指定布局，其它布局保留
assert bridge.UI_COLORS_CFG == {"dash": {"accent": "#22D3EE"},
                                "card": {"head": "#FF8800", "cpu": "#00AA44"}}, bridge.UI_COLORS_CFG

ok, err = bridge.set_ui_colors({"ui_type": "card", "colors": {}})          # 重置该布局
assert ok and bridge.UI_COLORS_CFG == {"dash": {"accent": "#22D3EE"}}, bridge.UI_COLORS_CFG

ok, err = bridge.set_ui_colors({"ui_type": "card", "colors": {"cpu": "#1C9854"}})  # 等于默认 → 不落库
assert ok and bridge.UI_COLORS_CFG == {"dash": {"accent": "#22D3EE"}}, bridge.UI_COLORS_CFG

ok, err = bridge.set_ui_colors({"ui_type": "card", "colors": {"cpu": "#GGGGGG"}})  # 非法 hex → 拒绝
assert not ok and "颜色" in err

ok, err = bridge.set_ui_colors({"ui_type": "card", "colors": {"unknown": "#123456"}})  # 未知键 → 拒绝
assert not ok

ok, err = bridge.set_ui_colors({"reset_all": True})
assert ok and bridge.UI_COLORS_CFG == {}

bridge.set_ui_colors({"ui_type": "dash", "colors": {"accent": "#22D3EE"}})
bridge.UI_TYPE = "dash"                                                     # 当前布局有覆盖 → 携带 colors
d = bridge.push_payload(100, 200)
assert d["colors"] == {"accent": "#22D3EE"}, d
bridge.UI_TYPE = "card"                                                     # 当前布局无覆盖 → 不携带
d = bridge.push_payload(100, 200)
assert "colors" not in d, d

with open(os.environ["BRIDGE_CONF"], encoding="utf-8") as f:
    conf = f.read()
assert "UI_COLORS=" in conf, conf
print("UI_COLORS 冒烟测试全部通过")
