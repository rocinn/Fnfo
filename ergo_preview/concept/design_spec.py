"""R1~R4 预研方案统一参数（供几何校验、3D 工作台数据生成、静态渲染共用）。"""
from __future__ import annotations

import math
import numpy as np


def cosd(a):
    return math.cos(math.radians(a))


def sind(a):
    return math.sin(math.radians(a))


WIN_CY = 22.0
PLATE_T = 3.2

# 矩阵工具（numpy 4x4 行主序；转 Three.js 时用 Matrix4.set 按行传入）
def mat_T(x=0.0, y=0.0, z=0.0):
    m = np.eye(4)
    m[0, 3], m[1, 3], m[2, 3] = x, y, z
    return m


def mat_Rx(deg):
    r, c = math.radians(deg), math.cos(math.radians(deg))
    s = math.sin(math.radians(deg))
    m = np.eye(4)
    m[1, 1], m[1, 2] = c, -s
    m[2, 1], m[2, 2] = s, c
    return m


def mat_Ry(deg):
    r = math.radians(deg)
    c, s = math.cos(r), math.sin(r)
    m = np.eye(4)
    m[0, 0], m[0, 2] = c, s
    m[2, 0], m[2, 2] = -s, c
    return m


def mat_place_panel(alpha, y_wc, z_wc):
    # 与 SCAD place_panel 完全一致：T(0,y_wc,z_wc) * Rx(90+alpha) * T(-20,-win_cy,0)
    return mat_T(0, y_wc, z_wc) @ mat_Rx(90.0 + alpha) @ mat_T(-20.0, -WIN_CY, 0)


def plate_local_from_print():
    # plate 打印导出 = T(0,0,3.2)*Rx(180)*local；其逆变换 = Rx(180)*T(0,0,-3.2)
    return mat_Rx(180.0) @ mat_T(0, 0, -PLATE_T)


def hinge_rot_matrix(angle, alpha0, y_hinge, z_hinge):
    return (mat_T(0, y_hinge, z_hinge) @ mat_Rx(angle - alpha0)
            @ mat_T(0, -y_hinge, -z_hinge))


def build_variants_spec():
    specs = {}

    # ---- R1 山岚 ----
    a1 = 25.0
    z_wc1 = 8.8 + WIN_CY * cosd(a1) + PLATE_T * sind(a1)
    m_plate1 = mat_place_panel(a1, 9.5, z_wc1) @ plate_local_from_print()
    specs["R1_shanlan"] = {
        "key": "R1_shanlan", "code": "R1", "name": "山岚", "en": "Shanlan Wedge",
        "dirName": "R1_shanlan", "scad": "r1_shanlan.scad",
        "alpha": a1, "y_wc": 9.5, "z_wc": z_wc1,
        "H_b": 10.0, "shell_print_lift": 10.0,
        "W_base": 54.0, "Y_rear_base": -27.0, "D_base": 54.0,
        "Y_rear_shell": -25.0, "front_proud": 2.4, "py_top": 45.2,
        "win_w": 36.4, "win_h": 37.2, "win_cy_pos": 21.0,
        "boss_x": 23.0, "boss_yr": -15.0, "boss_yf": 14.0,
        "pfz": 2.4, "pcb_cy": -8.5,
        "plate_in_shell": True,  # plate 是否随 shell 一起爆炸/平移（爆炸动画另由 JS 控制）
        "print_mats": {
            "base": mat_T().tolist(),
            "shell": mat_T(0, 0, 10.0).tolist(),
            "plate": m_plate1.tolist(),
        },
        "part_files": {"base": "base.stl", "shell": "shell.stl", "plate": "plate.stl"},
        "part_labels": {"base": "底座（前斜格栅进风）", "shell": "圆润楔形斜壳（侧导槽）", "plate": "屏幕内托板（A 同源孔位）"},
        "world_files": {"base": "base_world.stl", "shell": "shell_world.stl", "plate": "plate_world.stl"},
    }

    # ---- R2 方糖 ----
    a2 = 28.0
    z_wc2 = 8.8 + WIN_CY * cosd(a2) + PLATE_T * sind(a2)
    pp2 = mat_place_panel(a2, 9.0, z_wc2)
    specs["R2_fangtang"] = {
        "key": "R2_fangtang", "code": "R2", "name": "方糖", "en": "Fangtang Candy",
        "dirName": "R2_fangtang", "scad": "r2_fangtang.scad",
        "alpha": a2, "y_wc": 9.0, "z_wc": z_wc2,
        "H_b": 10.0, "shell_print_lift": 10.0,
        "W_base": 54.0, "Y_rear_base": -27.0, "D_base": 53.0,
        "Y_rear_shell": -25.0, "front_proud": 1.8, "py_top": 44.8,
        "win_w": 28.2, "win_h": 16.8, "win_cy_pos": 22.0,
        "ring_w": 34.6, "ring_h": 23.2, "ring_depth": 0.8,
        "dot_x": 30.0, "dot_py": 5.2, "dot_r": 2.1, "dot_depth": 0.8,
        "boss_x": 23.0, "boss_yr": -15.0, "boss_yf": 14.0,
        "pfz": 2.4, "pcb_cy": -8.5,
        "print_mats": {
            "base": mat_T().tolist(),
            "shell": mat_T(0, 0, 10.0).tolist(),
            "plate": (pp2 @ plate_local_from_print()).tolist(),
            "ring": (pp2 @ mat_T(20, 22.0, -1.8)).tolist(),
            "bar": (pp2 @ mat_T(16.0, 5.2, -1.8)).tolist(),
            "dot": (pp2 @ mat_T(30.0, 5.2, -1.8)).tolist(),
        },
        "part_files": {"base": "base.stl", "shell": "shell.stl", "plate": "plate.stl", "ring": "ring.stl", "bar": "bar.stl", "dot": "dot.stl"},
        "part_labels": {
            "base": "复古小方底座", "shell": "小 R 方糖斜壳（侧翼 3 竖槽）", "plate": "屏幕内托板",
            "ring": "撞色圆角框圈（独立 0.8mm 平片）", "bar": "细横条嵌件（0.8mm 平片）", "dot": "朱红圆点嵌件（⌀4.2）",
        },
        "world_files": {"base": "base_world.stl", "shell": "shell_world.stl", "plate": "plate_world.stl",
                        "ring": "ring_world.stl", "bar": "bar_world.stl", "dot": "dot_world.stl"},
    }

    # ---- R3 听松 ----
    a3 = 30.0
    z_wc3 = (9.0 - 1.0) + WIN_CY * cosd(a3) + PLATE_T * sind(a3)
    specs["R3_tingsong"] = {
        "key": "R3_tingsong", "code": "R3", "name": "听松", "en": "Tingsong Frame",
        "dirName": "R3_tingsong", "scad": "r3_tingsong.scad",
        "alpha": a3, "y_wc": 8.0, "z_wc": z_wc3,
        "H_b": 9.0, "shell_print_lift": 9.0,
        "W_base": 56.0, "Y_rear_base": -25.0, "D_base": 49.0,
        "Y_rear_shell": -23.5, "front_proud": 2.0, "py_top": 44.8,
        "win_w": 27.6, "win_h": 16.6, "win_cy_pos": 22.0, "mat_step_w": 33.2, "mat_step_h": 22.2,
        "boss_x": 23.0, "boss_yr": -11.5, "boss_yf": 12.5,
        "pfz": 2.4, "pcb_cy": -8.5,
        "print_mats": {
            "base": mat_T().tolist(),
            "shell": mat_T(0, 0, 9.0).tolist(),
            "plate": (mat_place_panel(a3, 8.0, z_wc3) @ plate_local_from_print()).tolist(),
            "seal": (mat_place_panel(a3, 8.0, z_wc3) @ mat_T(32.0, 6.2, -2.0)).tolist(),
        },
        "part_files": {"base": "base.stl", "shell": "shell.stl", "plate": "plate.stl", "seal": "seal.stl"},
        "part_labels": {"base": "鹅卵石托盘底座", "shell": "R11 宽边框相框斜壳（装裱内框+方印槽）", "plate": "屏幕内托板", "seal": "朱砂方印嵌件（可选，0.8mm 平片）"},
        "world_files": {"base": "base_world.stl", "shell": "shell_world.stl", "plate": "plate_world.stl", "seal": "seal_world.stl"},
    }

    # ---- R4 微舱 ----
    a4 = 28.0
    z_wc4 = (10.0 + 1.7) + WIN_CY * cosd(a4) + PLATE_T * sind(a4)
    y_wc4 = 8.0
    yh, zh = -17.0, 17.4
    k_in = 27.4
    specs["R4_weicang"] = {
        "key": "R4_weicang", "code": "R4", "name": "微舱", "en": "Weicang Hinge",
        "dirName": "R4_weicang", "scad": "r4_weicang.scad",
        "alpha": a4, "alpha0": a4, "alpha_min": 18.0, "alpha_max": 38.0,
        "y_wc": y_wc4, "z_wc": z_wc4,
        "hinge": {"y": yh, "z": zh, "knob_x_in": k_in},
        "H_b": 10.0, "Z_tray_bottom": 10.0,
        "W_base": 60.0, "Y_rear_base": -27.0, "D_base": 51.0, "H_base_slab": 2.6,
        "Y_rear_shell": -25.0, "front_proud": 2.0, "py_top": 45.0,
        "win_w": 28.2, "win_h": 16.8, "win_cy_pos": 22.0,
        "boss_x": 0.0, "pfz": 12.4, "pcb_cy": -9.0, "y_rear_body": -25.0,
        # print_mats 为名义角（alpha0）装配位置；非名义角时由 viewer/校验对 body 组再左乘 hinge_rot_matrix(angle)
        "print_mats": {
            "base": mat_T().tolist(),
            "body": mat_T(0, 0, 10.0).tolist(),
            "plate": (mat_place_panel(a4, y_wc4, z_wc4) @ plate_local_from_print()).tolist(),
            "knob_r": (mat_T(k_in, yh, zh) @ mat_Ry(90.0)).tolist(),
            "knob_l": (mat_T(-k_in, yh, zh) @ mat_Ry(-90.0)).tolist(),
        },
        "part_files": {"base": "base.stl", "body": "body.stl", "plate": "plate.stl",
                       "knob_r": "knob.stl", "knob_l": "knob.stl"},
        "part_labels": {"base": "阻尼铰链支架底座", "body": "斜面主机舱（含主板与屏幕）",
                        "plate": "屏幕内托板", "knob_r": "手拧旋钮（右，同款 knob.stl）", "knob_l": "手拧旋钮（左，同款 knob.stl）"},
        "world_files": {"base": "base_world.stl", "body": "body_world.stl", "plate": "plate_world.stl",
                        "knob_r": "knob_r_world.stl", "knob_l": "knob_l_world.stl"},
    }
    return specs


if __name__ == "__main__":
    import json
    print(json.dumps(list(build_variants_spec().keys()), ensure_ascii=False))
