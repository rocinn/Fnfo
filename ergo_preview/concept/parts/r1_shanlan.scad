// R1「山岚」圆润楔形 — 人体工学斜屏外壳预研（仅预研，未实物试打）
// 设计参考：小米智能家庭屏 Mini（楔形后倾 + 暖白哑光 + 圆角黑视窗 + 下巴斜格栅风道意象）
// 结构创新（相对 A~F）：
//   - 屏幕后倾 25°（与桌面 65°），屏幕中心抬高至约 30mm（现款 22mm），近看不再低头俯视垂直屏
//   - 正面 0 外露螺丝：取消 A 前面板 4 颗 ⌀3.5 沉孔，改由底座底面 4 颗 M2×8 自攻藏头深井锁付
//   - 屏幕内托板 100% 继承 A 屏幕孔位/背坑/右台阶，靠左右斜向导槽 + 底座底部定位槽固定
//   - ESP32-C3 Pro Mini 18×24 板坑直装；Super Mini 加 1.4mm 补片；Type-C 后部 45° 拱顶隐藏出线
//   - 底座前唇斜格栅进气 + 后壁竖槽排热，形成前进后出自然对流风道

include <ergo_common.scad>

part = "assembly";   // assembly | base | shell | plate | spacer | base_world | shell_world | plate_world

// ---- 方案参数（与 verify_ergo.py / model-data.js 同源核对） ----
alpha = 25;
H_b = 10.0;
Y_wc = 9.5;
Z_wc = 8.8 + win_cy * cos(alpha) + plate_t * sin(alpha); // ≈ 30.091，使屏托板下沿背角嵌入底座槽

W_shell = 50.0;
Y_rear_shell = -25.0;
front_proud = 2.4;     // 外壳斜面比屏托板正面高 2.4mm，屏托板深色正面直接作为内嵌大面板
py_top = 45.2;
r_shell = 6.5;
r_rear = 6.0;
rf_edge = 1.8;

// 大面积圆角窗露出深色屏托板正面（左右前唇各压 1.8mm 边，导槽深 1.6mm 嵌入侧壁）
win_w = 36.4;
win_h = 37.2;
win_cy_pos = 21.0;     // 可见面板 Y 区间 [2.4, 39.6]，屏窗 py=22 略偏上，下巴比例自然
win_r = 3.2;
win_ch = 0.5;

W_base = 54.0;
Y_rear_base = -27.0;
D_base = 54.0;         // Y ∈ [-27, +27]
r_base = 9.0;

boss_x = 23.0;
boss_yr = -15.0;
boss_yf = 14.0;

// ---- 底座 ----
module r1_base_world() {
    difference() {
        plinth_blank(W_base, Y_rear_base, D_base, H_b, r_base, ch = 0.5);
        base_common_cut(W_base, Y_rear_base, D_base, H_b, boss_x, boss_yr, boss_yf, "R1");
        plate_socket_cut(alpha, Y_wc, Z_wc);

        // 前唇 7 道斜向细格栅进气槽（斜 20°，宽 1.5 × 长 5.0，顶部低于壳底 1.2mm，不破坏合壳贴面）
        // 槽沿 Y 从内侧腔体下层贯通到前壁外表面
        for (x = [-10.8, -7.2, -3.6, 0, 3.6, 7.2, 10.8])
            translate([x, Y_rear_base + D_base + 0.5, 5.0])
                rotate([0, 20, 0])          // 正视 X-Z 平面内斜 20°
                    rotate([90, 0, 0])      // 局部 y -> 世界 Z，挤出沿 -Y 向腔内
                        linear_extrude(8.0)
                            hull() {
                                translate([0, -1.8, 0]) circle(r = 0.75, $fn = 24);
                                translate([0, 1.8, 0]) circle(r = 0.75, $fn = 24);
                            }
    }
}

// ---- 楔形斜壳（含底部裙边小内收分型线修饰：直接由核心壳体生成） ----
module r1_shell_world() {
    difference() {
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
            rear_vents = true
        );
        // 正面视窗上方一道极细阴影腰线（0.5mm 深 × 1.0mm 宽，微浮雕阴影，不加字不加标）
        // 保持克制：R1 正脸仅保留纯净圆角视窗，此处不额外开槽。
    }
}

// ---- 颜色（OpenSCAD GUI 直接打开可看装配配色） ----
shell_col = "#F1EFE9";
base_col = "#E3E0D8";
plate_col = "#1F2126";

module assembly_full() {
    color(shell_col) r1_shell_world();
    color(base_col) r1_base_world();
    color(plate_col) screen_plate_world(alpha, Y_wc, Z_wc, "R1");
    color("#0B0F18")
        place_panel(alpha, Y_wc, Z_wc) {
            translate([20 - 15.2, win_cy - 11.5, 0.55]) cube([30.4, 23.0, 0.1]);
            translate([20 - 11.8, win_cy - 6.3, 0.42]) cube([23.6, 12.6, 0.1]);
        }
}

if (part == "assembly") assembly_full();
else if (part == "base") r1_base_world();                                  // 打印坐标：底面 Z=0 贴床
else if (part == "shell") translate([0, 0, -H_b]) r1_shell_world();        // 打印坐标：壳底 Z=0 贴床
else if (part == "plate") translate([0, 0, plate_t]) rotate([180, 0, 0]) screen_plate_in_local("R1"); // 打印姿态：背面贴床 Z=0，正面朝上
else if (part == "plate_local") screen_plate_in_local("R1");
else if (part == "spacer") supermini_spacer_print();
else if (part == "base_world") r1_base_world();
else if (part == "shell_world") r1_shell_world();
else if (part == "plate_world") screen_plate_world(alpha, Y_wc, Z_wc, "R1");
