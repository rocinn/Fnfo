#!/usr/bin/env python3
"""EVA 唯一参考布局（uiType=eva，界面 5）桥端 / 持久化 / 固件接入冒烟测试。
用法: python source_data_app/fpk/tools/test_eva_layout.py"""
import ast
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
APP_DIR = ROOT / "source_data_app" / "fpk" / "fnfo" / "app"

EVA_DEFAULTS = {
    "bg": "#1B1028",
    "panel": "#2D1A44",
    "purple": "#9359E2",
    "lime": "#18C96B",
    "orange": "#F59216",
    "text": "#FFFFFF",
    "dim": "#422863",
}
EXPECTED_UI_TYPES = ("default", "card", "bars", "dash", "eva", "d1", "d2", "tiga")


def check(cond, msg):
    if not cond:
        raise AssertionError(msg)


def run_update_conf_twice(conf_dir: Path):
    helper = APP_DIR / "scripts" / "app_helper.sh"
    script = r"""
set -eu
TRIM_PKGETC="$1"
export TRIM_PKGETC
. "$2"
update_conf
update_conf
. "${TRIM_PKGETC}/bridge.conf"
printf 'UI=%s\nCOL=%s\n' "${UI_TYPE:-}" "${UI_COLORS:-}"
"""
    to_posix = lambda p: str(p).replace("\\", "/")
    proc = subprocess.run(
        ["bash", "-c", script, "bash", to_posix(conf_dir), to_posix(helper)],
        capture_output=True, text=True, encoding="utf-8", timeout=20,
    )
    check(proc.returncode == 0, f"update_conf 执行失败 rc={proc.returncode}: {proc.stderr}\n{proc.stdout}")
    lines = proc.stdout.strip().splitlines()
    out = {}
    for line in lines:
        k, _, v = line.partition("=")
        out[k] = v
    return out


def check_static_sources():
    # 两套固件都接入共享头文件和 eva 分派
    for rel in (
        "esp32_screen/esp32c3_mini_0.96tft/firmware/fnfo20/fnfo20.ino",
        "esp32_screen/esp32c3_mini_0.96tft/firmware/robot_card/robot_card.ino",
    ):
        src = (ROOT / rel).read_text(encoding="utf-8")
        check('#include "ui_eva01_reference.h"' in src, f"{rel} 未 include 共享头文件")
        check('uiType != "eva"' in src and 'uiType == "eva"' in src, f"{rel} 未接入 uiType=eva")

    # USB CDC 默认 RX 队列仅 256B，带 colors 的 JSON 行常超 256B 溢出丢尾；必须在 Serial.begin 前扩到 >=1400B
    for rel in (
        "esp32_screen/esp32c3_mini_0.96tft/firmware/fnfo20/fnfo20.ino",
        "esp32_screen/esp32c3_mini_0.96tft/firmware/robot_card/robot_card.ino",
    ):
        src = (ROOT / rel).read_text(encoding="utf-8")
        mrx = re.search(r"Serial\.setRxBufferSize\(\s*(\d+)\s*\)[\s\S]{0,300}?Serial\.begin\(115200\)", src)
        check(mrx is not None and int(mrx.group(1)) >= 1400, f"{rel} 未在 Serial.begin 前设置足够的 setRxBufferSize")
        check('Serial.setTxTimeoutMs(' in src and 'fnfo_crc32(' in src, f"{rel} 缺少 TX 超时保护或截图 CRC32 尾帧")

    ino20 = (ROOT / "esp32_screen/esp32c3_mini_0.96tft/firmware/fnfo20/fnfo20.ino").read_text(encoding="utf-8")
    mver = re.search(r'#define\s+FNFO_FW_VERSION\s+"([^"]+)"', ino20)
    check(mver and mver.group(1) == "2.3.15", f"fnfo20 固件版本应为 2.3.15，实际 {mver and mver.group(1)}")

    # 独立桥脚本与模拟器白名单
    for rel in (
        "source_data_app/bridge/fnos_bridge.py",
        "source_data_app/bridge/fnos_sim.py",
    ):
        tree = ast.parse((ROOT / rel).read_text(encoding="utf-8"))
        ui_types = None
        for node in tree.body:
            if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "UI_TYPES" for t in node.targets):
                ui_types = tuple(ast.literal_eval(node.value))
        check(ui_types == EXPECTED_UI_TYPES, f"{rel} UI_TYPES 应为 {EXPECTED_UI_TYPES}，实际 {ui_types}")

    manifest = (ROOT / "source_data_app/fpk/fnfo/manifest").read_text(encoding="utf-8")
    check(re.search(r"^version=2\.4\.9\s*$", manifest, re.M) is not None, "manifest 版本应为 2.4.9")
    cfg = (ROOT / "app/src/config.ts").read_text(encoding="utf-8")
    check("APP_VERSION = '2.4.9'" in cfg and "FW_VERSION = '2.3.15'" in cfg, "官网 config.ts 版本未同步")


def main():
    check_static_sources()

    tmp = tempfile.mkdtemp(prefix="fnfo_eva_test_")
    conf_path = os.path.join(tmp, "bridge.conf")
    old_env = {k: os.environ.get(k) for k in ("BRIDGE_CONF", "UI_TYPE", "UI_COLORS")}
    os.environ["BRIDGE_CONF"] = conf_path
    os.environ["UI_TYPE"] = "card"
    os.environ["UI_COLORS"] = ""
    sys.path.insert(0, str(APP_DIR))
    try:
        import bridge  # noqa: E402

        check(tuple(bridge.UI_TYPES) == EXPECTED_UI_TYPES, f"bridge.UI_TYPES 错误: {bridge.UI_TYPES}")
        check(bridge.UI_COLOR_DEFAULTS.get("eva") == EVA_DEFAULTS, f"eva 默认配色错误: {bridge.UI_COLOR_DEFAULTS.get('eva')}")

        # UI_TYPE 切换 + 持久化 + 推送负载
        check(bridge.set_ui_type("eva") is True, "set_ui_type('eva') 应成功")
        check(bridge.UI_TYPE == "eva", "切换后 UI_TYPE 应为 eva")
        conf_text = Path(conf_path).read_text(encoding="utf-8")
        check(re.search(r"^UI_TYPE=eva\s*$", conf_text, re.M) is not None, f"bridge.conf 未写入 UI_TYPE=eva:\n{conf_text}")
        check(bridge.set_ui_type("not-a-layout") is False and bridge.UI_TYPE == "eva", "非法布局不应改变当前布局")

        ok, err = bridge.set_ui_colors({"ui_type": "eva", "colors": {"purple": "#112233", "lime": "#abcdef"}})
        check(ok and err == "", f"eva 合法配色保存失败: {err}")
        expected_overrides = {"purple": "#112233", "lime": "#ABCDEF"}
        check(bridge.UI_COLORS_CFG == {"eva": expected_overrides}, f"UI_COLORS_CFG 错误: {bridge.UI_COLORS_CFG}")

        d = bridge.push_payload(100, 200)
        check(d["uiType"] == "eva" and d["colors"] == expected_overrides, f"eva 推送负载错误: {d}")

        # 默认值不落库、非法值拒绝
        ok, _ = bridge.set_ui_colors({"ui_type": "eva", "colors": dict(expected_overrides, panel="#2D1A44")})
        check(ok and "panel" not in bridge.UI_COLORS_CFG["eva"], "默认色 panel 不应落库")
        check(not bridge.set_ui_colors({"ui_type": "eva", "colors": {"purple": "#GGGGGG"}})[0], "非法 hex 应拒绝")
        check(not bridge.set_ui_colors({"ui_type": "eva", "colors": {"unknown": "#123456"}})[0], "未知键应拒绝")
        check(not bridge.set_ui_colors({"ui_type": "nope", "colors": {}})[0], "未知布局应拒绝")

        # 模拟从 conf 重新加载 UI_COLORS
        conf_text = Path(conf_path).read_text(encoding="utf-8")
        mcol = re.search(r"^UI_COLORS=(.*)$", conf_text, re.M)
        check(mcol is not None, "conf 缺少 UI_COLORS 行")
        col_line = mcol.group(1).strip()
        col_val = shlex.split(col_line)[0] if col_line.startswith(("'", '"')) else col_line
        os.environ["UI_COLORS"] = col_val
        check(bridge._load_ui_colors() == {"eva": expected_overrides}, "从 conf 重载 UI_COLORS 不一致")

        # 生命周期脚本 update_conf 不得把 UI_COLORS 洗掉（连续两次模拟 stop/start 重写）
        shell_conf_dir = Path(tmp) / "pkg-etc"
        shell_conf_dir.mkdir()
        raw_col = json.dumps({"eva": {"purple": "#112233"}}, separators=(",", ":"))
        (shell_conf_dir / "bridge.conf").write_text(
            "SERIAL_DEV=/dev/ttyACM0\nUI_TYPE=eva\nUI_COLORS=" + shlex.quote(raw_col) + "\n",
            encoding="utf-8",
        )
        after = run_update_conf_twice(shell_conf_dir)
        check(after.get("UI") == "eva", f"update_conf 丢失 UI_TYPE=eva: {after}")
        check(json.loads(after.get("COL") or "{}") == {"eva": {"purple": "#112233"}},
              f"update_conf 丢失 UI_COLORS: {after}")

        # 状态页静态 HTML/JS：第 5 个缩略图、序号 5、7 个配色标签
        bsrc = (APP_DIR / "bridge.py").read_text(encoding="utf-8")
        check(bsrc.count('data-value="eva"') == 1 and 'aria-label="布局 5"' in bsrc, "状态页缺少布局 5（eva）按钮")
        check(re.search(r'data-value="eva"[\s\S]{0,600}?<span class="ui-name">5</span>', bsrc) is not None,
              "布局 5 按钮下方序号应为 5")
        mnames = re.search(r"var UI_LAYOUT_NAMES\s*=\s*\{([^}]+)\}", bsrc)
        check(mnames and re.search(r'\beva\s*:\s*"5"', mnames.group(1)) is not None, "UI_LAYOUT_NAMES 缺 eva: '5'")
        mlabels = re.search(r"var UI_COLOR_LABELS\s*=\s*\{(.*?)\n\};", bsrc, re.S)
        check(mlabels is not None, "未找到 UI_COLOR_LABELS")
        meva_lbl = re.search(r"\beva\s*:\s*\{([^}]*)\}", mlabels.group(1))
        check(meva_lbl is not None, "UI_COLOR_LABELS 缺 eva")
        label_keys = re.findall(r"(\w+)\s*:", meva_lbl.group(1))
        check(set(label_keys) == set(EVA_DEFAULTS) and len(label_keys) == 7, f"eva 标签键不完整: {label_keys}")

        print("EVA 布局桥端 / 持久化 / 静态接入测试全部通过")
    finally:
        for k, v in old_env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
