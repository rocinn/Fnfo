// F_tiga · 光之色带 装配预览（stl/ 三件为打印件；render/ 中红/紫/蓝点辅助层仅供分色预览，不单独打印）
// 默认钛银灰外壳；想直接沿用 A 白壳可把 housing_c 改为 "#ECE9E2"
housing_c = "#738196";

color(housing_c) import("stl/esp32c3_base.stl");
color(housing_c) import("stl/esp32c3_cover.stl");
color("#DCE3EC")
    translate([0, 48, 0]) rotate([90, 0, 0])
        import("stl/display_shim.stl");
color("#C92330")
    translate([0, 48, 0]) rotate([90, 0, 0])
        import("render/display_shim_red.stl");
color("#563A96")
    translate([0, 48, 0]) rotate([90, 0, 0])
        import("render/display_shim_purple.stl");
color("#25BFF2")
    translate([0, 48, 0]) rotate([90, 0, 0])
        import("render/display_shim_dot.stl");
color("#0D0D10")
    translate([7.25, 47.65, 14.95]) cube([25.5, 0.2, 14.1]);
