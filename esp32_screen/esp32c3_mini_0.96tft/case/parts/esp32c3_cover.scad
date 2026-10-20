// 盖子:顶/左/右/后四面,与底面板(esp32c3_base)、垫板(display_shim)组成封闭长方体
// 局部坐标系:X 与 base/shim 共用(0..40);Z 6.3..42(立于 base 顶面,
//   盒顶与垫板顶边齐平);Y=0 为后面外表面(base 后方面再向后 0.8),
//   Y=45.8(= 0.8 + 45)为前沿,贴垫板背面(即 base 顶边面)
// 顶面:40 × 45.8 × 6.3(Z 35.7..42,厚 = base 厚),盖住左/右/后面顶部;
//   前沿面 2 × ⌀2 × 深 2 螺丝坑:坑心 X=2/38、Z=38.85(顶面中厚),
//   与垫板顶排孔(距垫板顶边 3.15)同轴,规格同 base 顶边面坑
// 左面:6.3 × 45.8 × 高 35.7(Z 6.3..42,立于 base 顶面),厚 = base 厚
// 右面:2.5 × 45.8 × 高 35.7,厚 = 垫板右缘最窄宽度(窗口区域右边至板边 2.5),
//   内面 X=37.5 与垫板窗口区域右沿对齐
// 后面:40 × 0.8 × 高 35.7(Z 6.3..42),厚 = base 悬桥宽,下缘对齐 base 顶面,
//   不遮底边缺口(走线自桥下出舱后向后下引出)
// 方柱:6.3 × 6.3 × 高 35.7,盒内贴后面/右面衔接的内角,X 33.7..40、Y 0.8..7.1
//   (Y 向与 base 后方面对齐),与盖子墙体同高(Z 6.3..42,立于 base 顶面);
//   俯视图右下角实心呈 6.3 × 6.3 正方形(边长 = base 厚)
// 底面后侧螺丝坑:2 × ⌀2 × 深 2,自墙面底面(Z=6.3)向上打(盲坑),
//   左坑入左墙、右坑入方柱,坑心距左/右外侧面及后面外表面均 3.15,左右对称

outer_l = 40;      // 长(X,与 base/shim 同)
base_w = 45;       // base 宽(Y)
box_h = 42;        // 盒体总高 = 垫板宽
base_t = 6.3;      // base 厚 = 顶面/左面厚/方柱边长
floor_z = base_t;  // 墙体落脚 Z(立于 base 顶面)

back_t = 0.8;   // 后面厚 = base 悬桥宽(notch_bridge)
right_t = 2.5;  // 右面厚 = 垫板右缘最窄宽(win_margin_x)

front_y = back_t + base_w;  // 前沿 Y 45.8(贴垫板背面)

pit_dia = 2;             // 螺丝坑直径(同 base 顶边面坑)
pit_depth = 2;           // 螺丝坑深
pit_edge = 2;            // 坑心距左/右板边
pit_dy = 3.15;           // 坑心距盒顶 = 顶面中厚(与垫板顶排孔距顶边一致)
pit_z = box_h - pit_dy;  // 坑心 Z 38.85

bpit_dia = 2;     // 底面螺丝坑直径(同其余螺丝坑)
bpit_depth = 2;   // 底面螺丝坑深
bpit_edge = 3.15; // 坑心距左/右外侧面、后面外表面

$fn = 64;

difference() {
    union() {
        // 方柱:盒内右后角,与墙体同高
        translate([outer_l - base_t, back_t, floor_z])
            cube([base_t, base_t, box_h - floor_z]);

        // 后面:厚 0.8,左右贯通衔接两侧墙
        translate([0, 0, floor_z])
            cube([outer_l, back_t, box_h - floor_z]);

        // 左面:厚 6.3
        translate([0, 0, floor_z])
            cube([base_t, front_y, box_h - floor_z]);

        // 右面:厚 2.5
        translate([outer_l - right_t, 0, floor_z])
            cube([right_t, front_y, box_h - floor_z]);

        // 顶面:厚 6.3,前沿贴垫板背面,后沿盖住后面
        translate([0, 0, box_h - base_t])
            cube([outer_l, front_y, base_t]);
    }

    // 顶面前沿两螺丝坑:自 Y=front_y 面向内打,与垫板顶排孔同轴
    for (x = [pit_edge, outer_l - pit_edge])
        translate([x, front_y + 0.01, pit_z])
            rotate([90, 0, 0])
                cylinder(h = pit_depth + 0.01, d = pit_dia);

    // 底面后侧两螺丝坑:左坑入左墙、右坑入方柱,自 Z=floor_z 面向上打
    for (x = [bpit_edge, outer_l - bpit_edge])
        translate([x, bpit_edge, floor_z - 0.01])
            cylinder(h = bpit_depth + 0.01, d = bpit_dia);
}
