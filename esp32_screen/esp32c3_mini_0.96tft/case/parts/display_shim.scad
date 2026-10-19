// 显示屏垫板:外框与凹槽尺寸均已加余量
// 外框:40 × 30 × 3.2(原板 30 × 24,四周各加 3 后右侧再加长 4,
//       使底面通窗在板上左右居中)
// 通槽:31 × 14.4(原屏 30 × 13.4,四周各加 0.5),Y 居中,X 固定左边距;
//       左侧 4mm 不挖穿(深 1.7 台阶,底厚 1.5),其余挖穿板厚
// 元件坑:19 × 5 × 深 1.8,紧贴通槽上沿(俯视图正上方),对窗口区域 X 居中
// 圆坑:4 × ⌀2.2 × 深 1,窗口四角外侧,距窗口左右边 0.3、距上下边 1.9(间隙),
//       对窗口左右对称、上下对称

outer_l = 40;   // 长(36 基础上右侧加长 4,通窗对板居中)
outer_w = 30;   // 宽
outer_h = 3.2;  // 高

groove_x0 = 2.5;  // 窗口左边距(板边余量 3 + 屏余量 0.5),加长后不再对板居中
groove_l = 31;    // 凹槽长
groove_w = 14.4;  // 凹槽宽

step_l = 4;      // 窗口左侧不挖穿的台阶宽
step_d = 1.7;    // 台阶处坑深(不挖穿,底厚 outer_h - step_d)

pocket_l = 19;   // 坑长
pocket_w = 5;    // 坑宽
pocket_d = 1.8;  // 坑深

hole_dia = 2.2;     // 圆坑直径
hole_r = hole_dia / 2; // 圆坑半径
hole_depth = 1;    // 圆坑深
hole_gap_x = 0.3;  // 圆坑到窗口左/右边的间隙
hole_gap_y = 1.9;  // 圆坑到窗口上/下边的间隙

// 圆坑圆心(基于窗口边沿 + 间隙 + 半径)
hole_cx = groove_x0 + hole_gap_x + hole_r;          // 左坑
hole_cx2 = groove_x0 + groove_l - hole_gap_x - hole_r; // 右坑(窗口右边内收)
hole_cy = (outer_w + groove_w) / 2 + hole_gap_y + hole_r;

$fn = 64;

difference() {
    // 长方体,左后下角置于原点
    cube([outer_l, outer_w, outer_h]);

    // 元件坑:紧贴通槽上沿,对窗口区域 X 居中;深 1.8 不挖穿
    translate([groove_x0 + (groove_l - pocket_l) / 2,
               outer_w / 2 + groove_w / 2,
               outer_h - pocket_d])
        cube([pocket_l, pocket_w, pocket_d + 0.01]);

    // 通槽挖穿部分:跳过左侧台阶,上下各探 0.01
    translate([groove_x0 + step_l,
               (outer_w - groove_w) / 2,
               -0.01])
        cube([groove_l - step_l, groove_w, outer_h + 0.02]);

    // 左侧台阶坑:与通槽同区域,深 1.7 不挖穿
    translate([groove_x0,
               (outer_w - groove_w) / 2,
               outer_h - step_d])
        cube([step_l, groove_w, step_d + 0.01]);

    // 四个圆坑:for 双变量为笛卡尔积,得到四角 4 个圆心,深 1 不挖穿
    for (hx = [hole_cx, hole_cx2],
         hy = [hole_cy, outer_w - hole_cy])
        translate([hx, hy, outer_h - hole_depth])
            cylinder(h = hole_depth + 0.01, r = hole_r);
}
