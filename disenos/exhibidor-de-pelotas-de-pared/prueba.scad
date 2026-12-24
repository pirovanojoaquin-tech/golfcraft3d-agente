// Prueba rápida: un solo lugar de pelota, para comprobar el calce sin imprimir el exhibidor entero.
include <comun.scad>
intersection() { placa(); translate([8, 0, -1]) cube([paso, 46, 80]); }
