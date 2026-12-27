#!/usr/bin/env python3
"""D1 / D2 小电视主题布局（uiType=d1 界面 6、d2 界面 7）桥端 / 持久化 / 固件与状态页静态接入测试。
用法: python source_data_app/fpk/tools/test_d_layout.py"""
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
FW_DIR = ROOT / "esp32_screen" / "esp32c3_mini_0.96tft" / "firmware"

D1_DEFAULTS = {
    "bg": "#071C29", "panel": "#0E2C40", "cyan": "#23ADE5", "label": "#7CD6F7",
    "text": "#F7FBFF", "dim": "#16435C",
}
D2_DEFAULTS = {
    "bg": "#1A0D17", "panel": "#33172B", "pink": "#FB7299", "cyan": "#23ADE5",
    "label": "#F3B8CB", "text": "#FFF8FA", "track": "#3D2138",
}
EXPECTED_UI_TYPES = ("default", "card", "bars", "dash", "eva", "d1", "d2", "tiga")


def check(cond, msg):
    if not cond:
        raise AssertionError(msg)


def run_update_conf_twice(conf_dir: Path):
    helper = APP_DIR / "scripts" / "app_helper.sh"
    script = (
        "set -eu\n"
        'TRIM_PKGETC="$1"\n'
        "export TRIM_PKGETC\n"
        '. "$2"\n'
        "update_conf\n"
        "update_conf\n"
        '. "${TRIM_PKGETC}/bridge.conf"\n'
        "printf 'UI=%s\\nCOL=%s\\n' \"${UI_TYPE:-}\" \"${UI_COLORS:-}\"\n"
    )
    to_posix = lambda p: str(p).replace("\\", "/")
    proc = subprocess.run(
        ["bash", "-c", script, "bash", to_posix(conf_dir), to_posix(helper)],
        capture_output=True, text=True, encoding="utf-8", timeout=20,
    )
    check(proc.returncode == 0, f"update_conf 执行失败 rc={proc.returncode}: {proc.stderr}\n{proc.stdout}")
    out = {}
    for line in proc.stdout.strip().splitlines():
        k, _, v = line.partition("=")
        out[k] = v
    return out


def check_static_sources():
    for rel in (
        "esp32_screen/esp32c3_mini_0.96tft/firmware/fnfo20/fnfo20.ino",
        "esp32_screen/esp32c3_mini_0.96tft/firmware/robot_card/robot_card.ino",
    ):
        src = (ROOT / rel).read_text(encoding="utf-8")
        for hdr in ("ui_d1_tv.h", "ui_d2_tv.h"):
            check(f'#include "{hdr}"' in src, f"{rel} 未 include {hdr}")
        for u in ("d1", "d2"):
            check(f'uiType != "{u}"' in src and f'uiType == "{u}"' in src, f"{rel} 未接入 uiType={u}")
        mrx = re.search(r"Serial\.setRxBufferSize\(\s*(\d+)\s*\)[\s\S]{0,300}?Serial\.begin\(115200\)", src)
        check(mrx is not None and int(mrx.group(1)) >= 1400, f"{rel} 未预置足够 RX 队列")

    # 头文件镜像逐字节等于规范源
    for name in ("ui_d1_tv.h", "ui_d2_tv.h"):
        canon = (FW_DIR / "fnfo20" / name).read_bytes()
        for mirror in (FW_DIR / "robot_card" / name, ROOT / "d_tv_preview" / "firmware" / name):
            check(mirror.is_file() and mirror.read_bytes() == canon, f"头文件镜像不一致: {mirror}")

    build_sh = (ROOT / "esp32_screen/esp32c3_mini_0.96tft/tools/firmware/build.sh").read_text(encoding="utf-8")
    check("ui_d1_tv.h" in build_sh and "ui_d2_tv.h" in build_sh, "build.sh 未复制 D1/D2 头文件")

    ino20 = (FW_DIR / "fnfo20" / "fnfo20.ino").read_text(encoding="utf-8")
    mver = re.search(r'#define\s+FNFO_FW_VERSION\s+"([^"]+)"', ino20)
    check(mver and mver.group(1) == "2.3.15", f"fnfo20 固件版本应为 2.3.15，实际 {mver and mver.group(1)}")

    # 1/2/3 布局页脚文字在底部区域（57..79 / 59..79 / 65..79）内墨迹上下居中（2.3.14 起）
    ts_src = (ROOT / "app/src/lib/tftSim.ts").read_text(encoding="utf-8")
    for band in ("59, 21, 6, 153, COL_CARD_TXT", "57, 23, 6, 153, COL_WHITE", "65, 15, 6, 153, COL_BARS_TXT"):
        check(band in ino20 and band in ts_src, f"fnfo20 与 tftSim.ts 页脚居中行带不一致或缺失: {band}")

    for rel in ("source_data_app/bridge/fnos_bridge.py", "source_data_app/bridge/fnos_sim.py"):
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
    wb = (ROOT / ".github/workflows/build-bin.yml").read_text(encoding="utf-8")
    we = (ROOT / ".github/workflows/build-exe.yml").read_text(encoding="utf-8")
    check('default: "2.3.15"' in wb and 'default: "2.4.9"' in we, "CI 工作流默认版本未同步")


def main():
    check_static_sources()

    tmp = tempfile.mkdtemp(prefix="fnfo_d_test_")
    conf_path = os.path.join(tmp, "bridge.conf")
    old_env = {k: os.environ.get(k) for k in ("BRIDGE_CONF", "UI_TYPE", "UI_COLORS")}
    os.environ["BRIDGE_CONF"] = conf_path
    os.environ["UI_TYPE"] = "card"
    os.environ["UI_COLORS"] = ""
    sys.path.insert(0, str(APP_DIR))
    try:
        import bridge  # noqa: E402

        check(tuple(bridge.UI_TYPES) == EXPECTED_UI_TYPES, f"bridge.UI_TYPES 错误: {bridge.UI_TYPES}")
        check(bridge.UI_COLOR_DEFAULTS.get("d1") == D1_DEFAULTS, "d1 默认配色错误")
        check(bridge.UI_COLOR_DEFAULTS.get("d2") == D2_DEFAULTS, "d2 默认配色错误")
        total_keys = sum(len(v) for v in bridge.UI_COLOR_DEFAULTS.values())
        check(total_keys == 55 and total_keys <= bridge.UI_COLORS_LIMIT, f"配色总槽位异常: {total_keys}")

        bsrc = (APP_DIR / "bridge.py").read_text(encoding="utf-8")
        check(bsrc.count('class="ui-opt"') == 8, "状态页缩略图按钮总数应为 8")
        for u, num in (("d1", "6"), ("d2", "7")):
            check(bsrc.count(f'data-value="{u}"') == 1 and f'aria-label="布局 {num}"' in bsrc, f"状态页缺少布局 {num}（{u}）按钮")
            check(re.search(rf'data-value="{u}"[\s\S]{{0,600}}?<span class="ui-name">{num}</span>', bsrc) is not None,
                  f"布局 {num} 按钮下方序号应为 {num}")

        mnames = re.search(r"var UI_LAYOUT_NAMES\s*=\s*\{([^}]+)\}", bsrc)
        check(mnames and re.search(r'\bd1\s*:\s*"6"', mnames.group(1)) and re.search(r'\bd2\s*:\s*"7"', mnames.group(1)),
              "UI_LAYOUT_NAMES 缺 d1/d2")
        mlabels = re.search(r"var UI_COLOR_LABELS\s*=\s*\{(.*?)\n\};", bsrc, re.S)
        check(mlabels is not None, "未找到 UI_COLOR_LABELS")
        for u, defaults in (("d1", D1_DEFAULTS), ("d2", D2_DEFAULTS)):
            ml = re.search(rf"\b{u}\s*:\s*\{{([^}}]*)\}}", mlabels.group(1))
            check(ml is not None, f"UI_COLOR_LABELS 缺 {u}")
            label_keys = re.findall(r"(\w+)\s*:", ml.group(1))
            check(set(label_keys) == set(defaults) and len(label_keys) == len(defaults), f"{u} 标签键不完整: {label_keys}")

        # d1 与 d2 分别验证切换、配色落库、默认值不落库、非法拒绝、推送负载、重启重载
        overrides_by_layout = {}
        for u, defaults, sample_key, second_key in (
            ("d1", D1_DEFAULTS, "cyan", "text"),
            ("d2", D2_DEFAULTS, "pink", "cyan"),
        ):
            check(bridge.set_ui_type(u) is True and bridge.UI_TYPE == u, f"set_ui_type({u}) 失败")
            check(bridge.set_ui_type("bad-layout") is False and bridge.UI_TYPE == u, "非法布局改变了当前 UI_TYPE")
            conf_text = Path(conf_path).read_text(encoding="utf-8")
            check(re.search(rf"^UI_TYPE={u}\s*$", conf_text, re.M) is not None, f"conf 未写入 UI_TYPE={u}")

            ov = {sample_key: "#112233", second_key: "#abcdef"}
            ok, err = bridge.set_ui_colors({"ui_type": u, "colors": ov})
            check(ok and err == "", f"{u} 配色保存失败: {err}")
            expected_ov = {sample_key: "#112233", second_key: "#ABCDEF"}
            overrides_by_layout[u] = expected_ov
            check(bridge.UI_COLORS_CFG[u] == expected_ov, f"{u} UI_COLORS_CFG 错误: {bridge.UI_COLORS_CFG.get(u)}")

            first_default_key = next(iter(defaults))
            ok, _ = bridge.set_ui_colors({"ui_type": u, "colors": dict(expected_ov, **{first_default_key: defaults[first_default_key]})})
            check(ok and first_default_key not in bridge.UI_COLORS_CFG[u], f"{u} 默认值不应落库")
            check(not bridge.set_ui_colors({"ui_type": u, "colors": {sample_key: "#GGGGGG"}})[0], f"{u} 非法 hex 应拒绝")
            check(not bridge.set_ui_colors({"ui_type": u, "colors": {"unknown": "#123456"}})[0], f"{u} 未知键应拒绝")

            d = bridge.push_payload(100, 200)
            check(d["uiType"] == u and d["colors"] == bridge.UI_COLORS_CFG[u], f"{u} 推送负载 colors 不符: {d}")

        # 两套配色同时持久化在 conf 中，切换布局时只携带当前布局覆盖色
        bridge.UI_TYPE = "d1"
        check(bridge.push_payload(1, 2)["colors"] == overrides_by_layout["d1"], "切回 d1 推送配色不符")

        conf_text = Path(conf_path).read_text(encoding="utf-8")
        mcol = re.search(r"^UI_COLORS=(.*)$", conf_text, re.M)
        col_line = mcol.group(1).strip()
        col_val = shlex.split(col_line)[0] if col_line.startswith(("'", '"')) else col_line
        os.environ["UI_COLORS"] = col_val
        check(bridge._load_ui_colors() == overrides_by_layout, f"重载 UI_COLORS 不一致: {bridge._load_ui_colors()}")

        # 生命周期脚本连续两次 update_conf 保留两个布局的配色与 UI_TYPE=d2
        shell_conf_dir = Path(tmp) / "pkg-etc"
        shell_conf_dir.mkdir()
        raw_col = json.dumps(overrides_by_layout, separators=(",", ":"))
        (shell_conf_dir / "bridge.conf").write_text(
            "SERIAL_DEV=/dev/ttyACM0\nUI_TYPE=d2\nUI_COLORS=" + shlex.quote(raw_col) + "\n",
            encoding="utf-8",
        )
        after = run_update_conf_twice(shell_conf_dir)
        check(after.get("UI") == "d2", f"update_conf 丢失 UI_TYPE=d2: {after}")
        check(json.loads(after.get("COL") or "{}") == overrides_by_layout, f"update_conf 丢失 UI_COLORS: {after}")

        print("D1/D2 布局桥端 / 持久化 / 固件与状态页静态接入测试全部通过")
    finally:
        for k, v in old_env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
