// F-01 · 光之色带（迪迦色彩风格，非角色面甲还原）前面板 —— 基于 A_shape_only
// 设计原则：不画头冠、眼睛或复杂胸甲；顶部只取额前水晶的六边切面突起，下方用赤红/蓝紫折线与一点计时器蓝。
// 结构约束：40×42 R4 外廓、3.2mm 背板、25.5×14.1 屏幕窗、背阶梯、背坑、屏幕盲孔、四角沉孔全部沿用 A。
// 主面板低浮雕 0.6mm，顶部水晶六棱台突起 1.2mm；全部向外生长，不削薄 z≥0 的 A 背板。
// part="all" 为一体单色/后期补色件；body/red/purple/accent 为互不重叠的常规 4 色 AMS 分件。

part = "all";

outer_l = 40;
outer_w = 42;
outer_h = 3.2;
corner_r = 4;
edge_chamfer = 0.6;

// A 屏幕与背坑参数（严格复制）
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
front_cbore_dia = 3.5;
front_cbore_depth = 1.2;

// 极简低浮雕参数
body_relief = 0.6;      // 银色浅台与三色嵌件顶面高度（局部 z=-0.6）
crystal_relief = 1.2;   // 顶部水晶六棱台突起高度（局部晶顶 z=-1.2）
moat = 0.4;             // 嵌件周边分色沟槽宽（深 0.6mm 至 z=0 背板面，不削背板）
screw_keepout_r = 2.5;  // 沉孔外保留 0.75mm 纯平压环

sign_text = "rocinn";
sign_size = 3.5;
sign_depth = 0.5;

$fn = 56;

function chamfer_pts(x0, y0, w, h, c) = [
    [x0 + c, y0], [x0 + w - c, y0], [x0 + w, y0 + c], [x0 + w, y0 + h - c],
    [x0 + w - c, y0 + h], [x0 + c, y0 + h], [x0, y0 + h - c], [x0, y0 + c]
];

module capsule2d(p1, p2, r) {
    hull() {
        translate(p1) circle(r = r);
        translate(p2) circle(r = r);
    }
}

module polyline_band(pts, r) {
    for (i = [0 : len(pts) - 2])
        capsule2d(pts[i], pts[i + 1], r);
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

module screw_keepout_2d() {
    for (x = [screw_edge, outer_l - screw_edge], y = [screw_y, outer_w - screw_y])
        translate([x, y]) circle(r = screw_keepout_r);
}

module region_clip_2d() {
    difference() {
        offset(delta = -0.75) footprint();
        screw_keepout_2d();
    }
}

// 一整块简洁切角低浮雕面板托住视窗与下方色带；上方留出大片干净银面，不做五官。
// 额前水晶轮廓：细长六边晶形（底宽 3.3mm、总高 6.8mm，位于主托台上方独立留白区）
module crystal_outer_2d() {
    polygon([
        [20.0, 39.35], [21.65, 37.75], [21.35, 34.55],
        [20.0, 32.55], [18.65, 34.55], [18.35, 37.75]
    ]);
}

module crystal_top_2d() {
    // 顶部小平面晶台（按外廓中心缩放约 46%，四周形成六面斜坡切面）
    translate([20.0, 35.95]) scale([0.46, 0.46])
        translate([-20.0, -35.95]) crystal_outer_2d();
}

module crystal_solid_internal() {
    // 六棱台锥面突起：从 z=0 银背板向外收束到 z=-1.2 晶顶，不是垂直色块拉伸
    hull() {
        translate([0, 0, -0.01]) linear_extrude(0.01) crystal_outer_2d();
        translate([0, 0, -crystal_relief]) linear_extrude(0.01) crystal_top_2d();
    }
}

module silver_plate_2d() {
    intersection() {
        region_clip_2d();
        polygon(chamfer_pts(4.5, 4.0, 31.0, 27.5, 1.8));
    }
}

// 赤红主折线：一道干净斜切带，不做多重描边
module red_raw_2d() {
    polyline_band([[7.0, 13.3], [20.0, 8.25], [33.0, 13.3]], 0.68);
}

// 蓝紫副折线：与主折线近似平行，中间留出清楚银道
module purple_raw_2d() {
    polyline_band([[6.0, 10.75], [20.0, 5.45], [34.0, 10.75]], 0.58);
}

// 一点计时器蓝：只用一个 ⌀2.1mm 小圆点作点睛，不配繁复金环与椭圆框
module accent_raw_2d() {
    translate([20.0, 11.65]) circle(r = 1.05);
}

module accent_clean_2d() {
    intersection() { accent_raw_2d(); silver_plate_2d(); }
}

module red_clean_2d() {
    difference() {
        intersection() { red_raw_2d(); silver_plate_2d(); }
        offset(delta = moat + 0.05) accent_clean_2d();
    }
}

module purple_clean_2d() {
    difference() {
        intersection() { purple_raw_2d(); silver_plate_2d(); }
        offset(delta = moat + 0.05) union() { accent_clean_2d(); red_clean_2d(); }
    }
}

module flush_clean_2d() {
    union() { accent_clean_2d(); red_clean_2d(); purple_clean_2d(); }
}

module flush_keepout_2d() {
    offset(delta = moat) flush_clean_2d();
}

module body_solid_internal() {
    difference() {
        union() {
            panel_blank();
            translate([0, 0, -body_relief])
                linear_extrude(body_relief + 0.15) silver_plate_2d();
            crystal_solid_internal();
        }
        // 分色沟槽只切主托台 0.6mm 浮雕层，刀具精确止于 z=0，不碰背板与水晶
        translate([0, 0, -body_relief - 0.01])
            linear_extrude(body_relief + 0.01) flush_keepout_2d();
    }
}

module red_solid_internal() {
    translate([0, 0, -body_relief]) linear_extrude(body_relief) red_clean_2d();
}

module purple_solid_internal() {
    translate([0, 0, -body_relief]) linear_extrude(body_relief) purple_clean_2d();
}

module accent_solid_internal() {
    translate([0, 0, -body_relief]) linear_extrude(body_relief) accent_clean_2d();
}

module final_cutouts() {
    translate([groove_x0 + (groove_l - pocket_l) / 2,
               groove_cy + groove_w / 2,
               outer_h - pocket_d])
        cube([pocket_l, pocket_w, pocket_d + 0.02]);

    translate([through_x0, groove_cy - groove_w / 2 + through_inset_y, -3])
        cube([through_x1 - through_x0,
              groove_w - 2 * through_inset_y,
              outer_h + 3.02]);

    translate([through_x1, groove_cy - groove_w / 2, outer_h - step_d])
        cube([groove_x0 + groove_l - through_x1, groove_w, step_d + 0.02]);

    for (c = [[hole_cx + pit_bl[0], hole_cy_bot + pit_bl[1]],
              [hole_cx2 + pit_br[0], hole_cy_bot + pit_br[1]],
              [hole_cx, hole_cy_top + pit_tl[1]],
              [hole_cx2 + pit_tr[0], hole_cy_top + pit_tr[1]]])
        translate([c[0], c[1], outer_h - hole_depth])
            cylinder(h = hole_depth + 0.02, r = hole_r);

    for (x = [screw_edge, outer_l - screw_edge], y = [screw_y, outer_w - screw_y]) {
        translate([x, y, -3]) cylinder(h = outer_h + 3.02, d = screw_dia);
        translate([x, y, -3]) cylinder(h = front_cbore_depth + 3.01, d = front_cbore_dia);
    }

    // 正面零新增刻字/孔洞；仅背面内侧保留 A 防伪与候选版本刻 F
    translate([outer_l / 2, 4, outer_h - sign_depth - 0.01])
        linear_extrude(sign_depth + 0.02)
            text(sign_text, size = sign_size, halign = "center", valign = "center");
    translate([outer_l / 2 + 12, 4, outer_h - sign_depth - 0.01])
        linear_extrude(sign_depth + 0.02)
            text("F", size = sign_size, halign = "center", valign = "center");
}

if (part == "body") {
    difference() { body_solid_internal(); final_cutouts(); }
} else if (part == "red") {
    difference() { red_solid_internal(); final_cutouts(); }
} else if (part == "purple") {
    difference() { purple_solid_internal(); final_cutouts(); }
} else if (part == "accent") {
    difference() { accent_solid_internal(); final_cutouts(); }
} else {
    difference() {
        union() {
            body_solid_internal();
            red_solid_internal();
            purple_solid_internal();
            accent_solid_internal();
        }
        final_cutouts();
    }
}
