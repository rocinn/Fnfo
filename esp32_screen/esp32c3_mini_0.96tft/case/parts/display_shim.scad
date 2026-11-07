// 显示屏垫板:外框与屏幕窗口尺寸均已加余量
// 外框:40 × 42 × 3.2,四角 R2 圆角(立起后即成品 4 条长边的前段:
//   左/右 × 上/下,沿厚度贯通,与底面板底面、盖子顶面板长边圆角同轴
//   衔接;角孔距角约 3.7,圆角不碰孔)
// 窗口区域:31 × 14.4,X 距右边 2.5(距左边 6.5),Y 中心距底边 22;
//   穿透开口 25.5 × 14.1,打穿板厚,四周留唇:左右 0.75、上下 0.15,X 对板居中;
//   右侧台阶不挖穿:宽 4.75、深 1.7(底厚 1.5),左沿与穿透开口右沿重合
// 元件坑:18.9 × 5 × 深 1.8,紧贴窗口区域上沿,对窗口区域 X 居中(两沿随开口各内收 0.05)
// 圆坑:4 × ⌀1.8 × 深 1,开口四角外侧,圆心距穿透开口左沿 1.9、右沿 2.1、
//   距窗口上下边 1.7;四角位置各自独立微调(默认:左下上偏 0.1、右上下偏 0.1,
//   其余为基准)
// 角孔:4 × ⌀2.3 打穿,上下对称,孔心距左/右板边 2、距下/上板边 3.15
//   (底排与底面板侧面坑圆心对齐,顶排为对称镜像)

outer_l = 40;   // 长
outer_w = 42;   // 宽
outer_h = 3.2;  // 高

groove_l = 31;    // 窗口区域长
groove_w = 14.4;  // 窗口区域宽
win_margin_x = 2.5; // 窗口区域到右侧板边距离
groove_x0 = outer_l - groove_l - win_margin_x; // 窗口区域左边距 6.5
groove_cy = 22;     // 窗口区域 Y 中心

step_l = 4;      // 台阶基准宽(台阶实际宽 = step_l + through_inset_x)
step_d = 1.7;    // 台阶坑深

through_inset_x = 0.75; // 穿透开口左右唇宽
through_inset_y = 0.15; // 穿透开口上下唇宽

through_x0 = groove_x0 + through_inset_x;                     // 穿透开口左边 7.25
through_x1 = groove_x0 + groove_l - step_l - through_inset_x; // 右边 32.75(= 台阶左沿)

pocket_l = 18.9; // 元件坑长(两沿随穿透开口各内收 0.05)
pocket_w = 5;    // 元件坑宽
pocket_d = 1.8;  // 元件坑深

hole_dia = 1.8;        // 圆坑直径
hole_r = hole_dia / 2; // 圆坑半径
hole_depth = 1;        // 圆坑深
hole_gap_x = 1.9;      // 左列圆心距穿透开口左沿(间隙 1.0 + 半径 0.9,随开口左沿联动)
hole_gap_x2 = 2.1;     // 右列圆心越过穿透开口右沿的距离(坑位于台阶区,随右沿左移)
hole_gap_y = 1.7;      // 圆坑圆心距窗口上下边(间隙 + 半径)

// 单坑位置微调:四角独立 [dx, dy],叠加在各自基准圆心上
pit_tl = [0.5,  -0.1];      // 左上:基准
pit_tr = [-0.2, -0.3];    // 右上:下偏 0.1
pit_bl = [0.1,  0.3];    // 左下:上偏 0.1
pit_br = [-0.4,  0.2];      // 右下:基准


hole_cx  = through_x0 + hole_gap_x;                // 左列圆心 X 9.15
hole_cx2 = through_x1 + hole_gap_x2;               // 右列圆心 X 34.85(窗口区域中心 22 两侧对称)
hole_cy_top = groove_cy + groove_w / 2 + hole_gap_y + hole_r; // 上排圆心 Y 31.8
hole_cy_bot = groove_cy - groove_w / 2 - hole_gap_y - hole_r; // 下排圆心 Y 12.2

screw_dia = 2.3; // 角孔直径
screw_edge = 2;  // 孔心到左/右板边距离
screw_y = 3.15;  // 孔心到下/上板边距离(上下对称)

corner_r = 2;  // 四角圆角半径

module footprint()
    translate([corner_r, corner_r])
        offset(r = corner_r)
            square([outer_l - 2 * corner_r, outer_w - 2 * corner_r]);

$fn = 64;

difference() {
    // 四角圆角柱体,左后下角置于原点
    linear_extrude(outer_h) footprint();

    // 元件坑:紧贴窗口区域上沿
    translate([groove_x0 + (groove_l - pocket_l) / 2,
               groove_cy + groove_w / 2,
               outer_h - pocket_d])
        cube([pocket_l, pocket_w, pocket_d + 0.01]);

    // 穿透开口
    translate([through_x0,
               groove_cy - groove_w / 2 + through_inset_y,
               -0.01])
        cube([through_x1 - through_x0,
              groove_w - 2 * through_inset_y,
              outer_h + 0.02]);

    // 右侧台阶坑:左沿与穿透开口右沿重合,延伸到窗口区域右边
    translate([through_x1,
               groove_cy - groove_w / 2,
               outer_h - step_d])
        cube([groove_x0 + groove_l - through_x1, groove_w, step_d + 0.01]);

    // 四个圆坑:基准圆心 + 各角独立微调
    for (c = [[hole_cx  + pit_bl[0], hole_cy_bot + pit_bl[1]],  // 左下
              [hole_cx2 + pit_br[0], hole_cy_bot + pit_br[1]],  // 右下
              [hole_cx,  hole_cy_top + pit_tl[1]],              // 左上
              [hole_cx2 + pit_tr[0], hole_cy_top + pit_tr[1]]]) // 右上
        translate([c[0], c[1], outer_h - hole_depth])
            cylinder(h = hole_depth + 0.01, r = hole_r);

    // 角孔:4 个打穿,上下对称
    for (x = [screw_edge, outer_l - screw_edge], y = [screw_y, outer_w - screw_y])
        translate([x, y, -0.01])
            cylinder(h = outer_h + 0.02, d = screw_dia);
}
