// ESP32-C3 Mini 底面板
// 外框:40 × 45 × 6.3(俯视图上方加长 1.5cm;特征均锚定底边不动)
// 板坑:18.4 × 22.6 × 深 4.5,X 居中(左右对称),
//       距底边(Y=0)1.2,顶边余量 21.2,坑底留厚 1.8
// 散热孔:4 × 14 × 2.5,打穿坑底,X 居中(左右壁 2.2),Y 在坑内均匀分布
//       (孔间及到坑上下沿各 2.52)
// 底边缺口:8.9 × 1.2,X 居中,与板坑连通到底边;
//       顶部留 0.8 悬桥,开口高 pocket_d - notch_bridge
// 顶边面坑:2 × ⌀2 × 深 2(盲坑),从 Y=outer_w 面向内打;
//       X=2/38 与垫板底角孔对齐,Z 上下居中(= outer_h/2,垫板孔距底边同值)

outer_l = 40;   // 长
outer_w = 45;   // 宽(30 基础上上方加长 15)
outer_h = 6.3;  // 高

pocket_l = 18.4;  // 坑长(X 方向)
pocket_w = 22.6;  // 坑宽(Y 方向)
pocket_d = 4.5;   // 坑深(不挖穿,底厚 outer_h - pocket_d)
pocket_gap_y = 1.2; // 坑到板底边(Y=0)的距离

notch_l = 8.9;     // 底边缺口长(X 方向),宽即 pocket_gap_y
notch_bridge = 0.8; // 缺口顶部悬桥厚(桥下过线)

screw_dia = 2;     // 顶边面坑直径(比垫板 ⌀2.3 孔小,圆心对齐)
screw_edge = 2;    // 坑心距左/右板边的距离(与垫板孔 X 对齐)
screw_z = outer_h / 2; // 坑心高度:侧面上下居中,垫板孔距底边取同值
screw_depth = 2;   // 顶边面坑深(盲坑,可按螺丝咬入量调整)

vent_l = 14;       // 散热孔长(X 方向,左右壁 = (pocket_l - vent_l) / 2)
vent_w = 2.5;      // 散热孔宽(Y 方向)
vent_n = 4;        // 散热孔数量,Y 均匀分布

$fn = 64;

difference() {
    // 长方体,左后下角置于原点
    cube([outer_l, outer_w, outer_h]);

    // 板坑:X 居中,Y 从底边内收 1.2;深 3.1,上探 0.01 保证布尔差干净
    translate([(outer_l - pocket_l) / 2,
               pocket_gap_y,
               outer_h - pocket_d])
        cube([pocket_l, pocket_w, pocket_d + 0.01]);

    // 底边缺口:X 居中,Y 从 0 到板坑边(多探 0.01 保证相连干净);
    // 顶不到头,留 notch_bridge 厚悬桥,开口高 pocket_d - notch_bridge
    translate([(outer_l - notch_l) / 2,
               0,
               outer_h - pocket_d])
        cube([notch_l, pocket_gap_y + 0.01, pocket_d - notch_bridge + 0.01]);

    // 顶边面两盲坑:从 Y=outer_w 面向 -Y 打,rotate 后圆柱轴向 -Y,Z 上下居中
    for (x = [screw_edge, outer_l - screw_edge])
        translate([x, outer_w + 0.01, screw_z])
            rotate([90, 0, 0])
                cylinder(h = screw_depth + 0.01, d = screw_dia);

    // 散热孔:打穿坑底(从板底开到坑底面),X 居中,Y 在坑内均匀分布
    vent_pitch = (pocket_w - vent_n * vent_w) / (vent_n + 1);
    for (i = [0 : vent_n - 1])
        translate([(outer_l - vent_l) / 2,
                   pocket_gap_y + vent_pitch + i * (vent_w + vent_pitch),
                   -0.01])
            cube([vent_l, vent_w, outer_h - pocket_d + 0.01]);
}
