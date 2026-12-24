// GolfCraft3D — Exhibidor de pared para 12 pelotas (diseño propio, 2 colores)
// Para la colección de pelotas con logos de canchas y torneos. 3 estantes de 4 pelotas con asiento,
// marco de color y cartel con el nombre. Se imprime acostado (los estantes quedan parados), sin soportes.
cols = 4; filas = 3; paso = 52; bola = 42.67;
ancho = cols * paso + 16; alto_c = 34; alto = filas * paso + 16 + alto_c; esp = 4;
// Corregido el 24/12/2026: antes el centro de la pelota quedaba a 14 mm de la placa (necesita 21,3) y se caía.
grosor = 6;                    // del estante
asiento_z = esp + bola / 2 + 1; // centro de la pelota: a 1 mm de la placa
hundida = 4;                   // cuánto entra la pelota en el estante, para que no ruede
lengua = 15;                   // radio de la repisita redonda debajo de cada pelota
nombre = "MI COLECCIÓN";
$fn = 64;
module placa() {
    difference() {
        cube([ancho, alto, esp]);
        for (x = [20, ancho - 20]) translate([x, alto - 8, -1]) cylinder(d = 5, h = esp + 2);   // para colgar
    }
    for (f = [0 : filas - 1]) translate([0, 8 + f * paso, 0]) difference() {
        translate([0, grosor, 0]) rotate([90, 0, 0]) linear_extrude(grosor) perfil_estante();
        for (c = [0 : cols - 1]) translate([centro(c), grosor + (bola + 1) / 2 - hundida, asiento_z]) sphere(d = bola + 1, $fn = 96);
    }
}
function centro(c) = 8 + paso / 2 + c * paso;
module perfil_estante() {   // visto desde arriba: una tira contra la placa y una repisita redonda por pelota
    offset(r = -5) offset(delta = 5) {
        square([ancho, esp + 9]);
        for (c = [0 : cols - 1]) {
            translate([centro(c), asiento_z]) circle(r = lengua);
            translate([centro(c) - lengua, 0]) square([2 * lengua, asiento_z]);
        }
    }
}
module acento() {
    // marco y cartel
    translate([0, 0, esp]) linear_extrude(1) difference() { square([ancho, alto]); translate([4, 4]) square([ancho - 8, alto - 8]); }
    translate([ancho / 2, alto - alto_c / 2 - 4, esp]) linear_extrude(1.2)
        text(nombre, size = 12, font = "Liberation Sans:style=Bold", halign = "center", valign = "center");
}
