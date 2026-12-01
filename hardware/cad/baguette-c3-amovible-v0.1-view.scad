// Apercu v0.1 (pieces generees par scripts/build_wand.py)
// view = "assembled", "exploded" ou "open" (demi-coque du dessus retiree)
view = "assembled";
gap = view == "exploded" ? 28 : 0;
module p(name) import(str("exports/preview/baguette-c3-amovible-", name, "-v0.1.stl"), convexity = 10);
wood = [0.55, 0.36, 0.20];
if (view != "open") color(wood) translate([0, 0, gap]) p("upper");
color(wood * 1.12) translate([0, 0, -gap]) p("lower");
color([0.95, 0.95, 0.95]) p("pins");
color([0.10, 0.10, 0.10]) p("charger");
color([0.15, 0.25, 0.75]) p("battery");
color([0.05, 0.45, 0.35]) p("esp32");
color([0.45, 0.10, 0.55]) p("imu");
color([1.0, 0.95, 0.6]) p("led");
