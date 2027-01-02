// Fnfo 人体工学斜屏外壳预研 — 公共参数与结构库（仅预研，不影响正式 A~F 型号）
// 坐标约定（装配/世界坐标系，单位 mm）：
//   Z = 竖直向上，桌面为 Z = 0；用户坐在 +Y 侧（看向 -Y）；X 为左右方向，窗口中心 X = 0。
//   屏幕后倾角 alpha：屏幕相对竖直方向向后（-Y 方向）倾斜的角度；alpha = 0 即现款垂直屏。
// 屏幕安装界面：100% 同源 A_shape_only/display_shim.scad（视窗 25.5×14.1、右台阶 4.75×1.7、
//   排针元件坑 18.9×5×1.8、4×⌀1.8×1.0 圆坑含实测四角微调值），仅去掉不再需要的正面四角合壳沉孔。

win_cy = 22;          // 与 A 完全一致：窗口中心在垫板局部 Y = 22
plate_l = 40;
plate_w = 42;
plate_t = 3.2;

// ---- 主板坑（按 ESP32-C3 Super Mini 实测 18×22.6 板身紧配直装：坑长 22.8 稍卡住板子，无需补片） ----
pcb_pocket_l = 18.4;       // X 向板坑宽（板宽 18 + 单边 0.2）
pcb_pocket_w = 22.8;       // Y 向板身坑长（Super Mini 板身实测 22.6 + 0.2 余量；FDM 偏紧/偏松按 ±0.1 步进微调）
pcb_rear_corridor = 2.5;   // 板坑后端内壁到底座后外表面的纵深（后壁厚/悬桥长度）：再缩短至 2.5mm，板坑位置不动
pcb_floor_z = 2.4;         // 坑底地板厚 2.4 mm（透气窗留 1 根居中筋、左右两格通孔）
// 1.4mm 补片为早期 24.0 坑兼容 Pro Mini 的留档设计；当前 22.8 坑为 Super Mini 直装，请勿放入补片

// ---- 通用二维圆角矩形（中心在原点） ----
module rrect2(w, h, r) {
    offset(r = r) square([max(w - 2 * r, 0.2), max(h - 2 * r, 0.2)], center = true);
}

// 后端两角圆角、前方向远处延伸的矩形（用于楔形外壳竖直裁剪）
module rear_round_2d(W, r, fn = 48) {
    hull() {
        for (x = [-W / 2 + r, W / 2 - r]) translate([x, r]) circle(r = r, $fn = fn);
        for (x = [-W / 2, W / 2]) translate([x, 150]) square([0.02, 0.02], center = true);
    }
}

// ---- 屏幕垫板局部坐标 -> 装配世界坐标（纯旋转，无镜像；alpha=0 时与 A 的装配旋转完全一致） ----
module place_panel(alpha, y_wc, z_wc) {
    translate([0, y_wc, z_wc])
        rotate([90 + alpha, 0, 0])
            translate([-20, -win_cy, 0])
                children();
}

// 沿垫板法向（局部 +z）拉伸的圆角棱柱，前棱边带滚圆倒角 rf
module panel_prism(cx, cy, w, h, r, z_front, z_back, rf = 1.4, fn = 48) {
    $fn = fn;
    if (rf <= 0.02) {
        translate([cx, cy, z_front]) linear_extrude(z_back - z_front) rrect2(w, h, r);
    } else {
        hull() {
            for (i = [0:8]) {
                a = (i / 8) * 90;
                zz = z_front + rf - rf * cos(a);
                ins = rf - rf * sin(a);
                translate([cx, cy, zz]) linear_extrude(0.01)
                    rrect2(w - 2 * ins, h - 2 * ins, max(r - ins, 0.4));
            }
            translate([cx, cy, z_front + rf]) linear_extrude(max(z_back - (z_front + rf), 0.02)) rrect2(w, h, r);
        }
    }
}

// ---- 与 A 版同源的屏幕内托板（不含正面 4 个外壳合壳沉孔） ----
module screen_plate_in_local(mark = "R1", sign_text = "rocinn") {
    outer_l = plate_l;
    outer_w = plate_w;
    outer_h = plate_t;

    groove_l = 31;
    groove_w = 14.4;
    win_margin_x = 2.5;
    groove_x0 = outer_l - groove_l - win_margin_x;   // 6.5
    groove_cy = win_cy;                              // 22

    step_l = 4;
    step_d = 1.7;
    through_inset_x = 0.75;
    through_inset_y = 0.15;
    through_x0 = groove_x0 + through_inset_x;        // 7.25
    through_x1 = groove_x0 + groove_l - step_l - through_inset_x; // 32.75

    pocket_l = 18.9;
    pocket_w = 5;
    pocket_d = 1.8;

    hole_dia = 1.8;
    hole_r = hole_dia / 2;
    hole_depth = 1;
    hole_gap_x = 1.9;
    hole_gap_x2 = 2.1;
    hole_gap_y = 1.7;

    pit_tl = [0.5, -0.1];
    pit_tr = [-0.2, -0.3];
    pit_bl = [0.1, 0.3];
    pit_br = [-0.4, 0.2];

    hole_cx = through_x0 + hole_gap_x;               // 9.15
    hole_cx2 = through_x1 + hole_gap_x2;             // 34.85
    hole_cy_top = groove_cy + groove_w / 2 + hole_gap_y + hole_r; // 31.8
    hole_cy_bot = groove_cy - groove_w / 2 - hole_gap_y - hole_r; // 12.2

    corner_r = 4;
    edge_chamfer = 0.6;

    module footprint()
        translate([corner_r, corner_r])
            offset(r = corner_r)
                square([outer_l - 2 * corner_r, outer_w - 2 * corner_r]);

    module panel_slice(z, inset = 0)
        translate([0, 0, z])
            linear_extrude(0.01)
                if (inset > 0)
                    offset(delta = -inset) footprint();
                else
                    footprint();

    module panel_blank() {
        hull() {
            panel_slice(0, edge_chamfer);
            panel_slice(edge_chamfer);
        }
        translate([0, 0, edge_chamfer])
            linear_extrude(outer_h - edge_chamfer) footprint();
    }

    $fn = 64;
    difference() {
        panel_blank();

        translate([groove_x0 + (groove_l - pocket_l) / 2,
                   groove_cy + groove_w / 2,
                   outer_h - pocket_d])
            cube([pocket_l, pocket_w, pocket_d + 0.01]);

        translate([through_x0, groove_cy - groove_w / 2 + through_inset_y, -0.01])
            cube([through_x1 - through_x0, groove_w - 2 * through_inset_y, outer_h + 0.02]);

        translate([through_x1, groove_cy - groove_w / 2, outer_h - step_d])
            cube([groove_x0 + groove_l - through_x1, groove_w, step_d + 0.01]);

        for (c = [[hole_cx + pit_bl[0], hole_cy_bot + pit_bl[1]],
                  [hole_cx2 + pit_br[0], hole_cy_bot + pit_br[1]],
                  [hole_cx, hole_cy_top + pit_tl[1]],
                  [hole_cx2 + pit_tr[0], hole_cy_top + pit_tr[1]]])
            translate([c[0], c[1], outer_h - hole_depth])
                cylinder(h = hole_depth + 0.01, r = hole_r);

        translate([outer_l / 2, 4, outer_h - 0.5 - 0.01])
            linear_extrude(0.5 + 0.02)
                text(sign_text, size = 3.5, halign = "center", valign = "center");
        translate([outer_l / 2 + 12.5, 4, outer_h - 0.5 - 0.01])
            linear_extrude(0.5 + 0.02)
                text(mark, size = 3.5, halign = "center", valign = "center");
    }
}

module screen_plate_world(alpha, y_wc, z_wc, mark = "R1") {
    place_panel(alpha, y_wc, z_wc) screen_plate_in_local(mark);
}

// 前后角不同半径的对称圆角矩形（中心在原点）：hull 四个角圆，左右/上下外公切线严格竖直/水平
module rrect2_var_r(w, d, r_rear, r_front) {
    $fn = 64;
    hull() {
        for (sx = [-1, 1]) {
            translate([sx * (w / 2 - r_rear), -d / 2 + r_rear]) circle(r = r_rear);
            translate([sx * (w / 2 - r_front), d / 2 - r_front]) circle(r = r_front);
        }
    }
}

// ---- 带底边小倒角的圆角底座坯（X 居中，Y 从 Y_rear 到 Y_rear+D；r 为后角半径，r_front 为前角半径） ----
module plinth_blank(W, Y_rear, D, H, r, ch = 0.5, r_front = -1) {
    $fn = 64;
    rf = r_front > 0 ? r_front : r;
    yc = Y_rear + D / 2;
    if (ch <= 0.001) {
        translate([0, yc, 0]) linear_extrude(H) rrect2_var_r(W, D, r, rf);
    } else {
        hull() {
            translate([0, yc, 0]) linear_extrude(0.01) rrect2_var_r(W - 2 * ch, D - 2 * ch, max(r - ch, 0.4), max(rf - ch, 0.4));
            translate([0, yc, ch]) linear_extrude(H - ch) rrect2_var_r(W, D, r, rf);
        }
    }
}

// 底座公共减法特征：板坑、散热孔、Type-C 圆角矩形开口、底部 4 颗 M2 藏头深井、脚垫槽、底面内刻
// pocket_floor_z_abs：板坑底所在的绝对 Z（默认使用底座坑底 pcb_floor_z）
// y_pk_lo_abs：板坑后端内壁绝对 Y（默认 -999 时取 Y_rear_base + pcb_rear_corridor；指定后板坑位置不随底板后沿外挑移动）
module base_common_cut(W_base, Y_rear_base, D_base, H_b, boss_x = 23.0, boss_yr = -19.0, boss_yf = 14.0, mark = "R1",
                       do_pocket = true, do_vents = true, do_typec = true, do_lock = true, do_feet = true, do_sign = true,
                       do_inner_sign = true,
                       pocket_floor_z_abs = -999, pocket_cy_abs = -999,
                       y_pk_lo_abs = -999) {
    Y_front_base = Y_rear_base + D_base;
    pfz = pocket_floor_z_abs < -100 ? pcb_floor_z : pocket_floor_z_abs;
    y_pk_lo = y_pk_lo_abs > -900 ? y_pk_lo_abs : (Y_rear_base + pcb_rear_corridor); // 板坑后端内壁 Y（后壁两侧实体肩挡住板身后端）
    y_pk_hi = y_pk_lo + pcb_pocket_w;               // 板坑前端内壁 Y（前后净距 22.8 紧配卡板）
    pcy = pocket_cy_abs < -100 ? (y_pk_lo + pcb_pocket_w / 2) : pocket_cy_abs;
    pocket_top_z = pocket_floor_z_abs < -100 ? H_b : (pfz + 8.0); // 指定自定义坑底时向上贯通腔体

    if (do_pocket)
        translate([-pcb_pocket_l / 2, pocket_cy_abs < -100 ? y_pk_lo : (pcy - pcb_pocket_w / 2), pfz])
            cube([pcb_pocket_l, pcb_pocket_w, (pocket_top_z - pfz) + 0.2]);

    if (do_vents) {
        // 按评审更正「不是 1 个透气，而是 1 个杠」：透气窗内的分隔筋由 2 根改为 1 根居中筋（杠）
        // 透气窗总宽 13.0mm × 长 14.0mm（沿板坑中心 pcy 居中），中间留 2.5mm 宽筋（X ∈ [-1.25, +1.25]），
        // 左右各开 5.25 × 14.0mm 两格通透孔（透气面积 147 mm²，优于原 3 槽 105 mm²；中筋连接前后地板）
        vent_l = 14.0;
        vent_rib_w = 2.5;
        vent_w_total = 13.0;
        for (sx = [-1, 1]) {
            x_outer = sx * (vent_w_total / 2);
            x_inner = sx * (vent_rib_w / 2);
            translate([min(x_outer, x_inner), pcy - vent_l / 2, -0.2])
                cube([abs(x_outer - x_inner), vent_l, pfz + 0.4]);
        }
    }

    if (do_typec) {
        y_tc_hi = y_pk_lo + 0.15;     // 贯入板坑后端内壁 0.15mm，保证无残膜且 Type-C 凸尾伸入让位
        y_tc_lo = Y_rear_base - 1.0;  // 贯穿后壁到外侧
        // Type-C 圆角矩形开口：宽 10.8 × 高 4.8 × R1.5（配实测 8.8×2.9 插头），整体下移至中心 Z=4.4+dz_tc
        // （范围 Z 2.0~6.8 + dz_tc）：底边 2.0mm 略低于板坑底 2.4mm（低 0.4mm）让贴底 Type-C 平插无坎，
        // 下方仍留 2.0mm 实体底板；走廊纵深仅 2.5mm 悬桥更短；顶梁厚 R1/R2 3.2mm、R3 2.2mm，7.8mm 短桥接免支撑。
        dz_tc = pfz - pcb_floor_z;
        $fn = 72;
        translate([0, y_tc_hi, 4.4 + dz_tc])
            rotate([90, 0, 0])
                linear_extrude(y_tc_hi - y_tc_lo)
                    rrect2(10.8, 4.8, 1.5);
    }

    if (do_lock)
        for (x = [-boss_x, boss_x], y = [boss_yr, boss_yf]) {
            translate([x, y, -0.1]) cylinder(h = (H_b - 2.2) + 0.1, d = 4.4, $fn = 48);
            translate([x, y, H_b - 2.2 - 0.05]) cylinder(h = 2.2 + 0.3, d = 2.3, $fn = 48);
        }

    if (do_feet)
        for (x = [-14.8, 14.8], y = [Y_rear_base + 6.5, Y_front_base - 6.5])
            translate([x, y, -0.1]) cylinder(h = 0.9, d = 7.5, $fn = 48);

    if (do_sign)
        translate([0, Y_rear_base + 3.6, -0.01])
            linear_extrude(0.41)
                mirror([1, 0, 0]) text(str("rocinn ", mark), size = 2.6, halign = "center", valign = "center");

    // 底座内部型号+作者内刻：内腔侧翼内顶面平台（Z = H_b，主板坑外侧 9.2mm 宽走廊中心 X=+13.8），
    // 自内顶面向下粗体刻入 0.6mm（0.2mm 层高正好 3 层，顶面凹字减材打印零悬垂），装配后藏于壳内。
    // 避开板坑(|X|<9.2)、底部螺丝深井(|X|>20.8)、Type-C 通道(|X|<7)与前侧屏板定位槽(Y>14.7)。
    if (do_inner_sign) {
        $fn = 40;
        translate([13.8, -3.2, H_b - 0.6])
            rotate([0, 0, 90])
                linear_extrude(0.6 + 0.02)
                    text(str(mark, "  rocinn"), size = 4.2, font = "Liberation Sans:style=Bold", halign = "center", valign = "center");
    }
}

// screen_plate 底部嵌入 base 顶面的定位槽（前内壁与外壳前唇内面 pz=-0.12 齐平，无薄壁）
module plate_socket_cut(alpha, y_wc, z_wc) {
    place_panel(alpha, y_wc, z_wc)
        translate([-0.25, -0.5, -0.12])
            cube([plate_l + 0.5, 2.2 - (-0.5), 3.4 - (-0.12)]);
}

// ---- Super Mini 转换补片：把 24.0 板坑补成约 22.6 坑长（打印态 1.4mm 厚平片贴床） ----
module supermini_spacer_print() {
    $fn = 48;
    linear_extrude(1.4)
        union() {
            translate([-8.9, -3.5]) square([17.8, 3.5]);
            translate([-4.0, -6.2]) square([8.0, 2.8]); // 抠手耳，装后低于底座顶面
        }
}

module supermini_spacer_in_base() {
    // 历史留档（旧 24.0 板坑兼容 Pro Mini 时的 +Y 端补片）；当前 22.8 紧配坑 Super Mini 直装无需调用
    y_hi = 3.5 - 0.05;
    translate([0, y_hi - 1.4, pcb_floor_z])
        rotate([-90, 0, 0])
            supermini_spacer_print();
}

// ---- 楔形斜壳实心外坯（上盖与一体化底板共用同一外轮廓源） ----
module wedge_outer_blank(alpha, y_wc, z_wc, W_shell, py_top, Y_rear, front_proud, z_shell_bot,
                         r_shell = 6, r_rear = 6, rf_edge = 1.5, fn = 48) {
    $fn = fn;
    py_bot = -10;
    intersection() {
        place_panel(alpha, y_wc, z_wc)
            panel_prism(20, (py_bot + py_top) / 2, W_shell, py_top - py_bot, r_shell,
                        -front_proud, 42, rf = rf_edge, fn = fn);
        translate([0, Y_rear, z_shell_bot])
            linear_extrude(200)
                rear_round_2d(W_shell, r_rear, fn = fn);
    }
}

// 上盖实心外坯在指定水平面 Z = z_cut 处的二维截面轮廓（不含内腔与导槽内孔，仅外边界）
module wedge_outer_section_2d(alpha, y_wc, z_wc, W_shell, py_top, Y_rear, front_proud, z_shell_bot,
                              r_shell, r_rear, rf_edge, z_cut, fn = 48) {
    projection(cut = true)
        translate([0, 0, -z_cut])
            wedge_outer_blank(alpha, y_wc, z_wc, W_shell, py_top, Y_rear, front_proud, z_shell_bot,
                              r_shell = r_shell, r_rear = r_rear, rf_edge = rf_edge, fn = fn);
}

// 一体化平齐底板外坯：底板外轮廓完全由上盖结合面截面生成，与上盖衔接处大小一致、四角弧度完全重合
//   lip = 0（默认）：顶面外轮廓 = 上盖外坯在 Z = H_b 的截面原样直拉，四边平齐（0 外挑）、四角曲线逐点重合；
//   lip > 0：可选等距外挑量（预研对比用）。
//   底面内收 ch 形成底部小倒角（R1/R2 ch=0.5、R3 ch=0.6），保证 Z=0 平整贴床免支撑，顶面 Z=H_b 无倒角保证接缝严密贴合。
module matched_plinth_blank(alpha, y_wc, z_wc, W_shell, py_top, Y_rear, front_proud, z_shell_bot, H_b,
                            r_shell, r_rear, rf_edge, lip = 0.0, ch = 0.5, fn = 48) {
    module sec2d() {
        wedge_outer_section_2d(alpha, y_wc, z_wc, W_shell, py_top, Y_rear, front_proud, z_shell_bot,
                               r_shell, r_rear, rf_edge, H_b, fn);
    }
    module fp(d) {
        dd = lip + d;
        if (abs(dd) < 0.000001)
            sec2d();
        else
            offset(delta = dd, $fn = 96) sec2d();
    }
    if (ch <= 0.001) {
        linear_extrude(H_b) fp(0);
    } else {
        hull() {
            linear_extrude(0.01) fp(-ch);
            translate([0, 0, ch]) linear_extrude(H_b - ch) fp(0);
        }
    }
}

// ---- 楔形斜壳核心（打印态底面 z=0 贴床；导槽、内腔、前窗、侧柱螺丝孔） ----
// boss_x / boss_yr / boss_yf 同时传给底座保证孔位一一对齐
module wedge_shell_core(
    alpha, y_wc, z_wc,
    W_shell, py_top, Y_rear, front_proud,
    z_shell_bot, H_b,
    r_shell = 6, r_rear = 6, rf_edge = 1.5,
    top_t = 2.4, rear_t = 2.2,
    win_w = 28.6, win_h = 17.2, win_r = 2.5, win_ch = 0.5,
    win_cy_pos = win_cy,
    side_wall_in_x = 1.6,
    boss_x = 23.0, boss_yr = -19.0, boss_yf = 14.0,
    pilot_depth = 9.5,
    rear_vent_z0 = -999,
    rear_vents = true,
    rear_vent_style = "slot",  // slot | round
    ring_w = 0, ring_h = 0, ring_r = 0, ring_depth = 0,
    chin_l = 0, chin_py = 5.0, chin_w = 1.1, chin_d = 0.6, chin_x = 20,
    dot_r = 0, dot_x = 30, dot_py = 5.0, dot_depth = 0.8,
    seal = false,
    mat_step_w = 0, mat_step_h = 0, mat_step_r = 0, mat_step_d = 0,
    side_vent_y = 0, side_vent_z = 0, side_vent_on = false,
    front_mark_text = "",
    inner_sign_mark = "",
    do_inner_sign = true
) {
    $fn = 56;
    py_bot = -10;

    module outer_blank() {
        wedge_outer_blank(alpha, y_wc, z_wc, W_shell, py_top, Y_rear, front_proud, z_shell_bot,
                          r_shell, r_rear, rf_edge, 48);
    }

    module inner_cavity_cut() {
        intersection() {
            place_panel(alpha, y_wc, z_wc)
                translate([side_wall_in_x, -40, -0.12])
                    cube([plate_l - 2 * side_wall_in_x, (py_top - top_t) - (-40), 95]);
            translate([-100, Y_rear + rear_t, -50])
                cube([200, 200, 400]);
        }
    }

    module side_grooves_cut() {
        // 左右斜向导槽：宽 3.44mm（屏板 3.2 + 单边 0.12），导槽侧壁外侧至 |X|=20.18（板边背隙 0.18mm、入槽深仍 1.6mm），下开口直通壳底
        place_panel(alpha, y_wc, z_wc) {
            translate([-0.18, -60, -0.12])
                cube([side_wall_in_x + 0.18 + 0.05, (py_top - top_t) - (-60), 3.44]);
            translate([plate_l - side_wall_in_x - 0.05, -60, -0.12])
                cube([0.18 + side_wall_in_x + 0.05, (py_top - top_t) - (-60), 3.44]);
        }
    }

    module front_window_cut() {
        place_panel(alpha, y_wc, z_wc)
            translate([20, win_cy_pos, 0]) {
                translate([0, 0, -front_proud - 1])
                    linear_extrude(front_proud + 12) rrect2(win_w, win_h, win_r);
                if (win_ch > 0.01)
                    hull() {
                        translate([0, 0, -front_proud - 0.05])
                            linear_extrude(0.01) rrect2(win_w + 2 * win_ch + 0.1, win_h + 2 * win_ch + 0.1, win_r + win_ch);
                        translate([0, 0, -front_proud + win_ch])
                            linear_extrude(0.01) rrect2(win_w, win_h, win_r);
                    }
            }
    }

    // 正脸盲槽类细节（全部开在斜面外壳 pz ∈ [-front_proud, -front_proud+depth]，底面法线朝外上，免支撑，不打通内腔）
    module front_face_details_cut() {
        place_panel(alpha, y_wc, z_wc) {
            // 撞色框圈环槽（盲槽：外圈单边放 0.08 装配间隙，内圈与视窗齐平，深 ring_depth）
            if (ring_w > 0)
                translate([20, win_cy_pos, -front_proud - 0.05])
                    linear_extrude(ring_depth + 0.05)
                        difference() {
                            rrect2(ring_w + 0.16, ring_h + 0.16, ring_r + 0.08);
                            rrect2(win_w, win_h, win_r);
                        }

            // 下巴细横条嵌件盲槽（外轮廓单边放 0.08 间隙，深 chin_d，配 0.8mm 平打 inlay bar）
            if (chin_l > 0)
                translate([chin_x, chin_py, -front_proud - 0.05])
                    linear_extrude(chin_d + 0.05)
                        rrect2(chin_l + 0.16, chin_w + 0.16, (chin_w + 0.16) / 2);

            // 圆点嵌件盲槽（单边放 0.06 间隙，深 dot_depth，盲底不开穿）
            if (dot_r > 0)
                translate([dot_x, dot_py, -front_proud - 0.05])
                    linear_extrude(dot_depth + 0.05)
                        circle(r = dot_r + 0.06, $fn = 48);

            // 装裱卡纸内框台阶（浅盲槽，环外矩形减内窗，深 mat_step_d）
            if (mat_step_w > 0)
                translate([20, win_cy_pos, -front_proud - 0.05])
                    linear_extrude(mat_step_d + 0.05)
                        difference() {
                            rrect2(mat_step_w, mat_step_h, mat_step_r);
                            rrect2(win_w, win_h, win_r);
                        }

            // 方印章嵌件盲槽（4.2×4.2 R0.6 深 0.8：不嵌件时为小方框暗款，嵌入 seal.stl 即为朱砂方印）
            if (seal)
                translate([32.0, 6.2, -front_proud - 0.05])
                    linear_extrude(0.8 + 0.05)
                        rrect2(4.2, 4.2, 0.6);

            // 可选正面极浅型号凹刻（默认空，正面无字）
            if (front_mark_text != "")
                translate([20, 5.5, -front_proud - 0.05])
                    linear_extrude(0.35 + 0.05)
                        text(front_mark_text, size = 2.6, halign = "center", valign = "center");
        }
    }

    // 侧壁后翼区竖直细散热槽（位于导槽后方的实体后翼区，避开导槽与 4 根螺丝柱；槽宽 1.4mm 短桥免支撑）
    module side_vents_cut() {
        if (side_vent_on) {
            w_y = 1.4;
            h_z = 11.0;
            X_in = 20 - side_wall_in_x; // 18.4：内腔侧壁 X 半宽
            for (s = [-1, 1])
                for (dy = [-3.8, 0, 3.8]) {
                    x_lo = s > 0 ? (X_in - 0.4) : (-W_shell / 2 - 1.0);
                    x_hi = s > 0 ? (W_shell / 2 + 1.0) : (-X_in + 0.4);
                    translate([x_lo, side_vent_y + dy, side_vent_z - h_z / 2])
                        rotate([0, 0, 90]) rotate([90, 0, 0]) // (u,v,w) -> (w,u,v)：u->Y, v->Z, w->X
                            linear_extrude(x_hi - x_lo)
                                translate([-w_y / 2, 0]) square([w_y, h_z]);
                }
        }
    }

    module boss_pilot_cut() {
        if (boss_x > 0)
            for (x = [-boss_x, boss_x], y = [boss_yr, boss_yf])
                translate([x, y, z_shell_bot - 0.2])
                    cylinder(h = pilot_depth + 0.2, d = 2.0, $fn = 40);
    }

    module rear_vent_cut() {
        if (rear_vents) {
            z0 = rear_vent_z0 > -100 ? rear_vent_z0 : (z_shell_bot + 7.5);
            for (x = [-11, -5.5, 0, 5.5, 11])
                if (rear_vent_style == "round") {
                    translate([x, Y_rear - 0.5, z0 + 5.0])
                        rotate([-90, 0, 0]) cylinder(h = rear_t + 1.0, d = 2.2, $fn = 32);
                } else {
                    translate([x, Y_rear + rear_t + 0.5, z0])
                        rotate([90, 0, 0]) // (u,v,w)->(u,-w,v)：v->+Z，w 挤出沿 -Y 穿过后壁
                            linear_extrude(rear_t + 1.0)
                                hull() {
                                    translate([0, 1.0]) circle(r = 1.0, $fn = 24);
                                    translate([0, 8.0]) circle(r = 1.0, $fn = 24);
                                }
                }
        }
    }

    // 斜壳（盖子）内部型号+作者内刻：刻在后壁内侧面（Y = Y_rear + rear_t）散热孔上方净带中心，
    // 粗体向内壁厚度内凹入 0.6mm（壁厚 2.2mm 余约 1.6mm），不向腔内凸出、不穿壁、外表面不变。
    module inner_rear_sign_cut() {
        if (do_inner_sign && inner_sign_mark != "") {
            y_in_rear = Y_rear + rear_t;
            py_i = py_top - top_t;
            pz_rear_top = (y_wc - y_in_rear - sin(alpha) * (py_i - win_cy)) / cos(alpha);
            z_in_rear_top = z_wc + cos(alpha) * (py_i - win_cy) - sin(alpha) * pz_rear_top;
            z0_v = rear_vent_z0 > -100 ? rear_vent_z0 : (z_shell_bot + 7.5);
            vent_top_z = z0_v + (rear_vent_style == "round" ? 6.1 : 9.0);
            z_mid = (vent_top_z + z_in_rear_top) / 2;
            $fn = 40;
            translate([0, y_in_rear + 0.01, z_mid])
                mirror([1, 0, 0]) rotate([90, 0, 0])
                    linear_extrude(0.6 + 0.02)
                        text(str(inner_sign_mark, "  rocinn"), size = 4.2, font = "Liberation Sans:style=Bold", halign = "center", valign = "center");
        }
    }

    difference() {
        union() {
            difference() {
                outer_blank();
                inner_cavity_cut();
            }
        }
        side_grooves_cut();
        front_window_cut();
        front_face_details_cut();
        side_vents_cut();
        boss_pilot_cut();
        rear_vent_cut();
        inner_rear_sign_cut();
    }
}

// 外壳世界 -> 打印坐标（底面落在 Z=0 平面上）
module to_print_base(z_base_top_world, H_b_world_unused = 0) {
    translate([0, 0, -z_base_top_world]) children();
}
