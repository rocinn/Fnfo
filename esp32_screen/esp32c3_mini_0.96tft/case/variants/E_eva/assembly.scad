// E_eva · 初号机装甲 装配预览（stl/ 三件为打印件；render/ 中辅助层仅供分色预览，不单独打印）
// 外壳默认深炭黑拘束框色（想直接沿用 A 白壳可把 housing_c 改为 "#ECE9E2"），前面板一体件为紫甲 + 顶面绿甲与信号色叠层
housing_c = "#262330";

color(housing_c) import("stl/esp32c3_base.stl");
color(housing_c) import("stl/esp32c3_cover.stl");
color("#5E2D96")
    translate([0, 48, 0]) rotate([90, 0, 0])
        import("stl/display_shim.stl");
color("#A6E322")
    translate([0, 48, 0]) rotate([90, 0, 0])
        import("render/display_shim_trim.stl");
color("#F28A1E")
    translate([0, 48, 0]) rotate([90, 0, 0])
        import("render/display_shim_signal.stl");
color("#D9362B")
    translate([0, 48, 0]) rotate([90, 0, 0])
        import("render/display_shim_core.stl");
color("#1B1230")
    translate([7.25, 47.65, 14.8]) cube([25.5, 0.2, 14.1]);
