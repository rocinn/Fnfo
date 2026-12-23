// F-01 · 光之色带 极简概念装配（基于 A 的三件套）
// 常规打印：直接打印 ../stl/ 下三件标准文件；parts/ 为四色 AMS 同对象分件，勿与一体件叠打。

case_color   = "#738196";  // 钛银灰外壳（沿用 A 白壳改 "#ECE9E2"）
body_color   = "#DDE3EC";  // 亮银低浮雕
red_color    = "#C92330";  // 赤红主折线
purple_color = "#563A96";  // 蓝紫副折线
accent_color = "#25BFF2";  // 一点计时器蓝

color(case_color) import("../stl/esp32c3_base.stl");
color(case_color) import("../stl/esp32c3_cover.stl");

for (p = [["body", body_color], ["red", red_color], ["purple", purple_color], ["accent", accent_color]])
    color(p[1])
        translate([0, 48, 0]) rotate([90, 0, 0])
            import(str("../stl/parts/", p[0], ".stl"));

color("#0D0D10")
    translate([7.25, 47.65, 14.95]) cube([25.5, 0.2, 14.1]);
