// A 版前面板：优化外轮廓；四角合壳孔对齐 B/C 的 ⌀3.5×深1.2 正面沉孔，其余屏幕/背坑参数保持原样
outer_l = 40;
outer_w = 42;
outer_h = 3.2;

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

sign_text = "rocinn";
sign_size = 3.5;
sign_depth = 0.5;

$fn = 64;

difference() {
    panel_blank();

    translate([groove_x0 + (groove_l - pocket_l) / 2,
               groove_cy + groove_w / 2,
               outer_h - pocket_d])
        cube([pocket_l, pocket_w, pocket_d + 0.01]);

    translate([through_x0, groove_cy - groove_w / 2 + through_inset_y, -0.01])
        cube([through_x1 - through_x0,
              groove_w - 2 * through_inset_y,
              outer_h + 0.02]);

    translate([through_x1, groove_cy - groove_w / 2, outer_h - step_d])
        cube([groove_x0 + groove_l - through_x1, groove_w, step_d + 0.01]);

    for (c = [[hole_cx + pit_bl[0], hole_cy_bot + pit_bl[1]],
              [hole_cx2 + pit_br[0], hole_cy_bot + pit_br[1]],
              [hole_cx, hole_cy_top + pit_tl[1]],
              [hole_cx2 + pit_tr[0], hole_cy_top + pit_tr[1]]])
        translate([c[0], c[1], outer_h - hole_depth])
            cylinder(h = hole_depth + 0.01, r = hole_r);

    for (x = [screw_edge, outer_l - screw_edge], y = [screw_y, outer_w - screw_y]) {
        translate([x, y, -0.01])
            cylinder(h = outer_h + 0.02, d = screw_dia);
        translate([x, y, -0.01])
            cylinder(h = front_cbore_depth + 0.02, d = front_cbore_dia);
    }

    // 背面（内侧）防伪凹刻：装配后藏于腔体内，从内侧正视可读
    translate([outer_l / 2, 4, outer_h - sign_depth - 0.01])
        linear_extrude(sign_depth + 0.02)
            text(sign_text, size = sign_size, halign = "center", valign = "center");

    // 版本内刻：背面（内侧），混盘打印时可区分 A/B/C 零件
    translate([outer_l / 2 + 12, 4, outer_h - sign_depth - 0.01])
        linear_extrude(sign_depth + 0.02)
            text("A", size = sign_size, halign = "center", valign = "center");
}
