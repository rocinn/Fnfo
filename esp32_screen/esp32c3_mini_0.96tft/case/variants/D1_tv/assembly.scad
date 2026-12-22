// D1_tv · 内嵌小电视 装配预览（stl/ 三件为打印件；render/ 中饰圈仅作分色预览）
color("#ECE9E2") import("stl/esp32c3_base.stl");
color("#ECE9E2") import("stl/esp32c3_cover.stl");
color("#23ADE5")
    translate([0, 48, 0]) rotate([90, 0, 0])
        import("stl/display_shim.stl");
color("#F7FBFF")
    translate([0, 48, 0]) rotate([90, 0, 0])
        import("render/display_shim_trim.stl");
color("#17324D")
    translate([7.25, 47.65, 14.8]) cube([25.5, 0.2, 14.1]);
