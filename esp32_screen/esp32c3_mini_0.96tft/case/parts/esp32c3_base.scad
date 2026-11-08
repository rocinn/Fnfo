// ESP32-C3 Mini 底面板
// 外框:40 × 45 × 6.3(俯视图上方加长 1.5cm;特征均锚定底边不动);
//   底面左右两条长边 R2 圆角(XZ 截面底角,沿全长,立起后与垫板前段
//   圆角同轴衔接);俯视轮廓保持直角,沉孔/顶边面螺丝坑不受影响
//   (沉孔 ⌀4 段口沿在圆角处轻微裁切,螺丝头位于孔内深处,无碍)
// 板坑:18.4 × 22.6 × 深 4.5,X 居中(左右对称),
//       距底边(Y=0)1.2,顶边余量 21.2,坑底留厚 1.8
// 散热孔:3 × 2.5 × 14(横向),打穿坑底,Y 居中(坑上下沿各 4.3),
//       X 在坑内均匀分布(孔间及到坑左右沿各 2.725)
// 底边缺口:8.9 × 1.2,X 居中,与板坑连通到底边;
//       顶部留 0.8 悬桥,开口高 pocket_d - notch_bridge
// 顶边面坑:2 × ⌀2 × 深 2(盲坑),从 Y=outer_w 面向内打;
//       X=2/38 与垫板底角孔对齐,Z 上下居中(= outer_h/2,垫板孔距底边同值)
// 底部沉孔:2 × 两段式打穿,X=3.15/36.85、距底边(Y=0)3.15,
//       与盖子底面后侧螺丝坑对位(盖子坑心距后外面 2.95 + 0.2);
//       ⌀4 段孔缘距底边 1.15,与左右侧边距一致,防打印薄边缺口
//       上段 ⌀2 × 深 2(引导段,同盖子螺丝坑径),下段 ⌀4(2 倍径)自底面打穿,
//       螺丝自下穿入拧进盖子螺丝坑,螺丝头藏于 ⌀4 段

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

vent_l = 14;       // 散热孔长(Y 方向,坑上下沿 = (pocket_w - vent_l) / 2)
vent_w = 2.5;      // 散热孔宽(X 方向)
vent_n = 3;        // 散热孔数量,X 均匀分布

cbore_x = 3.15;   // 沉孔心距左/右板边(与盖子底面螺丝坑对位)
cbore_y = 3.15;   // 沉孔心距底边(⌀4 段边距 1.15 与左右侧同;= 盖子坑心距后外面 2.95 + 0.2)
cbore_d1 = 2;     // 上段孔径(引导,同盖子螺丝坑 ⌀2)
cbore_h1 = 2;     // 上段深(自顶面)
cbore_d2 = 4;     // 下段孔径(2 倍径,过螺丝头)

corner_r = 2;  // 底面左右两条长边圆角半径(沿全长)

module side_profile()  // XZ 截面:40 × 6.3,仅底面两角圆角
    hull() {
        translate([corner_r, corner_r]) circle(corner_r);
        translate([outer_l - corner_r, corner_r]) circle(corner_r);
        translate([0, outer_h - 0.01]) square([outer_l, 0.01]);
    }

$fn = 64;

difference() {
    // 底面两长边圆角体:XZ 截面沿 Y 全长拉伸,左后下角置于原点
    translate([0, outer_w, 0])
        rotate([90, 0, 0])
            linear_extrude(outer_w) side_profile();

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

    // 散热孔:打穿坑底(从板底开到坑底面),Y 居中,X 在坑内均匀分布
    vent_pitch = (pocket_l - vent_n * vent_w) / (vent_n + 1);
    for (i = [0 : vent_n - 1])
        translate([(outer_l - pocket_l) / 2 + vent_pitch + i * (vent_w + vent_pitch),
                   pocket_gap_y + (pocket_w - vent_l) / 2,
                   -0.01])
            cube([vent_w, vent_l, outer_h - pocket_d + 0.01]);

    // 底部两段式沉孔:上段 ⌀2 自顶面向下 2 深,下段 ⌀4 自底面打穿
    for (x = [cbore_x, outer_l - cbore_x]) {
        translate([x, cbore_y, outer_h - cbore_h1])
            cylinder(h = cbore_h1 + 0.01, d = cbore_d1);
        translate([x, cbore_y, -0.01])
            cylinder(h = outer_h - cbore_h1 + 0.01, d = cbore_d2);
    }
}
