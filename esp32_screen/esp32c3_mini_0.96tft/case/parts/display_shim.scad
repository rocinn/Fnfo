// 显示屏垫板:外框与凹槽尺寸均已加余量
// 外框:40 × 37 × 3.2(原板 30 × 24,四周各加 3;右侧再加长 4 使通窗左右居中;
//       下底边再加长 7,特征相对上边位置不变)
// 通槽:31 × 14.4(原屏 30 × 13.4,四周各加 0.5),Y 按加长前宽度布局,X 固定左边距;
//       穿透开口 25.6 × 14.1(左右各内缩 0.7、上下各内缩 0.15,X 对板居中),
//       右侧台阶不挖穿(深 1.7,底厚 1.5,宽 4.7,左沿随穿透开口)
// 元件坑:19 × 5 × 深 1.8,紧贴通槽上沿(俯视图正上方),对窗口区域 X 居中
// 圆坑:4 × ⌀2.2 × 深 1,窗口四角外侧,距窗口左右边 1.5、距上下边 1.7(间隙);
//       角级 Y 微调:左下上移 0.1、右上下移 0.1(左上/右下不动)
// 底角孔:2 × ⌀2.3 打穿,孔心距左/右板边 2;距下板边 3.15(= 底面板厚 6.3 之半,
//       与底面板顶边面坑圆心对齐),左右对称

outer_l = 40;   // 长
outer_w = 37;   // 宽(30 基础上,下底边加长 7)
outer_h = 3.2;  // 高

bottom_ext = 7; // 下底边加长量:特征按 feat_w 布局后整体上移,相对上边不动
feat_w = 30;    // 特征 Y 定位基准宽(加长前)

win_margin_x = 2.5; // 窗口到近侧板边距离(板边余量 3 + 屏余量 0.5),现近侧为右边
groove_l = 31;    // 凹槽长
groove_w = 14.4;  // 凹槽宽
groove_x0 = outer_l - groove_l - win_margin_x; // 窗口左边距 6.5,通窗对板居中

step_l = 4;      // 窗口右侧不挖穿的台阶基准宽(实际宽 step_l + through_inset_x)
step_d = 1.7;    // 台阶处坑深(不挖穿,底厚 outer_h - step_d)

through_inset_x = 0.7; // 穿透开口相对窗口区域左右各内缩
through_inset_y = 0.15; // 穿透开口相对窗口区域上下各内缩

pocket_l = 19;   // 坑长
pocket_w = 5;    // 坑宽
pocket_d = 1.8;  // 坑深

hole_dia = 2.2;     // 圆坑直径
hole_r = hole_dia / 2; // 圆坑半径
hole_depth = 1;    // 圆坑深
hole_gap_x = 1.5;  // 圆坑到窗口左/右边的间隙(左右坑再向中心各挪 1 后)
hole_gap_y = 1.7;  // 圆坑到窗口上/下边的间隙

// 圆坑圆心(基于窗口边沿 + 间隙 + 半径)
hole_cx = groove_x0 + hole_gap_x + hole_r;          // 左坑
hole_cx2 = groove_x0 + groove_l - hole_gap_x - hole_r; // 右坑(窗口右边内收)
hole_cy = (feat_w + groove_w) / 2 + hole_gap_y + hole_r;

screw_dia = 2.3;   // 底角孔直径
screw_edge = 2;    // 底角孔孔心到左/右板边的距离
screw_y = 3.15;    // 孔心到下板边的距离 = 底面板厚 6.3 之半(与侧面坑圆心对齐)

$fn = 64;

difference() {
    // 长方体,左后下角置于原点
    cube([outer_l, outer_w, outer_h]);

    // 特征整体上移 bottom_ext:下底边加长后,特征相对上边位置不变
    translate([0, bottom_ext, 0]) {

        // 元件坑:紧贴通槽上沿,对窗口区域 X 居中;深 1.8 不挖穿
        translate([groove_x0 + (groove_l - pocket_l) / 2,
                   feat_w / 2 + groove_w / 2,
                   outer_h - pocket_d])
            cube([pocket_l, pocket_w, pocket_d + 0.01]);

        // 穿透开口:相对窗口区域四周内缩(through_inset_x/y),X 对板居中
        translate([groove_x0 + through_inset_x,
                   (feat_w - groove_w) / 2 + through_inset_y,
                   -0.01])
            cube([groove_l - step_l - 2 * through_inset_x,
                  groove_w - 2 * through_inset_y,
                  outer_h + 0.02]);

        // 右侧台阶坑:左沿随穿透开口右沿,到窗口右边,深 1.7 不挖穿
        translate([groove_x0 + groove_l - step_l - through_inset_x,
                   (feat_w - groove_w) / 2,
                   outer_h - step_d])
            cube([step_l + through_inset_x, groove_w, step_d + 0.01]);

        // 四个圆坑:深 1 不挖穿;角级 Y 微调(左下 +0.1,右上 -0.1,余不动)
        pit_dy = 0.1;
        corners = [
            [hole_cx,  hole_cy],                    // 左上
            [hole_cx2, hole_cy - pit_dy],           // 右上(下移)
            [hole_cx,  feat_w - hole_cy + pit_dy],  // 左下(上移)
            [hole_cx2, feat_w - hole_cy],           // 右下
        ];
        for (c = corners)
            translate([c[0], c[1], outer_h - hole_depth])
                cylinder(h = hole_depth + 0.01, r = hole_r);
    }

    // 底角孔:打穿,直接锚定板边(不随特征组平移)
    for (x = [screw_edge, outer_l - screw_edge])
        translate([x, screw_y, -0.01])
            cylinder(h = outer_h + 0.02, d = screw_dia);
}
