// C 版前面板：参考 TinyTV 2 的凸起圆角屏幕框与前置复古格栅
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
through_y0 = groove_cy - groove_w / 2 + through_inset_y;
through_l = through_x1 - through_x0;
through_w = groove_w - 2 * through_inset_y;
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
corner_r = 5;

bezel_l = 33;
bezel_w = 22;
bezel_r = 4;
bezel_raise = 0.8;
bezel_cx = (through_x0 + through_x1) / 2;
bezel_inner_l = through_l + 1;
bezel_inner_w = through_w + 1;
bezel_inner_r = 1.5;

grille_n = 7;
grille_w = 1.2;
grille_h = 4;
grille_pitch = 2;
grille_cy = 8.3;

module rounded_rect(l, w, r)
    translate([r, r])
        offset(r = r) square([l - 2 * r, w - 2 * r]);

module footprint()
    rounded_rect(outer_l, outer_w, corner_r);

module bezel_ring()
    difference() {
        rounded_rect(bezel_l, bezel_w, bezel_r);
        translate([(bezel_l - bezel_inner_l) / 2, (bezel_w - bezel_inner_w) / 2])
            rounded_rect(bezel_inner_l, bezel_inner_w, bezel_inner_r);
    }

module grille_slot(x)
    hull()
        for (y = [grille_cy - grille_h / 2 + grille_w / 2,
                  grille_cy + grille_h / 2 - grille_w / 2])
            translate([x, y]) circle(d = grille_w);

sign_text = "rocinn";
sign_size = 3.5;
sign_depth = 0.5;

$fn = 64;

difference() {
    union() {
        linear_extrude(outer_h) footprint();
        translate([bezel_cx - bezel_l / 2, groove_cy - bezel_w / 2, -bezel_raise])
            linear_extrude(bezel_raise + 0.05) bezel_ring();
    }

    translate([groove_x0 + (groove_l - pocket_l) / 2,
               groove_cy + groove_w / 2, outer_h - pocket_d])
        cube([pocket_l, pocket_w, pocket_d + 0.01]);
    translate([through_x0, through_y0, -bezel_raise - 0.01])
        cube([through_l, through_w, outer_h + bezel_raise + 0.02]);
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
            text("C", size = sign_size, halign = "center", valign = "center");

    for (i = [0 : grille_n - 1])
        translate([20 + (i - (grille_n - 1) / 2) * grille_pitch, 0, -0.01])
            linear_extrude(outer_h + 0.02) grille_slot(0);
}
