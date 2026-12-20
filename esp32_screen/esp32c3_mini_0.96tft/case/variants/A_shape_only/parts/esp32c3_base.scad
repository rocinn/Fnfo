// A 版底面板：仅优化外形，板坑、走线缺口、散热孔与螺丝孔保持原样
outer_l = 40;
outer_w = 45;
outer_h = 6.3;

pocket_l = 18.4;
pocket_w = 22.6;
pocket_d = 4.5;
pocket_gap_y = 1.2;

notch_l = 10.2;
notch_bridge = 0.8;

screw_dia = 2;
screw_edge = 2;
screw_z = outer_h / 2;
screw_depth = 2;

vent_l = 14;
vent_w = 2.5;
vent_n = 3;

cbore_x = 3.15;
cbore_y = 3.15;
cbore_d1 = 2;
cbore_h1 = 2;
cbore_d2 = 4;

corner_r = 4;
edge_chamfer = 0.6;

module side_profile()
    intersection() {
        hull() {
            translate([corner_r, corner_r]) circle(corner_r);
            translate([outer_l - corner_r, corner_r]) circle(corner_r);
            translate([0, outer_h - 0.01]) square([outer_l, 0.01]);
        }
        square([outer_l, outer_h]);
    }

module base_blank()
    translate([0, outer_w, 0])
        rotate([90, 0, 0])
            linear_extrude(outer_w) side_profile();

module rear_edge_chamfers() {
    translate([0, 0, -0.01])
        linear_extrude(outer_h + 0.02) {
            polygon([[0, 0], [edge_chamfer, 0], [0, edge_chamfer]]);
            polygon([[outer_l, 0], [outer_l - edge_chamfer, 0], [outer_l, edge_chamfer]]);
        }
    translate([-0.01, 0, 0])
        rotate([0, 90, 0])
            linear_extrude(outer_l + 0.02)
                polygon([[0, 0], [-edge_chamfer, 0], [0, edge_chamfer]]);
}

sign_text = "rocinn";
sign_size = 3.5;
sign_depth = 0.5;

$fn = 64;

difference() {
    base_blank();
    rear_edge_chamfers();

    translate([(outer_l - pocket_l) / 2, pocket_gap_y, outer_h - pocket_d])
        cube([pocket_l, pocket_w, pocket_d + 0.01]);

    translate([(outer_l - notch_l) / 2, 0, outer_h - pocket_d])
        cube([notch_l, pocket_gap_y + 0.01, pocket_d - notch_bridge + 0.01]);

    for (x = [screw_edge, outer_l - screw_edge])
        translate([x, outer_w + 0.01, screw_z])
            rotate([90, 0, 0])
                cylinder(h = screw_depth + 0.01, d = screw_dia);

    vent_pitch = (pocket_l - vent_n * vent_w) / (vent_n + 1);
    for (i = [0 : vent_n - 1])
        translate([(outer_l - pocket_l) / 2 + vent_pitch + i * (vent_w + vent_pitch),
                   pocket_gap_y + (pocket_w - vent_l) / 2,
                   -0.01])
            cube([vent_w, vent_l, outer_h - pocket_d + 0.01]);

    for (x = [cbore_x, outer_l - cbore_x]) {
        translate([x, cbore_y, outer_h - cbore_h1])
            cylinder(h = cbore_h1 + 0.01, d = cbore_d1);
        translate([x, cbore_y, -0.01])
            cylinder(h = outer_h - cbore_h1 + 0.01, d = cbore_d2);
    }

    // 底面防伪凹刻：正常使用不可见，翻转后仰视可读
    translate([outer_l / 2, 35, -0.01])
        linear_extrude(sign_depth + 0.02)
            mirror([1, 0, 0])
                text(sign_text, size = sign_size, halign = "center", valign = "center");
}
