// D2_tv · 外伸天线小电视 前面板：基于 A_shape_only 重做正面，底座与上盖外部结构沿用 A
// 外伸短粗 V 天线（顶边 +4.0 mm，最高点 46.0 mm，全板厚一体成形）
// 标准打印件只有这一件 display_shim.stl（part="all"）；part="trim" 仅供三维分色预览辅助层使用（与主体有饰圈 0.10mm / 天线帽 0.05mm 咬合重叠，勿单独打印或叠打）。
// AMS 双色打印用 ams_parts/body.stl（part="body"）与 ams_parts/trim.stl（part="ams_trim"，已扣除主体重叠层）：两分件零重叠、体积和等于一体件。
// 局部坐标与 A 完全一致：x 0..40，y 0..42（装配后向上），z=0 为正面，z=3.2 为背面贴合面。
// 打印方向：背面外框贴床、正面浮雕朝上；所有浮雕与天线均在 XY 平面生长，无需支撑。
// 单喷头顶面换色：0.2mm 首层/层高时，在第 23 层前（Z≈4.4mm）暂停换色，最后 0.4mm 同时染饰圈与天线帽。

part = "all";          // "all" 一体打印件（默认）| "body"/"ams_trim" AMS 双色打印分件 | "trim" 分色预览辅助层（不单独打印）
antenna_mode = 1;      // D2 固定默认：0 内嵌浮雕天线 | 1 外伸天线

outer_l = 40;
outer_w = 42;
outer_h = 3.2;
corner_r = 4;
edge_chamfer = 0.6;

groove_l = 31;
groove_w = 14.4;
win_margin_x = 2.5;
groove_x0 = outer_l - groove_l - win_margin_x;
groove_cy = 22;

step_l = 4;
step_d = 1.7;
through_inset_x = 0.75;
through_inset_y = 0.15;
through_x0 = groove_x0 + through_inset_x;
through_x1 = groove_x0 + groove_l - step_l - through_inset_x;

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

hole_cx = through_x0 + hole_gap_x;
hole_cx2 = through_x1 + hole_gap_x2;
hole_cy_top = groove_cy + groove_w / 2 + hole_gap_y + hole_r;
hole_cy_bot = groove_cy - groove_w / 2 - hole_gap_y - hole_r;

screw_dia = 2.3;
screw_edge = 3;
screw_y = 4.15;
front_cbore_dia = 3.5;  // 与 B/C 一致：正面合壳螺丝沉孔
front_cbore_depth = 1.2;

// 小电视比例：围绕原屏幕中心 (20, 22)，屏幕穿透口不动
body_l = 34.6;
body_w = 29.2;
body_r = 6.2;
body_relief = 0.85;

trim_inner_l = 32.2;
trim_inner_w = 26.8;
trim_inner_r = 5.0;
antenna_body_top = 1.2; // 主体天线顶面距原正面 1.2mm：背面贴床打印时正好在 4.4mm 高度
trim_top = 1.6;         // 分色层顶面距原正面 1.6mm：最后 0.4mm（2 层）同时染饰圈与天线帽

module rrect(l, w, r) {
    translate([r, r]) offset(r = r) square([l - 2 * r, w - 2 * r]);
}

module centered_rrect(cx, cy, l, w, r) {
    translate([cx - l / 2, cy - w / 2]) rrect(l, w, r);
}

module capsule2d(p1, p2, r) {
    hull() {
        translate(p1) circle(r = r);
        translate(p2) circle(r = r);
    }
}

module footprint() {
    translate([corner_r, corner_r])
        offset(r = corner_r)
            square([outer_l - 2 * corner_r, outer_w - 2 * corner_r]);
}

module panel_slice(z, inset = 0) {
    translate([0, 0, z]) linear_extrude(0.01)
        if (inset > 0) offset(delta = -inset) footprint();
        else footprint();
}

module panel_blank() {
    hull() {
        panel_slice(0, edge_chamfer);
        panel_slice(edge_chamfer);
    }
    translate([0, 0, edge_chamfer])
        linear_extrude(outer_h - edge_chamfer) footprint();
}

module antenna_shapes_2d() {
    if (antenna_mode == 0) {
        // 顶端最高 40.82mm，留在 42mm 核心外廓内，并远离顶部角孔
        capsule2d([15.3, 33.8], [11.5, 39.5], 0.95);
        capsule2d([24.7, 33.8], [28.5, 39.5], 0.95);
        translate([11.5, 39.5]) circle(r = 1.32);
        translate([28.5, 39.5]) circle(r = 1.32);
    } else {
        // 顶端最高 46.00mm：伸出 A 顶边 4.0mm，短粗杆宽 2.16mm
        capsule2d([15.3, 33.8], [10.6, 44.62], 1.08);
        capsule2d([24.7, 33.8], [29.4, 44.62], 1.08);
        translate([10.6, 44.62]) circle(r = 1.38);
        translate([29.4, 44.62]) circle(r = 1.38);
    }
}

module antenna_caps_2d() {
    if (antenna_mode == 0) {
        capsule2d([15.3, 33.8], [11.5, 39.5], 0.66);
        capsule2d([24.7, 33.8], [28.5, 39.5], 0.66);
        translate([11.5, 39.5]) circle(r = 1.06);
        translate([28.5, 39.5]) circle(r = 1.06);
    } else {
        capsule2d([15.3, 33.8], [10.6, 44.62], 0.78);
        capsule2d([24.7, 33.8], [29.4, 44.62], 0.78);
        translate([10.6, 44.62]) circle(r = 1.12);
        translate([29.4, 44.62]) circle(r = 1.12);
    }
}

module body_geometry() {
    union() {
        panel_blank();

        // 小电视圆角机身浮雕
        translate([0, 0, -body_relief - 0.05])
            linear_extrude(body_relief + 0.35)
                centered_rrect(20, 22, body_l, body_w, body_r);

        // 两只短脚浮雕：不下探到 y<0，保持底座支承 footprint 不变
        for (fx = [11.2, 28.8])
            translate([0, 0, -body_relief - 0.05])
                linear_extrude(body_relief + 0.4)
                    centered_rrect(fx, 6.4, 6.0, 2.6, 1.1);

        // 天线与底板连成一个平面零件；外伸段也贯通全板厚，平放打印无悬空
        if (antenna_mode == 0)
            translate([0, 0, -antenna_body_top])
                linear_extrude(antenna_body_top + 0.4) antenna_shapes_2d();
        else
            translate([0, 0, -antenna_body_top])
                linear_extrude(antenna_body_top + outer_h) antenna_shapes_2d();
    }
}

module trim_geometry() {
    // 分色顶层：相对主体最高结构（1.2mm）再高 0.4mm；暂停在第 23 层换色即可一次染到位。
    union() {
        difference() {
            translate([0, 0, -trim_top])
                linear_extrude(trim_top - body_relief + 0.05)
                    centered_rrect(20, 22, body_l, body_w, body_r);
            translate([0, 0, -trim_top - 0.1])
                linear_extrude(trim_top + 0.2)
                    centered_rrect(20, 22, trim_inner_l, trim_inner_w, trim_inner_r);
        }
        translate([0, 0, -trim_top])
            linear_extrude(trim_top - antenna_body_top + 0.05) antenna_caps_2d();
    }
}

module all_features_union() {
    union() {
        body_geometry();
        trim_geometry();
    }
}

sign_text = "rocinn";
sign_size = 3.5;
sign_depth = 0.5;
$fn = 64;

module shim_cutouts() {
    // A 原件坑、屏幕穿透阶梯与屏幕固定圆坑全部原样保留
    translate([groove_x0 + (groove_l - pocket_l) / 2,
               groove_cy + groove_w / 2, outer_h - pocket_d])
        cube([pocket_l, pocket_w, pocket_d + 0.01]);

    translate([through_x0, groove_cy - groove_w / 2 + through_inset_y, -2])
        cube([through_x1 - through_x0,
              groove_w - 2 * through_inset_y, outer_h + 2.02]);

    translate([through_x1, groove_cy - groove_w / 2, outer_h - step_d])
        cube([groove_x0 + groove_l - through_x1, groove_w, step_d + 0.01]);

    for (c = [[hole_cx + pit_bl[0], hole_cy_bot + pit_bl[1]],
              [hole_cx2 + pit_br[0], hole_cy_bot + pit_br[1]],
              [hole_cx, hole_cy_top + pit_tl[1]],
              [hole_cx2 + pit_tr[0], hole_cy_top + pit_tr[1]]])
        translate([c[0], c[1], outer_h - hole_depth])
            cylinder(h = hole_depth + 0.01, r = hole_r);

    // 四角合壳锁孔：中心 (3/37, 4.15/37.85) 不动，通孔 ⌀2.3 + 正面 ⌀3.5×深1.2 沉孔（与 B/C 一致）
    for (x = [screw_edge, outer_l - screw_edge], y = [screw_y, outer_w - screw_y]) {
        translate([x, y, -2]) cylinder(h = outer_h + 2.02, d = screw_dia);
        translate([x, y, -0.01])
            cylinder(h = front_cbore_depth + 0.02, d = front_cbore_dia);
    }

    // 下巴浅装饰槽 + 非贯通状态点，不打通屏幕背部空间
    capsule_cut_y = 11.3;
    for (sx = [14.2, 25.8])
        translate([0, 0, -body_relief - 0.02])
            linear_extrude(0.47)
                capsule2d([sx - 1.65, capsule_cut_y], [sx + 1.65, capsule_cut_y], 0.42);
    translate([20, capsule_cut_y, -body_relief - 0.02])
        cylinder(h = 0.62, r = 0.8);

    // 内侧防伪与版本字母
    translate([outer_l / 2, 4, outer_h - sign_depth - 0.01])
        linear_extrude(sign_depth + 0.02)
            text(sign_text, size = sign_size, halign = "center", valign = "center");
    translate([outer_l / 2 + 12, 4, outer_h - sign_depth - 0.01])
        linear_extrude(sign_depth + 0.02)
            text("D2", size = sign_size, halign = "center", valign = "center");
}

if (part == "trim") {
    trim_geometry();
} else if (part == "body") {
    difference() {
        body_geometry();
        shim_cutouts();
    }
} else if (part == "ams_trim") {
    // AMS 打印分件：饰圈环 + 天线帽，扣除与主体重叠的咬合层（饰圈 0.10mm / 天线帽 0.05mm），与 part="body" 严格互补不重叠
    difference() {
        difference() {
            trim_geometry();
            body_geometry();
        }
        shim_cutouts();
    }
} else {
    difference() {
        all_features_union();
        shim_cutouts();
    }
}
