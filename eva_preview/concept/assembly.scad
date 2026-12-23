// E-01 · 初号机拘束装甲 装配预览（基于 A 的三件套概念装配）
// 从本文件所在 concept/ 目录引用 ../stl/ 中已导出的网格；打印请使用 ../stl/ 下三件标准文件：
//   esp32c3_base.stl、esp32c3_cover.stl、display_shim.stl（part="all" 一体前面板）
// stl/parts/*.stl 为四色分件参考（与 display_shim.stl 坐标对齐），供 AMS 分件导入或配色预览，勿当四件独立零件叠装。

housing_color = "#262330";   // 拘束外框：默认深炭黑；若想零重印 A 底座/上盖可改 "#ECE9E2"
armor_color   = "#6838A8";   // 初号机紫
trim_color    = "#A6E322";   // 荧光绿
signal_color  = "#F28A1E";   // 进气口橙
core_color    = "#D9362B";   // 核心红

color(housing_color) import("../stl/esp32c3_base.stl");
color(housing_color) import("../stl/esp32c3_cover.stl");

for (p = [["body", armor_color], ["trim", trim_color], ["signal", signal_color], ["core", core_color]])
    color(p[1])
        translate([0, 48, 0]) rotate([90, 0, 0])
            import(str("../stl/parts/", p[0], ".stl"));

color("#120B1D")
    translate([7.25, 47.65, 14.8]) cube([25.5, 0.2, 14.1]);
