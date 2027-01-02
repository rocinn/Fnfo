// R1「山岚」圆润楔形 — 人体工学斜屏外壳预研（仅预研，未实物试打）
// 设计参考：小米智能家庭屏 Mini（楔形后倾 + 暖白哑光 + 圆角黑视窗意象）
// 结构创新（相对 A~F）：
//   - 屏幕后倾 25°（与桌面 65°），屏幕中心抬高至约 30mm（现款 22mm），近看不再低头俯视垂直屏
//   - 正面 0 外露螺丝：取消 A 前面板 4 颗 ⌀3.5 沉孔，改由底座底面 4 颗 M2×8 自攻藏头深井锁付
//   - 屏幕内托板 100% 继承 A 屏幕孔位/背坑/右台阶，靠左右斜向导槽 + 底座底部定位槽固定
//   - ESP32-C3 Super Mini 18×22.6 实测板身紧配直装（坑 18.4×22.8 免补片）；Type-C 后部 10.8×4.8 圆角小孔短悬桥出线
//   - 前唇 7 道竖直浅装饰槽（深 1.2mm 纯造型）；散热走底部板坑通孔进风 + 后壁竖槽排热（底进后出）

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

// ---- 底座 ----
module r1_base_world() {
    difference() {
        matched_plinth_blank(alpha, Y_wc, Z_wc, W_shell, py_top, Y_rear_shell, front_proud, H_b, H_b, r_shell, r_rear, rf_edge, lip = lip_base, ch = 0.5);
        base_common_cut(W_base, Y_rear_base, D_base, H_b, boss_x, boss_yr, boss_yf, "R1", y_pk_lo_abs = Y_rear_shell + 1.8);
        plate_socket_cut(alpha, Y_wc, Z_wc);

        // 前唇 7 道竖直浅装饰槽：改纯竖直（去 20° 斜置），浅切 1.2mm 盲槽（原斜坑深约 7.5mm 且不通腔体无散热效果）
        // 槽宽 1.5mm、总高约 4.7mm、中心 Z=5.0；只切前唇表皮 1.2mm，不碰屏板定位槽与内腔
        for (x = [-10.8, -7.2, -3.6, 0, 3.6, 7.2, 10.8])
            translate([x, Y_rear_base + D_base + 0.5, 5.0])
                rotate([90, 0, 0])      // (u,v,w)->(u,-w,v)：局部 v 沿世界 +Z 竖直，w 沿 -Y 切入前壁
                    linear_extrude(1.2 + 0.5)
                        hull() {
                            translate([0, -1.6]) circle(r = 0.75, $fn = 24);
                            translate([0,  1.6]) circle(r = 0.75, $fn = 24);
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
            rear_vents = true,
            inner_sign_mark = "R1"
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
