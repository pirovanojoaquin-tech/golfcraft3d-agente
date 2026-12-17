// Gorro (rojo o el color que elijas)
include <comun.scad>
difference() { gorro_solido(); hueco(); translate([0, 0, -1]) cylinder(r = rb + 1, h = hb + 1); }
