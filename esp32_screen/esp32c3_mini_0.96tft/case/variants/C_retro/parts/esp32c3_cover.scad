// C 版盖子：参考 TinyTV 2 的复古圆润机身与四个胶囊形格栅
outer_l = 40;
base_w = 45;
box_h = 42;
base_t = 6.3;
floor_z = base_t;
shrink_y = 1;
back_t = 0.8;
right_t = 2.5;
front_y = back_t + base_w - shrink_y;

pit_dia = 2;
pit_depth = 2;
pit_edge = 2;
pit_dy = 3.15;
pit_z = box_h - pit_dy;
bpit_dia = 2;
bpit_depth = 2;
bpit_x = 3.15;
bpit_y0 = 2.95;

win_n = 4;
win_l = 20;
win_h = 2.2;
win_z0 = floor_z;
win_y0 = back_t + base_t;
win_y = win_y0 + (front_y - win_y0 - win_l) / 2;
win_gap = (box_h - win_z0 - win_n * win_h) / (win_n + 1);

corner_r = 5;
edge_chamfer = 0.8;

module clip_profile()
    hull() {
        translate([0, -0.01]) square([outer_l, 0.01]);
        translate([corner_r, box_h - corner_r]) circle(corner_r);
        translate([outer_l - corner_r, box_h - corner_r]) circle(corner_r);
    }

module profile_slice(y, inset = 0)
    translate([0, y, 0])
        rotate([90, 0, 0])
            linear_extrude(0.01)
                if (inset > 0)
                    offset(delta = -inset) clip_profile();
                else
                    clip_profile();

module end_chamfer_clip() {
    hull() {
        profile_slice(0.01, edge_chamfer);
        profile_slice(edge_chamfer + 0.01);
    }
    translate([0, front_y, 0])
        rotate([90, 0, 0])
            linear_extrude(front_y - edge_chamfer) clip_profile();
}

module capsule_slot(x0, depth, y0, z0) {
    r = win_h / 2;
    hull()
        for (y = [y0 + r, y0 + win_l - r])
            translate([x0, y, z0 + r])
                rotate([0, 90, 0])
                    cylinder(h = depth, r = r);
}

$fn = 64;

difference() {
    intersection() {
        union() {
            translate([outer_l - base_t, back_t, floor_z])
                cube([base_t, base_t, box_h - floor_z]);
            translate([0, 0, floor_z])
                cube([outer_l, back_t, box_h - floor_z]);
            translate([0, 0, floor_z])
                cube([base_t, front_y, box_h - floor_z]);
            translate([outer_l - right_t, 0, floor_z])
                cube([right_t, front_y, box_h - floor_z]);
            translate([0, 0, box_h - base_t])
                cube([outer_l, front_y, base_t]);
        }
        end_chamfer_clip();
    }
    for (x = [pit_edge, outer_l - pit_edge])
        translate([x, front_y + 0.01, pit_z])
            rotate([90, 0, 0])
                cylinder(h = pit_depth + 0.01, d = pit_dia);
    for (x = [bpit_x, outer_l - bpit_x])
        translate([x, bpit_y0, floor_z - 0.01])
            cylinder(h = bpit_depth + 0.01, d = bpit_dia);
    for (i = [0 : win_n - 1]) {
        wz = win_z0 + win_gap + i * (win_h + win_gap);
        capsule_slot(-0.01, base_t + 0.02, win_y, wz);
        capsule_slot(outer_l - right_t - 0.01, right_t + 0.02, win_y, wz);
    }
}
