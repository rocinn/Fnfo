// C 版复古案例参考装配预览
color("#D8C9A8") import("stl/esp32c3_base.stl");
color("#D8C9A8") import("stl/esp32c3_cover.stl");
color("#8A5A3B")
    translate([0, 48, 0]) rotate([90, 0, 0])
        import("stl/display_shim.stl");
color("#152C26")
    translate([7.25, 47.65, 14.8]) cube([25.5, 0.2, 14.1]);
