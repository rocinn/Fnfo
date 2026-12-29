// R4「微舱」双旋钮阻尼俯仰舱 — 人体工学斜屏外壳预研（仅预研，未实物试打）
// 设计思路：固定倾角再好也只能照顾一个摆放距离；R4 用左右对称小手拧旋钮 + 侧面阻尼铰链，
//           支持 18°~38° 无极后倾角手调（近放键盘前拧到 34~38°，放显示器旁拧到 20~24°）。
// 结构要点：
//   - 屏幕与 ESP32 主板都装在「斜面主机舱 body」内，内部杜邦线随舱体刚性转动、永不弯折疲劳；
//     USB-C 线从主机舱后壁引出，外部线材随俯仰自然微弯。
//   - 阻尼铰链：2× M3×16 外六角头螺丝（头对边 5.5）+ 2× M3 六角螺母（预埋机身内侧防转六角槽）。
//     左右各一枚手拧旋钮 knob.stl（内六角槽 5.7 卡住螺丝头外六角），单手拧旋钮即可调阻尼。
//   - 主机舱 body 平底贴床打印（含两侧耳轴墩、内加强墩），底座 base 平底贴床，旋钮平放贴床，全免支撑。
//   - 屏幕内托板与 R1~R3 同源（侧导槽 + 舱底定位槽），正面 0 外露螺丝。

include <ergo_common.scad>

part = "assembly";   // assembly | base | body | plate | knob | spacer | *_world | body_at_angle
angle_view = 28;     // part == "assembly" 或 "body_at_angle" 时的展示角度（18~38）

alpha0 = 28;         // 名义建模角
alpha_min = 18;
alpha_max = 38;

Z_tray_bottom = 10.0;      // 主机舱平底在名义装配姿态下的世界 Z
Y_hinge = -17.0;
Z_hinge = 17.4;

Y_wc = 8.0;
Z_bb = Z_tray_bottom + 1.7; // 屏托板下沿背角 Z = 11.7
Z_wc = Z_bb + win_cy * cos(alpha0) + plate_t * sin(alpha0);

W_body = 46.0;             // X ∈ [-23, +23]
Y_rear_body = -25.0;
D_body_tray = 47.5;        // Y ∈ [-25, +22.5]
front_proud = 2.0;
py_top = 45.0;
r_shell = 5.5;
r_rear = 5.0;
rf_edge = 1.4;

win_w = 28.2;
win_h = 16.8;
win_r = 2.5;
win_ch = 0.4;

pfz_body = Z_tray_bottom + 2.4;  // 板坑底 Z = 12.4
pcb_cy_body = -9.0;              // 板坑 Y ∈ [-21, +3]

// 铰链尺寸链（右侧为例，左侧对称）
body_blk_x_in = 13.1;      // 机身侧内墩内端面 X（螺母槽开口处）
body_blk_x_out = 23.1;     // 机身侧内墩外端面 X（与底座耳内面贴合摩擦）
ear_x_in = 23.1;           // 底座耳内面 X
ear_x_out = 27.1;          // 底座耳外面 X（耳厚 4.0）
knob_gap_x = 0.3;          // 旋钮与底座耳不摩擦间隙
knob_t = 4.8;              // 旋钮厚度（0.2×24）
knob_r = 6.2;              // 基圆 ⌀12.4（含浅筋外径约 ⌀12.9）
knob_hex_af = 5.7;         // 卡 M3 外六角头（对边 5.5）
knob_hex_depth = 3.1;      // 六角沉孔深（螺杆轴承面 X = 27.4 + 4.8 - 3.1 = 29.1）
knob_x_in = ear_x_out + knob_gap_x; // 27.4

W_base = 60.0;
Y_rear_base = -27.0;
D_base = 51.0;             // Y ∈ [-27, +24]
H_base_slab = 2.6;         // 薄底盘，避让主机舱 18° 下摆回转区
r_base = 8.0;

// 绕铰链轴（平行 X 过 (Y_hinge, Z_hinge)）从名义角 alpha0 转到 angle 的纯旋转
module hinge_rot(angle) {
    translate([0, Y_hinge, Z_hinge])
        rotate([angle - alpha0, 0, 0])
            translate([0, -Y_hinge, -Z_hinge])
                children();
}

// 水滴形水平孔（沿 X 贯通）：局部 (u,v,w) -> (w,u,v)，u->Y、v->Z、w->X
module teardrop_hole_x(x0, x1, yc, zc, r = 1.7) {
    translate([x0, yc, zc])
        rotate([0, 0, 90]) rotate([90, 0, 0])
            linear_extrude(x1 - x0)
                union() {
                    circle(r = r, $fn = 40);
                    polygon([[-r, 0], [r, 0], [0, r * 1.41421356]]);
                }
}

// 正六棱柱沿 X（对边距 af）
module hex_prism_x(x0, x1, yc, zc, af) {
    rr = af / sqrt(3);
    translate([x0, yc, zc])
        rotate([0, 0, 90]) rotate([90, 0, 0])
            linear_extrude(x1 - x0)
                polygon([for (i = [0:5]) [rr * cos(30 + i * 60), rr * sin(30 + i * 60)]]);
}

module body_hinge_blocks_nominal() {
    difference() {
        for (s = [-1, 1]) {
            x0 = s > 0 ? body_blk_x_in : -body_blk_x_out;
            translate([x0, Y_hinge - 6.5, Z_tray_bottom])
                cube([body_blk_x_out - body_blk_x_in, 13.0, 13.5]); // Z 10.0..23.5
        }
        teardrop_hole_x(-body_blk_x_out - 1, body_blk_x_out + 1, Y_hinge, Z_hinge, r = 1.65);

        // 内侧 M3 螺母预埋六角槽（对边 5.6，深 2.7）
        for (s = [-1, 1]) {
            x0 = s > 0 ? (body_blk_x_in - 0.3) : (-body_blk_x_in - 2.4);
            hex_prism_x(x0, x0 + 2.7, Y_hinge, Z_hinge, af = 5.6);
        }
    }
}

module body_full_nominal() {
    difference() {
        union() {
            wedge_shell_core(
                alpha0, Y_wc, Z_wc,
                W_body, py_top, Y_rear_body, front_proud,
                Z_tray_bottom, Z_tray_bottom,
                r_shell = r_shell, r_rear = r_rear, rf_edge = rf_edge,
                top_t = 2.4, rear_t = 2.2,
                win_w = win_w, win_h = win_h, win_r = win_r, win_ch = win_ch,
                side_wall_in_x = 1.6,
                boss_x = 0,
                rear_vents = true, rear_vent_style = "slot",
                rear_vent_z0 = 20.0
            );
            translate([0, 0, Z_tray_bottom])
                plinth_blank(W_body, Y_rear_body, D_body_tray, 2.4, 5.0, ch = 0.0);
            body_hinge_blocks_nominal();
        }

        base_common_cut(W_body, Y_rear_body, D_body_tray, Z_tray_bottom + 2.4, boss_x = 0,
                        mark = "R4", do_pocket = true, do_vents = true, do_typec = true,
                        do_lock = false, do_feet = false, do_sign = false,
                        pocket_floor_z_abs = pfz_body, pocket_cy_abs = pcb_cy_body);
        plate_socket_cut(alpha0, Y_wc, Z_wc);

        translate([0, Y_rear_body + 3.4, Z_tray_bottom - 0.01])
            linear_extrude(0.41)
                mirror([1, 0, 0]) text("rocinn R4", size = 2.6, halign = "center", valign = "center");
    }
}

module ear_cylinder_x(x0, x1, yc, zc, r) {
    translate([x0, yc, zc])
        rotate([0, 90, 0]) // 局部 (u,v,w) -> (w,v,-u)：圆柱沿 w 挤出映射为沿 +X
            cylinder(h = x1 - x0, r = r, $fn = 56);
}

module base_full() {
    difference() {
        union() {
            plinth_blank(W_base, Y_rear_base, D_base, H_base_slab, r_base, ch = 0.4);
            for (s = [-1, 1]) {
                x0 = s > 0 ? ear_x_in : -ear_x_out;
                ew = ear_x_out - ear_x_in;
                hull() {
                    ear_cylinder_x(x0, x0 + ew, Y_hinge, Z_hinge, 7.0);
                    translate([x0, Y_hinge - 7.0, 0]) cube([ew, 14.0, Z_hinge]);
                }
            }
        }

        teardrop_hole_x(-ear_x_out - 1, ear_x_out + 1, Y_hinge, Z_hinge, r = 1.7);

        for (x = [-20, 20], y = [Y_rear_base + 6, Y_rear_base + D_base - 6])
            translate([x, y, -0.1]) cylinder(h = 0.9, d = 7.5, $fn = 40);

        translate([-17.5, -6, -0.1]) cube([35, 20, 1.5]); // 底部配重凹槽 35×20×1.4
    }
}

module knob_print() {
    $fn = 72;
    difference() {
        union() {
            cylinder(h = knob_t, r = knob_r);
            for (i = [0:23])
                rotate([0, 0, i * 15])
                    translate([knob_r - 0.15, -0.35, 0.6]) cube([0.4, 0.7, knob_t - 1.2]);
        }
        translate([0, 0, knob_t - knob_hex_depth])
            linear_extrude(knob_hex_depth + 0.1)
                polygon([for (i = [0:5]) [(knob_hex_af / sqrt(3)) * cos(30 + i * 60), (knob_hex_af / sqrt(3)) * sin(30 + i * 60)]]);
        translate([0, 0, -0.1]) cylinder(h = knob_t + 0.2, d = 3.4, $fn = 40);
        // 外端面定位小凹点（便于肉眼看出旋钮随动；位于六角孔与外缘之间，盲凹 0.6 不打穿）
        translate([4.55, 0, knob_t - 0.6]) linear_extrude(0.7) circle(r = 0.65, $fn = 24);
    }
}

module knob_right_nominal() {
    translate([knob_x_in, Y_hinge, Z_hinge])
        rotate([0, 90, 0]) // (u,v,w)->(w,v,-u)：w∈[0,4.8] -> X∈[27.4,32.2]
            knob_print();
}

module knob_left_nominal() {
    translate([-knob_x_in, Y_hinge, Z_hinge])
        rotate([0, -90, 0]) // (u,v,w)->(-w,v,u)：w∈[0,4.8] -> X∈[-32.2,-27.4]
            knob_print();
}

module bolt_right_nominal() {
    bearing_x = knob_x_in + knob_t - knob_hex_depth; // 29.1
    color("#B8BEC8") {
        translate([13.1, Y_hinge, Z_hinge]) rotate([0, 90, 0]) cylinder(h = bearing_x - 13.1, d = 3.0, $fn = 32);
        hex_prism_x(bearing_x, bearing_x + 2.0, Y_hinge, Z_hinge, af = 5.5);
    }
}

module nut_right_nominal() {
    color("#C8A24A") hex_prism_x(body_blk_x_in + 0.1, body_blk_x_in + 2.5, Y_hinge, Z_hinge, af = 5.5);
}

module assembly_at(angle) {
    color("#E9E6DE") base_full();
    hinge_rot(angle) {
        color("#F2F0EA") body_full_nominal();
        color("#23262B") screen_plate_world(alpha0, Y_wc, Z_wc, "R4");
        color("#D8D2C4") knob_right_nominal();
        color("#D8D2C4") knob_left_nominal();
    }
}

if (part == "assembly") assembly_at(angle_view);
else if (part == "base") base_full();
else if (part == "body") translate([0, 0, -Z_tray_bottom]) body_full_nominal();
else if (part == "plate") translate([0, 0, plate_t]) rotate([180, 0, 0]) screen_plate_in_local("R4");
else if (part == "plate_local") screen_plate_in_local("R4");
else if (part == "knob") knob_print();
else if (part == "spacer") supermini_spacer_print();
else if (part == "base_world") base_full();
else if (part == "body_world") body_full_nominal();
else if (part == "plate_world") screen_plate_world(alpha0, Y_wc, Z_wc, "R4");
else if (part == "knob_r_world") knob_right_nominal();
else if (part == "knob_l_world") knob_left_nominal();
else if (part == "body_at_angle") hinge_rot(angle_view) body_full_nominal();
