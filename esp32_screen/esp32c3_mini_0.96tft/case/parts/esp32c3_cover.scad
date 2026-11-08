// 盖子:顶/左/右/后四面,与底面板(esp32c3_base)、垫板(display_shim)组成封闭长方体
// 顶面左右两条长边 R2 圆角(XZ 截面顶角,沿全长连同墙体顶角一体裁剪,
//   与垫板前段圆角同轴衔接);其余轮廓保持直角,螺丝坑/窗口不受影响
// 局部坐标系:X 与 base/shim 共用(0..40);Z 6.3..42(立于 base 顶面,
//   盒顶与垫板顶边齐平);Y=0 为后面外表面(base 后方面再向前 0.2,宽减 1 后立于
//   base 顶面上),Y=44.8(= 0.8 + 45 − 1)为前沿,贴垫板背面(即 base 顶边面)
// 顶面:40 × 44.8 × 6.3(Z 35.7..42,厚 = base 厚),盖住左/右/后面顶部;
//   前沿面 2 × ⌀2 × 深 2 螺丝坑:坑心 X=2/38、Z=38.85(顶面中厚),
//   与垫板顶排孔(距垫板顶边 3.15)同轴,规格同 base 顶边面坑
// 左面:6.3 × 44.8 × 高 35.7(Z 6.3..42,立于 base 顶面),厚 = base 厚
// 右面:2.5 × 44.8 × 高 35.7,厚 = 垫板右缘最窄宽度(窗口区域右边至板边 2.5),
//   内面 X=37.5 与垫板窗口区域右沿对齐
// 后面:40 × 0.8 × 高 35.7(Z 6.3..42),厚 = base 悬桥宽,立于 base 顶面后段
//   (设备 Y 0.2..1.0),不遮底边缺口(走线自桥下出舱后向后下引出)
// 方柱:6.3 × 6.3 × 高 35.7,盒内贴后面/右面衔接的内角,X 33.7..40、Y 0.8..7.1
//   (设备 Y 1.0..7.3),与盖子墙体同高(Z 6.3..42,立于 base 顶面);
//   俯视图右下角实心呈 6.3 × 6.3 正方形(边长 = base 厚)
// 底面后侧螺丝坑:2 × ⌀2 × 深 2,自墙面底面(Z=6.3)向上打(盲坑),
//   左坑入左墙、右坑入方柱,坑心距左/右外侧面 3.15、距后面外表面 2.95
//   (= base 沉孔设备 Y 3.15 − 后外面 0.2,保持同轴),左右对称
// 侧面窗口:左/右墙各 3 个横向长方形 20 × 2.5 打穿墙厚,
//   沿墙长在净跨 Y 7.1..44.8 内居中(前后边距 8.85,起点避让方柱),
//   Z 在墙高 6.3..42 内均匀分布(边距/间距 7.05),左墙同右墙以保持对称

outer_l = 40;      // 长(X,与 base/shim 同)
base_w = 45;       // base 宽(Y)
box_h = 42;        // 盒体总高 = 垫板宽
base_t = 6.3;      // base 厚 = 顶面/左面厚/方柱边长
floor_z = base_t;  // 墙体落脚 Z(立于 base 顶面)

shrink_y = 1;     // 宽度自后面内缩量(前沿仍贴垫板)
back_t = 0.8;     // 后面厚 = base 悬桥宽(notch_bridge)
right_t = 2.5;    // 右面厚 = 垫板右缘最窄宽(win_margin_x)

front_y = back_t + base_w - shrink_y;  // 前沿 Y 44.8(贴垫板背面)

pit_dia = 2;             // 螺丝坑直径(同 base 顶边面坑)
pit_depth = 2;           // 螺丝坑深
pit_edge = 2;            // 坑心距左/右板边
pit_dy = 3.15;           // 坑心距盒顶 = 顶面中厚(与垫板顶排孔距顶边一致)
pit_z = box_h - pit_dy;  // 坑心 Z 38.85

bpit_dia = 2;              // 底面螺丝坑直径(同其余螺丝坑)
bpit_depth = 2;            // 底面螺丝坑深
bpit_x = 3.15;             // 坑心距左/右外侧面
bpit_y0 = 2.95; // 坑心距后面外表面(base 沉孔设备 Y 3.15 − 0.2,保持同轴)

win_n = 3;                    // 每面侧面窗口数
win_l = 20;                   // 窗口长(沿墙长 Y)
win_h = 2.5;                  // 窗口高(Z)
win_z0 = floor_z;             // 分布起点 Z 6.3(墙底,立于 base 顶面)
win_y0 = back_t + base_t;     // 净跨起点 Y 7.1(方柱前面)
win_y = win_y0 + (front_y - win_y0 - win_l) / 2; // 窗口 Y 起点(净跨内居中 15.95)
win_gap = (box_h - win_z0 - win_n * win_h) / (win_n + 1); // Z 向边距/间距 7.05

corner_r = 2;  // 顶面左右两条长边圆角半径(沿全长,连同墙体顶角)

module clip_profile()  // XZ 截面:40 × 高至 42,仅顶面两角圆角(底边低于墙底)
    hull() {
        translate([0, -0.01]) square([outer_l, 0.01]);
        translate([corner_r, box_h - corner_r]) circle(corner_r);
        translate([outer_l - corner_r, box_h - corner_r]) circle(corner_r);
    }

$fn = 64;

difference() {
    intersection() {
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

        // 顶部两长边圆角裁剪:XZ 截面(顶角 R2)沿墙长全长拉伸;
        // 底边低于墙底、Y 两端外延,避免共面瑕疵,其余轮廓不受影响
        translate([0, front_y + 0.01, 0])
            rotate([90, 0, 0])
                linear_extrude(front_y + 0.02) clip_profile();
    }

    // 顶面前沿两螺丝坑:自 Y=front_y 面向内打,与垫板顶排孔同轴
    for (x = [pit_edge, outer_l - pit_edge])
        translate([x, front_y + 0.01, pit_z])
            rotate([90, 0, 0])
                cylinder(h = pit_depth + 0.01, d = pit_dia);

    // 底面后侧两螺丝坑:左坑入左墙、右坑入方柱,自 Z=floor_z 面向上打
    for (x = [bpit_x, outer_l - bpit_x])
        translate([x, bpit_y0, floor_z - 0.01])
            cylinder(h = bpit_depth + 0.01, d = bpit_dia);

    // 左右墙侧面窗口:各 3 个横向长方形,打穿墙厚,Z 墙高内均匀分布、Y 净跨内居中
    for (i = [0 : win_n - 1]) {
        wz = win_z0 + win_gap + i * (win_h + win_gap);
        translate([-0.01, win_y, wz])
            cube([base_t + 0.02, win_l, win_h]);
        translate([outer_l - right_t - 0.01, win_y, wz])
            cube([right_t + 0.02, win_l, win_h]);
    }
}
