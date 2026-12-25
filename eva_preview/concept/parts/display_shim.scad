// E 型号 · 紫绿撞色纯配色面板（只做配色，不做初号机外形；A 平板几何继承）
// 设计取向：用户指定“不要初号机的外形，只要配色就行，参考这个”。
// 参考配色构成：黑色外壳托底 + 明亮紫罗兰主面板 + 四角四块翠绿块 + 左右两条浅灰侧条
//              + 对角两枚橙色小三角点缀 + 屏幕黑框（由屏幕黑边/背板呈现）。
// 几何零机甲造型：无独角、无肩甲凸台、无面甲框、无 01 字样、无正面刻字，外廓与 A 完全同为 40×42 R4 平板。
// 工艺结构：所有色块都是 0.4mm 厚的齐平嵌件（顶面统一在 z=-0.4，与紫色面板表面齐平），
// 每块色块外框四周留 0.4mm 宽 × 0.4mm 深分色沟槽，沟槽底精确落在 A 原正面 z=0 —— 不向下切 A 的 3.2mm 板，
// 因此背坑前壁厚与 A 原板严格一致（1.40mm 零削薄）；单色打印靠沟槽轮廓成形并可顺着沟槽后补色。
//
// 局部坐标与 A 一致：x 0..40，y 0..42（装配后向上），z=0 为 A 正面基准面，z=3.2 为背面贴合面。
// 色层向负 z 生长（0 → -0.4），打印时背面 z=3.2 贴床、正面朝上，全部免支撑、无需 Z 向暂停换色。
//
// 分件与打印（part 取值）：
// - part="all"    ：一体打印 STL（stl/display_shim.stl，单色/补色直接打这一件）
// - part="body"   ：AMS 分件 1：背板 + 紫色面板层（顶面 z=-0.4，默认紫罗兰 #9659E3）
// - part="trim"   ：AMS 分件 2：四块翠绿角块（z=-0.4..0，默认翠绿 #18C96B）
// - part="core"   ：AMS 分件 3：左右两条浅灰侧条（z=-0.4..0，默认浅灰 #D2D5D8）
// - part="signal" ：AMS 分件 4：对角两枚暖橙小三角（z=-0.4..0，默认暖橙 #F59216）
// 四个分件互不重叠，体积和严格等于 part="all"（verify_eva.py 与 build_e_variant.py 数值校验）。

part = "all";

outer_l = 40;
outer_w = 42;
outer_h = 3.2;
corner_r = 4;
edge_chamfer = 0.6;

// A 屏幕与背坑参数（严格复制）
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
front_cbore_dia = 3.5;
front_cbore_depth = 1.2;

// 纯配色嵌件参数
color_t = 0.4;          // 色块层厚度（顶面 z=-0.4，所有色块齐平）
slot_w = 0.4;           // 色块外框内缩成嵌件的距离 = 四周分色沟槽净宽
plate_inset = 0.65;     // 色层外轮廓内缩（避开 A 的 0.6mm 倒角）
screw_keepout_r = 2.5;  // 沉孔周围禁布半径（沉孔半径 1.75 + 0.75mm 纯平压环）

sign_text = "rocinn";
sign_size = 3.5;
sign_depth = 0.5;

$fn = 64;

function chamfer_pts(x0, y0, w, h, c) = [
    [x0 + c, y0], [x0 + w - c, y0], [x0 + w, y0 + c], [x0 + w, y0 + h - c],
    [x0 + w - c, y0 + h], [x0 + c, y0 + h], [x0, y0 + h - c], [x0, y0 + c]
];

// 关于屏幕视窗中心 (20, 22) 点对称
function center_sym(pts, cx = 20, cy = 22) = [for (p = pts) [2 * cx - p[0], 2 * cy - p[1]]];

module symmetric_x() {
    children();
    translate([outer_l, 0]) mirror([1, 0, 0]) children();
}

module footprint() {
    translate([corner_r, corner_r])
        offset(r = corner_r)
            square([outer_l - 2 * corner_r, outer_w - 2 * corner_r]);
}

module panel_slice(z, inset = 0) {
    translate([0, 0, z]) linear_extrude(0.01)
        if (inset > 0) offset(delta = -inset) footprint();
        else footprint();
}

module panel_blank() {
    hull() {
        panel_slice(0, edge_chamfer);
        panel_slice(edge_chamfer);
    }
    translate([0, 0, edge_chamfer])
        linear_extrude(outer_h - edge_chamfer) footprint();
}

// ---------- 色块 2D 外框（含 0.4mm 沟槽边界）与嵌件（内缩 slot_w） ----------
// 紫罗兰主面板在相邻色块外框之间始终保有 >= 1.2mm 连续紫桥，连通不断开。

module green_outer_left_2d() {
    // 四块翠绿角块加宽（左右两列，上下各两块；外框 4.6×6.4，嵌件 3.8×5.6）
    for (y0 = [8.2, 28.2])
        translate([1.7, y0]) polygon(chamfer_pts(0, 0, 4.6, 6.4, 1.0));
}

module green_outer_2d() {
    symmetric_x() green_outer_left_2d();
}

module grey_outer_2d() {
    // 左右两条浅灰侧条同步加宽（外框 4.6×11.2，嵌件 3.8×10.4）
    symmetric_x()
        translate([1.7, 15.8]) polygon(chamfer_pts(0, 0, 4.6, 11.2, 0.8));
}

// 正视图左上（局部高 x 侧）暖橙三角（上下翻转版）：长底边（斜边）在外侧水平，顶角朝下指向屏幕顶边并留间距；
// 外框长底边 y=34.4（与上排翠绿外框顶齐平），底宽 8.8mm、高 4.4mm，顶角 y=30.0（距视窗顶边 29.05 留 0.95mm 紫桥）。
orange_1_outer_pts = [[23.4, 34.4], [32.2, 34.4], [27.7, 30.0]];
orange_2_outer_pts = center_sym(orange_1_outer_pts);                 // 正视图右下：关于视窗中心 (20,22) 点对称，长底边在下、顶角朝屏幕底边

module orange_outer_2d() {
    polygon(orange_1_outer_pts);
    polygon(orange_2_outer_pts);
}

module all_color_outer_2d() {
    green_outer_2d();
    grey_outer_2d();
    orange_outer_2d();
}

module top_plate_2d() {
    difference() {
        offset(delta = -plate_inset) footprint();
        for (x = [screw_edge, outer_l - screw_edge], y = [screw_y, outer_w - screw_y])
            translate([x, y]) circle(r = screw_keepout_r);
    }
}

// ---------- 三维分件（精确 z 区间：色层/嵌件均为 z ∈ [-0.4, 0]，底面贴背板顶 z=0） ----------

module extrude_color_2d() {
    translate([0, 0, -color_t]) linear_extrude(color_t) children();
}

module body_raw() {
    union() {
        panel_blank();
        extrude_color_2d()
            difference() {
                top_plate_2d();
                all_color_outer_2d(); // 挖掉全部色块外框（含其内 0.4mm 沟槽空间），不碰 z>0 背板
            }
    }
}

module trim_raw() {
    extrude_color_2d()
        offset(delta = -slot_w) green_outer_2d();
}

module core_raw() {
    extrude_color_2d()
        offset(delta = -slot_w) grey_outer_2d();
}

module signal_raw() {
    extrude_color_2d()
        offset(delta = -slot_w) orange_outer_2d();
}

// ---------- 与 A 完全对齐的全部切削（全部位于 z>=0 或孔位，色块均已避让） ----------

module final_cutouts() {
    // 背部 18.9×5×1.8 元件坑（坑底 z=1.4，与 A 完全一致）
    translate([groove_x0 + (groove_l - pocket_l) / 2,
               groove_cy + groove_w / 2,
               outer_h - pocket_d])
        cube([pocket_l, pocket_w, pocket_d + 0.02]);

    // 屏幕贯通开口 25.5×14.1
    translate([through_x0, groove_cy - groove_w / 2 + through_inset_y, -color_t - 1])
        cube([through_x1 - through_x0,
              groove_w - 2 * through_inset_y,
              outer_h + color_t + 1.02]);

    // 屏幕右侧背部阶梯（底 z=1.5，与 A 一致）
    translate([through_x1, groove_cy - groove_w / 2, outer_h - step_d])
        cube([groove_x0 + groove_l - through_x1, groove_w, step_d + 0.02]);

    // 背部 4 个屏幕固定盲孔 ⌀1.8×深1.0
    for (c = [[hole_cx + pit_bl[0], hole_cy_bot + pit_bl[1]],
              [hole_cx2 + pit_br[0], hole_cy_bot + pit_br[1]],
              [hole_cx, hole_cy_top + pit_tl[1]],
              [hole_cx2 + pit_tr[0], hole_cy_top + pit_tr[1]]])
        translate([c[0], c[1], outer_h - hole_depth])
            cylinder(h = hole_depth + 0.02, r = hole_r);

    // 四角合壳孔：⌀2.3 通孔 + ⌀3.5×深1.2 沉孔（底面与 A 刀具同平面 z=1.21）
    for (x = [screw_edge, outer_l - screw_edge], y = [screw_y, outer_w - screw_y]) {
        translate([x, y, -color_t - 1]) cylinder(h = outer_h + color_t + 1.02, d = screw_dia);
        translate([x, y, -color_t - 1]) cylinder(h = front_cbore_depth + color_t + 1.01, d = front_cbore_dia);
    }

    // 背面（内侧）rocinn 与版本刻 E（深度、位置同 A）
    translate([outer_l / 2, 4, outer_h - sign_depth - 0.01])
        linear_extrude(sign_depth + 0.02)
            text(sign_text, size = sign_size, halign = "center", valign = "center");
    translate([outer_l / 2 + 12, 4, outer_h - sign_depth - 0.01])
        linear_extrude(sign_depth + 0.02)
            text("E", size = sign_size, halign = "center", valign = "center");
}

if (part == "trim") {
    difference() { trim_raw(); final_cutouts(); }
} else if (part == "core") {
    difference() { core_raw(); final_cutouts(); }
} else if (part == "signal") {
    difference() { signal_raw(); final_cutouts(); }
} else if (part == "body") {
    difference() { body_raw(); final_cutouts(); }
} else {
    difference() {
        union() { body_raw(); trim_raw(); core_raw(); signal_raw(); }
        final_cutouts();
    }
}
