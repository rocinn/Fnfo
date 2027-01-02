// R3「听松」留白相框 — 人体工学斜屏外壳预研（仅预研，未实物试打）
// 设计参考：中式装裱「宽框小画芯、天圆地方留白」+ 宋瓷天青/宣纸白温润质感 + 猫王式大圆角亲和手感
// 特点：30° 近距后倾（适合 25~35cm 近摆）、R11 大圆角宽边框 + 圆润外棱滚圆、27.6×16.6 小画芯视窗、
//       下巴右下一枚极细线方章凹刻（瓷器底款式，单色靠光影显影）、鹅卵石托盘底座、后壁圆孔隐蔽散热。
//       正面 0 螺丝、0 浮雕字母，内敛耐看。

include <ergo_common.scad>

part = "assembly";   // assembly | base | shell | plate | seal | spacer | *_world

alpha = 30;
H_b = 9.0;
Y_wc = 8.0;
Z_wc = (H_b - 1.0) + win_cy * cos(alpha) + plate_t * sin(alpha); // 屏托板下沿背角嵌到 Z=8.0

W_shell = 50.0;
Y_rear_shell = -23.5;
front_proud = 2.0;     // 画芯向内退 2mm，形成柔和卡纸框阴影
py_top = 44.8;
r_shell = 11.0;        // 大圆角外框
r_rear = 8.0;
rf_edge = 2.4;         // 正面外棱圆润滚圆

win_w = 27.6;
win_h = 16.6;
win_r = 2.6;
win_ch = 0.4;
win_cy_pos = win_cy;

// 一体化平齐底板：接缝处外轮廓与上盖完全等大，四周 0 外挑、四角弧度完全匹配
lip_base = 0.0;
Y_rear_base = Y_rear_shell - lip_base;   // 后沿与斜壳后壁平齐；ESP 板坑位置不动（后壁走廊相应为 1.8mm）
Y_front_shell_hb = Y_wc + front_proud / cos(alpha) + (Z_wc - H_b) * tan(alpha);
Y_front_base = Y_front_shell_hb + lip_base;
D_base = Y_front_base - Y_rear_base;
W_base = W_shell + 2 * lip_base;         // 50.0mm，与上盖同宽

boss_x = 21.99;   // 适配平齐侧壁的内部螺轴内移（导槽隔筋与沉井外壁均保留 ~0.81mm）
boss_yr = -11.5;
boss_yf = 12.5;

module r3_base_world() {
    difference() {
        matched_plinth_blank(alpha, Y_wc, Z_wc, W_shell, py_top, Y_rear_shell, front_proud, H_b, H_b, r_shell, r_rear, rf_edge, lip = lip_base, ch = 0.6);
        base_common_cut(W_base, Y_rear_base, D_base, H_b, boss_x, boss_yr, boss_yf, "R3", y_pk_lo_abs = Y_rear_shell + 1.8);
        plate_socket_cut(alpha, Y_wc, Z_wc);
    }
}

module r3_shell_world() {
    wedge_shell_core(
        alpha, Y_wc, Z_wc,
        W_shell, py_top, Y_rear_shell, front_proud,
        H_b, H_b,
        r_shell = r_shell, r_rear = r_rear, rf_edge = rf_edge,
        top_t = 2.4, rear_t = 2.2,
        win_w = win_w, win_h = win_h, win_r = win_r, win_ch = win_ch, win_cy_pos = win_cy_pos,
        side_wall_in_x = 1.6,
        boss_x = boss_x, boss_yr = boss_yr, boss_yf = boss_yf,
        pilot_depth = 9.5,
        rear_vents = true, rear_vent_style = "round",
        inner_sign_mark = "R3",
        seal = true,
        mat_step_w = 33.2, mat_step_h = 22.2, mat_step_r = 5.2, mat_step_d = 0.7
    );
}

// 可选朱砂方印嵌件（平放打印 0.8mm 厚；不打时壳面自留 4.2×4.2 小方框暗款）
module seal_print() {
    $fn = 48;
    linear_extrude(0.8) rrect2(4.0, 4.0, 0.5);
}
module seal_world() {
    place_panel(alpha, Y_wc, Z_wc)
        translate([32.0, 6.2, -front_proud]) seal_print();
}

shell_col = "#F3F0E8";   // 宣纸白瓷
base_col = "#E9E5DA";    // 浅砂底座
plate_col = "#222428";

module assembly_full() {
    color(shell_col) r3_shell_world();
    color(base_col) r3_base_world();
    color(plate_col) screen_plate_world(alpha, Y_wc, Z_wc, "R3");
    color("#C84335") seal_world();
    color("#0B0F18")
        place_panel(alpha, Y_wc, Z_wc) {
            translate([20 - 15.2, win_cy - 11.5, 0.55]) cube([30.4, 23.0, 0.1]);
            translate([20 - 11.8, win_cy - 6.3, 0.42]) cube([23.6, 12.6, 0.1]);
        }
}

if (part == "assembly") assembly_full();
else if (part == "base") r3_base_world();
else if (part == "shell") translate([0, 0, -H_b]) r3_shell_world();
else if (part == "seal") seal_print();
else if (part == "seal_world") seal_world();
else if (part == "plate") translate([0, 0, plate_t]) rotate([180, 0, 0]) screen_plate_in_local("R3");
else if (part == "plate_local") screen_plate_in_local("R3");
else if (part == "spacer") supermini_spacer_print();
else if (part == "base_world") r3_base_world();
else if (part == "shell_world") r3_shell_world();
else if (part == "plate_world") screen_plate_world(alpha, Y_wc, Z_wc, "R3");
