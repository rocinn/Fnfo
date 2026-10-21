// 显示屏垫板:外框与屏幕窗口尺寸均已加余量
// 外框:40 × 42 × 3.2,四角 R3 圆角(立起后即成品 4 条长边的前段:
//   左/右 × 上/下,沿厚度贯通,与底面板底面、盖子顶面板长边圆角同轴
//   衔接;角孔距角约 3.7,圆角不碰孔)
// 窗口区域:31 × 14.4,X 距右边 2.5(距左边 6.5),Y 中心距底边 22;
//   穿透开口 25.6 × 14.1,打穿板厚,四周留唇:左右 0.7、上下 0.15,X 对板居中;
//   右侧台阶不挖穿:宽 4.7、深 1.7(底厚 1.5),左沿与穿透开口右沿重合
// 元件坑:19 × 5 × 深 1.8,紧贴窗口区域上沿,对窗口区域 X 居中
// 圆坑:4 × ⌀1.8 × 深 1,窗口四角外侧,距窗口左右边 1.5、距上下边 1.7;
//   左下角较右下角上偏 0.1,右上角较左上角下偏 0.1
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

through_inset_x = 0.7;  // 穿透开口左右唇宽
through_inset_y = 0.15; // 穿透开口上下唇宽

pocket_l = 19;   // 元件坑长
pocket_w = 5;    // 元件坑宽
pocket_d = 1.8;  // 元件坑深

hole_dia = 1.8;        // 圆坑直径
hole_r = hole_dia / 2; // 圆坑半径
hole_depth = 1;        // 圆坑深
hole_gap_x = 1.5;      // 圆坑圆心距窗口左右边(间隙 + 半径)
hole_gap_y = 1.7;      // 圆坑圆心距窗口上下边(间隙 + 半径)
pit_dy = 0.1;          // 圆坑角级 Y 偏移:右下为基准,左下 +,右上 -

hole_cx  = groove_x0 + hole_gap_x + hole_r;                // 左列圆心 X 8.9
hole_cx2 = groove_x0 + groove_l - hole_gap_x - hole_r;     // 右列圆心 X 35.1
hole_cy_top = groove_cy + groove_w / 2 + hole_gap_y + hole_r; // 上排圆心 Y 31.8
hole_cy_bot = groove_cy - groove_w / 2 - hole_gap_y - hole_r; // 下排圆心 Y 12.2

screw_dia = 2.3; // 角孔直径
screw_edge = 2;  // 孔心到左/右板边距离
screw_y = 3.15;  // 孔心到下/上板边距离(上下对称)

corner_r = 3;  // 四角圆角半径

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
    translate([groove_x0 + through_inset_x,
               groove_cy - groove_w / 2 + through_inset_y,
               -0.01])
        cube([groove_l - step_l - 2 * through_inset_x,
              groove_w - 2 * through_inset_y,
              outer_h + 0.02]);

    // 右侧台阶坑:左沿与穿透开口右沿重合,延伸到窗口区域右边
    translate([groove_x0 + groove_l - step_l - through_inset_x,
               groove_cy - groove_w / 2,
               outer_h - step_d])
        cube([step_l + through_inset_x, groove_w, step_d + 0.01]);

    // 四个圆坑:右下角为基准,左下上偏 0.1,右上下偏 0.1
    for (c = [[hole_cx,  hole_cy_bot + pit_dy],  // 左下
              [hole_cx2, hole_cy_bot],           // 右下
              [hole_cx,  hole_cy_top],           // 左上
              [hole_cx2, hole_cy_top - pit_dy]]) // 右上
        translate([c[0], c[1], outer_h - hole_depth])
            cylinder(h = hole_depth + 0.01, r = hole_r);

    // 角孔:4 个打穿,上下对称
    for (x = [screw_edge, outer_l - screw_edge], y = [screw_y, outer_w - screw_y])
        translate([x, y, -0.01])
            cylinder(h = outer_h + 0.02, d = screw_dia);
}
