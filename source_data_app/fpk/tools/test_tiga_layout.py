#!/usr/bin/env python3
"""F 光之色带主题布局（uiType=tiga 界面 8）桥端 / 持久化 / 固件与工作台静态接入测试。
用法: python source_data_app/fpk/tools/test_tiga_layout.py"""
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
TIGA_DIR = ROOT / "tiga_preview"

TIGA_DEFAULTS = {
    "bg": "#0B1220", "panel": "#172338", "red": "#E5323E", "purple": "#8B6BFF",
    "text": "#F0F4FA", "track": "#263349",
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
        check('#include "ui_tiga.h"' in src, f"{rel} 未 include ui_tiga.h")
        check('uiType != "tiga"' in src and 'uiType == "tiga"' in src, f"{rel} 未接入 uiType=tiga")
        mrx = re.search(r"Serial\.setRxBufferSize\(\s*(\d+)\s*\)[\s\S]{0,300}?Serial\.begin\(115200\)", src)
        check(mrx is not None and int(mrx.group(1)) >= 1400, f"{rel} 未预置足够 RX 队列")

    canon = (FW_DIR / "fnfo20" / "ui_tiga.h").read_bytes()
    for mirror in (FW_DIR / "robot_card" / "ui_tiga.h", TIGA_DIR / "firmware" / "ui_tiga.h"):
        check(mirror.is_file() and mirror.read_bytes() == canon, f"ui_tiga.h 镜像不一致: {mirror}")

    check((TIGA_DIR / "screen-tiga-scenes.js").is_file(), "缺少机械生成的 screen-tiga-scenes.js")
    hdr_txt = (FW_DIR / "fnfo20" / "ui_tiga.h").read_text(encoding="utf-8")
    check("flatMeter" in hdr_txt and "for (int j = -9; j <= 9; j++)" in hdr_txt and "timerDot" not in hdr_txt and "wingVMeter" not in hdr_txt and "blue" not in hdr_txt,
          "ui_tiga.h 应为平直光条且无蓝点/blue 槽位")
    engine_src = (TIGA_DIR / "screen-engine.js").read_text(encoding="utf-8")
    check("renderTigaPixels" in engine_src and "TIGA_DEFAULTS" in engine_src and "runTigaScene" in engine_src,
          "tiga_preview/screen-engine.js 未接入 renderTigaPixels / TIGA_DEFAULTS")

    build_sh = (ROOT / "esp32_screen/esp32c3_mini_0.96tft/tools/firmware/build.sh").read_text(encoding="utf-8")
    check("ui_tiga.h" in build_sh, "build.sh 未复制 ui_tiga.h")

    ino20 = (FW_DIR / "fnfo20" / "fnfo20.ino").read_text(encoding="utf-8")
    mver = re.search(r'#define\s+FNFO_FW_VERSION\s+"([^"]+)"', ino20)
    check(mver and mver.group(1) == "2.3.15", f"fnfo20 固件版本应为 2.3.15，实际 {mver and mver.group(1)}")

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
    check("STL_VERSION = '1.5.1'" in cfg, "外壳 STL 版本线不应因界面新增而改动")
    wb = (ROOT / ".github/workflows/build-bin.yml").read_text(encoding="utf-8")
    we = (ROOT / ".github/workflows/build-exe.yml").read_text(encoding="utf-8")
    check('default: "2.3.15"' in wb and 'default: "2.4.9"' in we, "CI 工作流默认版本未同步")

    # 官网布局类型 / 卡片 / 3D 主题联动接入
    sl = (ROOT / "app/src/lib/screenLayout.ts").read_text(encoding="utf-8")
    check("'tiga'" in sl, "screenLayout.ts UiType 缺 tiga")
    ms = (ROOT / "app/src/components/MiniScreen.tsx").read_text(encoding="utf-8")
    check("id: 'tiga', num: '8'" in ms, "MiniScreen.tsx 缺第 8 款 tiga 卡片")
    cv = (ROOT / "app/src/components/CaseViewer.tsx").read_text(encoding="utf-8")
    check("F: 'tiga'" in cv, "CaseViewer.tsx THEME_UI 未配置 F: 'tiga'")

    # F 工作台 #screen-lab 与屏幕模式静态契约
    html = (TIGA_DIR / "index.html").read_text(encoding="utf-8")
    for token in (
        'id="screen-lab"', 'id="tigaLabScreen"', 'id="tigaLabSwatches"',
        'data-screen-preset="multi"', 'data-screen-preset="power"', 'data-screen-preset="sky"',
        'data-screen-mode="theme"', 'data-screen-mode="stock"', 'id="labShowOn3dBtn"', 'id="tigaColorsJson"',
    ):
        check(token in html, f"tiga_preview/index.html 缺少 {token}")
    for stale in ("屏幕固定为 A 原布局", "正式 F 型号 · 不改屏幕", "不随外壳换主题"):
        check(stale not in html, f"tiga_preview/index.html 仍残留过时文案: {stale}")

    app_js = (TIGA_DIR / "app.js").read_text(encoding="utf-8")
    msp = re.search(r"const SCREEN_PRESETS\s*=\s*\{([\s\S]*?)\n\};", app_js)
    check(msp is not None, "tiga_preview/app.js 未找到 SCREEN_PRESETS")
    preset_colors = re.findall(r"colors:\s*\{([^}]*)\}", msp.group(1))
    check(len(preset_colors) == 3, f"应有 3 组三形态预设 colors，实际 {len(preset_colors)}")
    hex_re = re.compile(r"^#[0-9A-Fa-f]{6}$")
    for block in preset_colors:
        for k, v in re.findall(r"(\w+):\s*'([^']+)'", block):
            check(k in TIGA_DEFAULTS, f"预设覆盖了未知槽位 tiga.{k}")
            check(hex_re.match(v) is not None and v.upper() != TIGA_DEFAULTS[k], f"预设颜色 {k}={v} 非法或与默认相同")


def main():
    check_static_sources()

    tmp = tempfile.mkdtemp(prefix="fnfo_tiga_test_")
    conf_path = os.path.join(tmp, "bridge.conf")
    old_env = {k: os.environ.get(k) for k in ("BRIDGE_CONF", "UI_TYPE", "UI_COLORS")}
    os.environ["BRIDGE_CONF"] = conf_path
    os.environ["UI_TYPE"] = "card"
    os.environ["UI_COLORS"] = ""
    sys.path.insert(0, str(APP_DIR))
    try:
        import bridge  # noqa: E402

        check(tuple(bridge.UI_TYPES) == EXPECTED_UI_TYPES, f"bridge.UI_TYPES 错误: {bridge.UI_TYPES}")
        check(bridge.UI_COLOR_DEFAULTS.get("tiga") == TIGA_DEFAULTS, "tiga 默认配色错误")
        total_keys = sum(len(v) for v in bridge.UI_COLOR_DEFAULTS.values())
        check(total_keys == 55 and total_keys <= bridge.UI_COLORS_LIMIT, f"配色总槽位异常: {total_keys}")

        bsrc = (APP_DIR / "bridge.py").read_text(encoding="utf-8")
        check(bsrc.count('class="ui-opt"') == 8, "状态页缩略图按钮总数应为 8")
        check(bsrc.count('data-value="tiga"') == 1 and 'aria-label="布局 8"' in bsrc, "状态页缺少布局 8（tiga）按钮")
        check(re.search(r'data-value="tiga"[\s\S]{0,600}?<span class="ui-name">8</span>', bsrc) is not None,
              "布局 8 按钮下方序号应为 8")

        mnames = re.search(r"var UI_LAYOUT_NAMES\s*=\s*\{([^}]+)\}", bsrc)
        check(mnames and re.search(r'\btiga\s*:\s*"8"', mnames.group(1)), "UI_LAYOUT_NAMES 缺 tiga")
        mlabels = re.search(r"var UI_COLOR_LABELS\s*=\s*\{(.*?)\n\};", bsrc, re.S)
        check(mlabels is not None, "未找到 UI_COLOR_LABELS")
        ml = re.search(r"\btiga\s*:\s*\{([^}]*)\}", mlabels.group(1))
        check(ml is not None, "UI_COLOR_LABELS 缺 tiga")
        label_keys = re.findall(r"(\w+)\s*:", ml.group(1))
        check(set(label_keys) == set(TIGA_DEFAULTS) and len(label_keys) == 6, f"tiga 标签键不完整: {label_keys}")

        # 切换 + 持久化 + 配色落库 + 推送负载 + 重载
        check(bridge.set_ui_type("tiga") is True and bridge.UI_TYPE == "tiga", "set_ui_type('tiga') 失败")
        check(bridge.set_ui_type("bad-layout") is False and bridge.UI_TYPE == "tiga", "非法布局改变了当前 UI_TYPE")
        conf_text = Path(conf_path).read_text(encoding="utf-8")
        check(re.search(r"^UI_TYPE=tiga\s*$", conf_text, re.M) is not None, "conf 未写入 UI_TYPE=tiga")

        ov = {"red": "#112233", "purple": "#abcdef"}
        ok, err = bridge.set_ui_colors({"ui_type": "tiga", "colors": ov})
        check(ok and err == "", f"tiga 配色保存失败: {err}")
        expected_ov = {"red": "#112233", "purple": "#ABCDEF"}
        check(bridge.UI_COLORS_CFG["tiga"] == expected_ov, f"tiga UI_COLORS_CFG 错误: {bridge.UI_COLORS_CFG.get('tiga')}")

        ok, _ = bridge.set_ui_colors({"ui_type": "tiga", "colors": dict(expected_ov, bg=TIGA_DEFAULTS["bg"])})
        check(ok and "bg" not in bridge.UI_COLORS_CFG["tiga"], "tiga 默认值不应落库")
        check(not bridge.set_ui_colors({"ui_type": "tiga", "colors": {"red": "#GGGGGG"}})[0], "tiga 非法 hex 应拒绝")
        check(not bridge.set_ui_colors({"ui_type": "tiga", "colors": {"unknown": "#123456"}})[0], "tiga 未知键应拒绝")
        check(not bridge.set_ui_colors({"ui_type": "tiga", "colors": {"blue": "#25BFF2"}})[0], "tiga 已移除的 blue 键应作为未知键拒绝")
        check(not bridge.set_ui_colors({"ui_type": "not-a-layout", "colors": {}})[0], "未知布局应拒绝")

        d = bridge.push_payload(100, 200)
        check(d["uiType"] == "tiga" and d["colors"] == expected_ov, f"tiga 推送负载 colors 不符: {d}")
        check(bridge.set_ui_type("d1") is True and "colors" not in bridge.push_payload(1, 2), "切到 d1 不应携带 tiga 配色")
        bridge.UI_TYPE = "tiga"
        check(bridge.push_payload(1, 2)["colors"] == expected_ov, "切回 tiga 推送配色不符")

        mcol = re.search(r"^UI_COLORS=(.*)$", Path(conf_path).read_text(encoding="utf-8"), re.M)
        col_line = mcol.group(1).strip()
        col_val = shlex.split(col_line)[0] if col_line.startswith(("'", '"')) else col_line
        os.environ["UI_COLORS"] = col_val
        check(bridge._load_ui_colors() == {"tiga": expected_ov}, "重载 tiga UI_COLORS 不一致")

        # 全布局所有槽位同时改成非默认色：55 项 ≤ UI_COLORS_LIMIT(64)，严格清洗不抛错
        full_all = {
            layout: {k: ("#010203" if v != "#010203" else "#040506") for k, v in defs.items()}
            for layout, defs in bridge.UI_COLOR_DEFAULTS.items()
        }
        norm_full = bridge._normalize_ui_colors(full_all, strict=True)
        check(sum(len(v) for v in norm_full.values()) == 55, "全量非默认配色槽位总数应为 55")

        # 生命周期脚本连续两次 update_conf 保留 UI_TYPE=tiga 与多布局 UI_COLORS
        shell_conf_dir = Path(tmp) / "pkg-etc"
        shell_conf_dir.mkdir()
        multi_col = {"tiga": expected_ov, "d1": {"cyan": "#123456"}}
        (shell_conf_dir / "bridge.conf").write_text(
            "SERIAL_DEV=/dev/ttyACM0\nUI_TYPE=tiga\nUI_COLORS=" + shlex.quote(json.dumps(multi_col, separators=(",", ":"))) + "\n",
            encoding="utf-8",
        )
        after = run_update_conf_twice(shell_conf_dir)
        check(after.get("UI") == "tiga", f"update_conf 丢失 UI_TYPE=tiga: {after}")
        check(json.loads(after.get("COL") or "{}") == multi_col, f"update_conf 丢失 tiga UI_COLORS: {after}")

        print("F tiga 布局桥端 / 持久化 / 固件与工作台静态接入测试全部通过")
    finally:
        for k, v in old_env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
