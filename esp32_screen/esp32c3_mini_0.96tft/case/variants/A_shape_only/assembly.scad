// A 版装配预览；零件 STL 与本文件放在同一版本的对应目录中
color("#ECE9E2") import("stl/esp32c3_base.stl");
color("#ECE9E2") import("stl/esp32c3_cover.stl");
color("#26262A")
    translate([0, 48, 0]) rotate([90, 0, 0])
        import("stl/display_shim.stl");
color("#17324D")
    translate([7.25, 47.65, 14.8]) cube([25.5, 0.2, 14.1]);
