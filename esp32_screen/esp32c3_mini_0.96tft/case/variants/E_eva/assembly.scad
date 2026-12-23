// E_eva · 紫绿撞色纯配色面板 装配预览（stl/ 三件为打印件；render/ 中三个辅助层仅供分色预览，不单独打印）
// 默认炭黑外壳（想直接沿用 A 白壳可把 housing_c 改为 "#ECE9E2"）
housing_c = "#222226";

color(housing_c) import("stl/esp32c3_base.stl");
color(housing_c) import("stl/esp32c3_cover.stl");
color("#9659E3")
    translate([0, 48, 0]) rotate([90, 0, 0])
        import("stl/display_shim.stl");
color("#18C96B")
    translate([0, 48, 0]) rotate([90, 0, 0])
        import("render/display_shim_trim.stl");
color("#D2D5D8")
    translate([0, 48, 0]) rotate([90, 0, 0])
        import("render/display_shim_core.stl");
color("#F59216")
    translate([0, 48, 0]) rotate([90, 0, 0])
        import("render/display_shim_signal.stl");
color("#16161B")
    translate([7.25, 47.65, 14.8]) cube([25.5, 0.2, 14.1]);
