// Vista del juego completo (los 5 conos, numerados del 1 al 5). Solo para las fotos: para imprimir, cuerpo.scad y acento.scad.
// parte = "cuerpo" | "acento"
parte = "cuerpo";
include <comun.scad>
module uno(n) {
  if (parte == "cuerpo") difference() { cono(); cifra_de(n, 1); translate([0, 0, -0.01]) cylinder(d = base * 0.7, h = 3, $fn = 48); }
  else intersection() { cono(); cifra_de(n, 1); }
}
module cifra_de(n, prof) translate([0, -(base / 2 - (base - tope) / 2 * 0.42), alto * 0.42]) rotate([90 - inc, 0, 0]) translate([0, 0, -prof]) linear_extrude(prof + 0.01) text(str(n), size = 20, halign = "center", valign = "center", font = "Liberation Sans:style=Bold", $fn = 32);
// tres adelante (1, 2, 3) y dos atrás (4, 5), en los huecos: a 94 mm se leen todos los números de frente y a 35°
translate([-66, 0, 0]) uno(1);
translate([0, 0, 0]) uno(2);
translate([66, 0, 0]) uno(3);
translate([-33, 94, 0]) uno(4);
translate([33, 94, 0]) uno(5);
