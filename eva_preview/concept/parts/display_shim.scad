// E-01 · 初号机拘束装甲 前面板（概念预研，基于 A_shape_only）
// 外部结构约束：沿用 A 的 40×42 R4 外廓、3.2mm 背板、屏幕阶梯窗、背坑、屏幕固定圆坑、
// 以及四角 ⌀2.3 通孔 + ⌀3.5×深 1.2 正面沉孔。底座与上盖外部结构 0 改动。
// 局部坐标与 A 完全一致：x 0..40，y 0..42（装配后向上），z=0 为正面基准面，z=3.2 为背面贴合面。
// 浮雕向负 z 生长；打印时背面外框贴床（正面朝上），所有浮雕都在 XY 平面生长，无需支撑。
//
// 分色与打印：
// - part="all"   ：一体打印 STL（单片 FDM 直接打印这一件）。
// - part="body"  ：含 3.2mm 背板与紫色主装甲（顶面 z=-1.2，即高出正面 1.2mm）。
// - part="trim"  ：荧光绿顶面饰甲（z=-1.6..-1.2，厚 0.4mm），独立网格仅作 AMS 分件/分色预览，不可单独叠放打印。
// - part="signal"：橙色胸口进气口（z=-1.2..0，与紫甲顶面齐平，四周 0.45mm 工艺沟槽）。
// - part="core"  ：红色核心（z=-1.2..0，与紫甲顶面齐平，四周 0.45mm 工艺沟槽）。
// 四个分件体积互不重叠且相加等于 part="all"（由 verify_eva.py 数值校验）。
// 单喷头双色首打：0.2mm 首层/层高时，在打印高度 Z=4.4mm（第 23 层开始前）暂停换色，
// 第 23–24 层（4.4→4.8mm）只打印 trim 顶甲，橙/红分区在一体件中自动并为主色，可后用笔涂补色。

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

// E-01 装甲参数
body_relief = 1.2;      // 紫甲/橙/红顶面高度（距原正面）
trim_relief = 1.6;      // 荧光绿顶甲高度（高出原正面 1.6mm）
groove_depth = 0.55;    // 装甲分件刻线深度（切入浮雕，槽底 z=-0.65，不进背板）
slab_groove_depth = 0.45;
moat = 0.45;            // 信号色/核心周边的工艺沟槽宽
horn_moat_w = 0.65;     // 独角两侧阴影沟槽宽（加强角刃正视轮廓）
screw_keepout_r = 2.5;  // 沉孔周围禁布浮雕半径：沉孔半径 1.75 + 0.75 平整压环

sign_text = "rocinn";
sign_size = 3.5;
sign_depth = 0.5;

$fn = 56;

function chamfer_pts(x0, y0, w, h, c) = [
    [x0 + c, y0], [x0 + w - c, y0], [x0 + w, y0 + c], [x0 + w, y0 + h - c],
    [x0 + w - c, y0 + h], [x0 + c, y0 + h], [x0, y0 + h - c], [x0, y0 + c]
];

module symmetric() {
    children();
    translate([outer_l, 0]) mirror([1, 0, 0]) children();
}

module capsule2d(p1, p2, r) {
    hull() {
        translate(p1) circle(r = r);
        translate(p2) circle(r = r);
    }
}

module ring2d(cx, cy, r_in, r_out) {
    difference() {
        translate([cx, cy]) circle(r = r_out);
        translate([cx, cy]) circle(r = r_in);
    }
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

// ---------- 1. 装甲外廓（全部为平面 2D 区域，最终裁在正面倒角内） ----------

module horn_outline_2d() {
    // 单角：平顶凿刃收在 y=41.25，距顶边仍留 0.75mm；与背板一体 4.4mm 厚，不做悬空尖针
    polygon([[18.35, 33.2], [21.65, 33.2], [21.75, 37.6], [20.78, 41.25], [19.22, 41.25], [18.25, 37.6]]);
}

module armor_silhouette_2d() {
    intersection() {
        offset(delta = -0.75) footprint();
        difference() {
            union() {
                symmetric() {
                    // 双肩拘束器外壳（高耸梯形肩鳍，最高点 41.15 < 42）
                    polygon([[5.7, 29.4], [12.2, 29.2], [13.5, 31.6], [11.7, 41.15], [6.2, 40.5]]);
                    // 头部两侧后掠耳鳍（角犀式头冠剪影）
                    polygon([[5.6, 30.0], [11.6, 32.0], [8.8, 34.8], [4.7, 33.1]]);
                    // 两侧面颊/下颌外甲
                    polygon([[4.2, 9.2], [7.4, 11.8], [5.2, 12.6], [5.1, 29.2], [2.3, 27.8], [2.1, 12.0]]);
                }
                // 八边倒角战术目镜外框（包裹 25.5×14.1 屏幕窗）
                polygon(chamfer_pts(4.9, 12.7, 30.2, 18.6, 2.4));
                // 头盔上冠（怒眉骨架）
                polygon([[6.4, 29.35], [33.6, 29.35], [29.8, 34.8], [24.6, 36.6], [20.0, 35.6], [15.4, 36.6], [10.2, 34.8]]);
                // 下颌/胸甲 V 形收束板
                polygon([[20.0, 4.9], [25.0, 6.4], [31.8, 8.4], [33.8, 13.3], [6.2, 13.3], [8.2, 8.4], [15.0, 6.4]]);
                // 中央独角
                horn_outline_2d();
            }
            // 四角螺丝沉孔禁布区
            for (x = [screw_edge, outer_l - screw_edge], y = [screw_y, outer_w - screw_y])
                translate([x, y]) circle(r = screw_keepout_r);
        }
    }
}

// ---------- 2. 信号色分区（橙进气口 + 红核心，与紫甲顶面齐平） ----------

module signal_2d() {
    symmetric()
        polygon([[8.6, 12.35], [15.4, 12.35], [14.0, 9.8], [9.2, 10.1]]);
}

module core_2d() {
    translate([20, 9.35]) circle(r = 1.45);
}

module moat_2d() {
    offset(delta = moat) signal_2d();
    offset(delta = moat) core_2d();
}

module horn_moat_2d() {
    // 角刃两侧阴影沟槽从 y=34.8 起切（背坑顶界 y=34.2 之外留 0.6mm 净距），确保背坑前连续壁厚不减薄
    intersection() {
        offset(delta = horn_moat_w) horn_outline_2d();
        translate([-5, 34.8]) square([outer_l + 10, 10]);
    }
}

module all_moat_2d() {
    moat_2d();
    horn_moat_2d();
}

// ---------- 3. 荧光绿顶甲（全部裁在紫甲承托范围内并避开沟槽/工艺缝） ----------

module trim_raw_2d() {
    symmetric() {
        // 怒眉荧光上眼睑（内端略低，形成下压眉线；距屏幕顶 0.5mm 以上）
        polygon([[7.4, 29.75], [18.9, 29.55], [18.9, 30.95], [8.0, 31.45]]);
        // 面颊绿色护甲条
        polygon([[3.35, 16.4], [4.55, 15.0], [4.55, 27.2], [3.3, 26.6]]);
        // 拘束器肩鳍绿色内芯
        polygon([[7.3, 31.6], [12.0, 32.5], [10.75, 40.05], [7.75, 39.55]]);
        // 核心两侧斜向胸甲绿纹
        polygon([[15.8, 9.4], [17.1, 9.1], [17.85, 12.0], [16.4, 12.0]]);
    }
    // 下巴下方小型 V 形领甲
    polygon([[17.4, 6.45], [20.0, 5.65], [22.6, 6.45], [22.6, 7.55], [20.0, 6.75], [17.4, 7.55]]);
}

// ---------- 4. 装甲刻线与沟槽 ----------

module panel_grooves_2d() {
    difference() {
        union() {
            symmetric() {
                // 眉弓上脊分件线
                capsule2d([7.1, 32.55], [19.0, 32.1], 0.38);
                // 头冠与耳鳍分件线
                capsule2d([6.2, 33.6], [11.2, 35.2], 0.36);
                // 目镜侧甲纵向分件线
                capsule2d([5.85, 16.0], [5.85, 27.4], 0.38);
                // 下颌外甲斜向分件线
                capsule2d([3.2, 11.6], [6.4, 13.1], 0.36);
            }
            // 核心外圈八边形/圆环仪表座刻线
            ring2d(20, 9.35, 2.35, 2.95);
        }
        // 刻线不侵入独角根部外轮廓 0.45mm 安全带
        offset(delta = 0.45) horn_outline_2d();
        // 不切入信号色/核心周边工艺沟槽
        moat_2d();
    }
}

module slab_engravings_2d() {
    // 底部警示斜纹（贴床后朝上，0.45mm 浅刻）
    symmetric()
        for (i = [0 : 2]) {
            x = 8.0 + i * 1.95;
            polygon([[x - 0.42, 1.45], [x + 0.42, 1.45], [x + 1.05, 3.65], [x + 0.21, 3.65]]);
        }
    // 正面观察方向（局部 -Z 朝 +Z 看）下 +X 指向观察者左侧，故文字先水平镜像再定位，保证正前方阅读为 EVA-01
    translate([20, 2.55])
        mirror([1, 0, 0])
            text("EVA-01", size = 2.3, halign = "center", valign = "center");
}

// ---------- 5. 三维体块组合 ----------

// 紫甲顶面以下被绿甲覆盖的连续承托区（含紫甲沟槽所在位置）
module body_support_2d() {
    difference() {
        armor_silhouette_2d();
        all_moat_2d();
        signal_2d();
        core_2d();
    }
}

module trim_clean_2d() {
    difference() {
        intersection() {
            trim_raw_2d();
            offset(delta = -0.2) body_support_2d();
        }
        panel_grooves_2d();
    }
}

module body_solid_internal() {
    union() {
        difference() {
            union() {
                panel_blank();
                translate([0, 0, -body_relief])
                    linear_extrude(body_relief + 0.25) armor_silhouette_2d();
            }
            // 沟槽深至 z=0（底面由背板实体封闭，不贯穿；角沟槽已避开背坑投影）
            translate([0, 0, -2.0]) linear_extrude(2.0) all_moat_2d();
            // 紫甲分件刻线（z=-2.0..-0.65，槽底高于正面基准面 0.65mm）
            translate([0, 0, -2.0]) linear_extrude(2.0 - (body_relief - groove_depth))
                panel_grooves_2d();
        }
        // 独角刃面补回：填平 moat 中央的内轮廓，外圈保留 0.45mm 深沟槽勾勒完整角形
        translate([0, 0, -body_relief])
            linear_extrude(body_relief + 0.05) horn_outline_2d();
    }
}

module trim_solid_internal() {
    translate([0, 0, -trim_relief])
        linear_extrude(trim_relief - body_relief + 0.02)
            trim_clean_2d();
}

module signal_solid_internal() {
    translate([0, 0, -body_relief])
        linear_extrude(body_relief + 0.2) signal_2d();
}

module core_solid_internal() {
    translate([0, 0, -body_relief])
        linear_extrude(body_relief + 0.2) core_2d();
}

// ---------- 6. 与 A 完全对齐的全部切削 ----------

module final_cutouts() {
    // 背部 18.9×5×1.8 元件坑（位置与 A 完全一致）
    translate([groove_x0 + (groove_l - pocket_l) / 2,
               groove_cy + groove_w / 2,
               outer_h - pocket_d])
        cube([pocket_l, pocket_w, pocket_d + 0.02]);

    // 屏幕贯通开口 25.5×14.1（严格复制 A）
    translate([through_x0, groove_cy - groove_w / 2 + through_inset_y, -3])
        cube([through_x1 - through_x0,
              groove_w - 2 * through_inset_y,
              outer_h + 3.02]);

    // 屏幕右侧背部阶梯（严格复制 A）
    translate([through_x1, groove_cy - groove_w / 2, outer_h - step_d])
        cube([groove_x0 + groove_l - through_x1, groove_w, step_d + 0.02]);

    // 背部 4 个屏幕固定圆坑 ⌀1.8×深 1.0（严格复制 A）
    for (c = [[hole_cx + pit_bl[0], hole_cy_bot + pit_bl[1]],
              [hole_cx2 + pit_br[0], hole_cy_bot + pit_br[1]],
              [hole_cx, hole_cy_top + pit_tl[1]],
              [hole_cx2 + pit_tr[0], hole_cy_top + pit_tr[1]]])
        translate([c[0], c[1], outer_h - hole_depth])
            cylinder(h = hole_depth + 0.02, r = hole_r);

    // 四角合壳孔：⌀2.3 通孔 + ⌀3.5×深 1.2 沉孔（沉孔从 z=-3 切到 z=1.2，穿透任何上方浮雕，确保螺丝头贴合）
    for (x = [screw_edge, outer_l - screw_edge], y = [screw_y, outer_w - screw_y]) {
        translate([x, y, -3]) cylinder(h = outer_h + 3.02, d = screw_dia);
        translate([x, y, -3]) cylinder(h = front_cbore_depth + 3.01, d = front_cbore_dia);
    }

    // 正面底部浅刻警示纹与型号
    translate([0, 0, -0.05])
        linear_extrude(slab_groove_depth + 0.05) slab_engravings_2d();

    // 背面（内侧）防伪与版本刻字：位置/深度同 A，版本字改为 E
    translate([outer_l / 2, 4, outer_h - sign_depth - 0.01])
        linear_extrude(sign_depth + 0.02)
            text(sign_text, size = sign_size, halign = "center", valign = "center");
    translate([outer_l / 2 + 12, 4, outer_h - sign_depth - 0.01])
        linear_extrude(sign_depth + 0.02)
            text("E", size = sign_size, halign = "center", valign = "center");
}

if (part == "trim") {
    difference() {
        translate([0, 0, -trim_relief]) linear_extrude(trim_relief - body_relief) trim_clean_2d();
        final_cutouts();
    }
} else if (part == "signal") {
    // 独立分件精确到 z=0 界面，不与背板重叠
    difference() {
        translate([0, 0, -body_relief]) linear_extrude(body_relief) signal_2d();
        final_cutouts();
    }
} else if (part == "core") {
    difference() {
        translate([0, 0, -body_relief]) linear_extrude(body_relief) core_2d();
        final_cutouts();
    }
} else if (part == "body") {
    difference() { body_solid_internal(); final_cutouts(); }
} else {
    difference() {
        union() {
            body_solid_internal();
            trim_solid_internal();
            signal_solid_internal();
            core_solid_internal();
        }
        final_cutouts();
    }
}
