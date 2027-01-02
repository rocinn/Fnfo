// R2「方糖」复古撞色小主机 — 人体工学斜屏外壳预研（仅预研，未实物试打）
// 设计参考：制糖工厂 CANDYSIGN 硬糖 35W（复古白+橄榄绿、圆角框与一颗红点、博朗式克制几何）
//          + 闪极 Retro 暖米白 CMF 与细竖散热槽节奏（不照搬任何国外机型轮廓或 Logo）
// 特点：28° 后倾、小 R 挺括方糖轮廓、独立撞色圆角框圈 ring.stl（平片 4 层，免 AMS 也能分色打印嵌入）
//       + 独立朱红圆点 dot.stl + 下巴细腰线横槽 + 左右侧翼 3 条细竖散热槽；正面 0 外露合壳螺丝。

include <ergo_common.scad>

part = "assembly";   // assembly | base | shell | plate | ring | bar | dot | spacer | *_world

alpha = 28;
H_b = 10.0;
Y_wc = 9.0;
Z_wc = 8.8 + win_cy * cos(alpha) + plate_t * sin(alpha); // ≈ 29.728

W_shell = 50.0;
Y_rear_shell = -25.0;
front_proud = 1.8;
py_top = 44.8;         // 内顶面 py=42.4，高于屏托板顶边 42.0 留 0.4 间隙；同时使上眉头与下下巴比例匀称
r_shell = 4.2;
r_rear = 4.0;
rf_edge = 0.8;

win_w = 28.2;
win_h = 16.8;
win_r = 2.4;
win_ch = 0.4;
win_cy_pos = win_cy;

ring_w = 34.6;
ring_h = 23.2;
ring_r = 4.0;
ring_depth = 0.8;      // 0.2 层高 × 4 层，平放免支撑

chin_l = 14.5;
chin_x = 16.0;
chin_py = 5.2;
chin_w = 1.35;
chin_d = 0.8;

dot_r = 2.1;           // ⌀4.2 朱红圆点
dot_x = 30.0;
dot_py = 5.2;
dot_depth = 0.8;

Z_sv = 26.0;
pz_sv = 12.0;
Y_sv = Y_wc + (-sin(alpha) * (Z_sv - Z_wc) - pz_sv) / cos(alpha); // ≈ -2.61，位于导槽后方的侧壁后翼实心区

// 一体化平齐底板：接缝处外轮廓与上盖完全等大，四周 0 外挑、四角弧度完全匹配
lip_base = 0.0;
Y_rear_base = Y_rear_shell - lip_base;   // 后沿与斜壳后壁平齐；ESP 板坑位置不动（后壁走廊相应为 1.8mm）
Y_front_shell_hb = Y_wc + front_proud / cos(alpha) + (Z_wc - H_b) * tan(alpha);
Y_front_base = Y_front_shell_hb + lip_base;
D_base = Y_front_base - Y_rear_base;
W_base = W_shell + 2 * lip_base;         // 50.0mm，与上盖同宽

boss_x = 21.99;   // 适配平齐侧壁的内部螺轴内移（导槽隔筋与沉井外壁均保留 ~0.81mm）
boss_yr = -15.0;
boss_yf = 14.0;

module r2_base_world() {
    difference() {
        matched_plinth_blank(alpha, Y_wc, Z_wc, W_shell, py_top, Y_rear_shell, front_proud, H_b, H_b, r_shell, r_rear, rf_edge, lip = lip_base, ch = 0.5);
        base_common_cut(W_base, Y_rear_base, D_base, H_b, boss_x, boss_yr, boss_yf, "R2", y_pk_lo_abs = Y_rear_shell + 1.8);
        plate_socket_cut(alpha, Y_wc, Z_wc);

        // 底座前立面一道极细水平凹槽（长 26 × 高 0.8 × 深 0.8，开口朝上沿 0.8mm 短悬挑，免支撑）
        translate([-13, Y_rear_base + D_base - 0.8, 4.5])
            cube([26, 1.0, 0.8]);
    }
}

module r2_shell_world() {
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
        rear_vents = true, rear_vent_style = "slot",
        inner_sign_mark = "R2",
        ring_w = ring_w, ring_h = ring_h, ring_r = ring_r, ring_depth = ring_depth,
        chin_l = chin_l, chin_py = chin_py, chin_w = chin_w, chin_d = chin_d, chin_x = chin_x,
        dot_r = dot_r, dot_x = dot_x, dot_py = dot_py, dot_depth = dot_depth,
        side_vent_on = true, side_vent_y = Y_sv, side_vent_z = Z_sv
    );
}

// 独立平片框圈（打印坐标：z=0 贴床，厚 0.8）
module ring_print() {
    $fn = 56;
    linear_extrude(ring_depth)
        difference() {
            rrect2(ring_w, ring_h, ring_r);
            rrect2(win_w, win_h, win_r);
        }
}

// 独立细横条 inlay（打印坐标：z=0 贴床，厚 0.8）
module bar_print() {
    $fn = 48;
    linear_extrude(dot_depth) rrect2(chin_l, chin_w, chin_w / 2);
}

// 独立圆点（打印坐标：z=0 贴床，厚 0.8）
module dot_print() {
    $fn = 48;
    linear_extrude(dot_depth) circle(r = dot_r);
}

module ring_world() {
    place_panel(alpha, Y_wc, Z_wc)
        translate([20, win_cy_pos, -front_proud]) ring_print();
}

module bar_world() {
    place_panel(alpha, Y_wc, Z_wc)
        translate([chin_x, chin_py, -front_proud]) bar_print();
}

module dot_world() {
    place_panel(alpha, Y_wc, Z_wc)
        translate([dot_x, dot_py, -front_proud]) dot_print();
}

shell_col = "#EFECE2";   // 暖米白
base_col = "#6E7B5B";    // 橄榄绿底座（或同壳米白）
plate_col = "#23262B";
ring_col = "#6E7B5B";    // 橄榄绿框圈
dot_col = "#E0483E";     // 朱红圆点

module assembly_full() {
    color(shell_col) r2_shell_world();
    color(base_col) r2_base_world();
    color(plate_col) screen_plate_world(alpha, Y_wc, Z_wc, "R2");
    color(ring_col) ring_world();
    color(ring_col) bar_world();
    color(dot_col) dot_world();
    color("#0B0F18")
        place_panel(alpha, Y_wc, Z_wc) {
            translate([20 - 15.2, win_cy - 11.5, 0.55]) cube([30.4, 23.0, 0.1]);
            translate([20 - 11.8, win_cy - 6.3, 0.42]) cube([23.6, 12.6, 0.1]);
        }
}

if (part == "assembly") assembly_full();
else if (part == "base") r2_base_world();
else if (part == "shell") translate([0, 0, -H_b]) r2_shell_world();
else if (part == "plate") translate([0, 0, plate_t]) rotate([180, 0, 0]) screen_plate_in_local("R2");
else if (part == "plate_local") screen_plate_in_local("R2");
else if (part == "ring") ring_print();
else if (part == "bar") bar_print();
else if (part == "bar_world") bar_world();
else if (part == "dot") dot_print();
else if (part == "spacer") supermini_spacer_print();
else if (part == "base_world") r2_base_world();
else if (part == "shell_world") r2_shell_world();
else if (part == "plate_world") screen_plate_world(alpha, Y_wc, Z_wc, "R2");
else if (part == "ring_world") ring_world();
else if (part == "dot_world") dot_world();
